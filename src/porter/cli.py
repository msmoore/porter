from __future__ import annotations

import argparse
import asyncio
import shutil
import sys
from pathlib import Path

import uvicorn

from porter import config as cfg
from porter.discovery import discover

PLIST_LABEL = "com.user.porter"
PLIST_PATH = Path.home() / "Library" / "LaunchAgents" / f"{PLIST_LABEL}.plist"

PLIST_TEMPLATE = """<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
    <key>Label</key>
    <string>{label}</string>
    <key>ProgramArguments</key>
    <array>
        <string>{executable}</string>
        <string>run</string>
    </array>
    <key>RunAtLoad</key>
    <true/>
    <key>KeepAlive</key>
    <true/>
    <key>WorkingDirectory</key>
    <string>{working_dir}</string>
    <key>StandardOutPath</key>
    <string>{stdout}</string>
    <key>StandardErrorPath</key>
    <string>{stderr}</string>
    <key>EnvironmentVariables</key>
    <dict>
        <key>PATH</key>
        <string>/usr/local/bin:/opt/homebrew/bin:/usr/bin:/bin</string>
    </dict>
</dict>
</plist>
"""


def _cmd_run(args: argparse.Namespace) -> int:
    config = cfg.load()
    if not config.services and not cfg.CONFIG_PATH.exists():
        print("porter: no config found; running initial discovery...")
        config.services = asyncio.run(discover(exclude_ports={config.porter_port}))
        cfg.save(config)
        print(f"porter: wrote {len(config.services)} service(s) to {cfg.CONFIG_PATH}")
    port = args.port or config.porter_port

    from porter.app import create_app

    app = create_app(porter_port=port)
    print(f"porter: listening on http://localhost:{port}")
    uvicorn.run(app, host="127.0.0.1", port=port, log_level="warning")
    return 0


def _cmd_discover(_args: argparse.Namespace) -> int:
    config = cfg.load()
    existing_ports = {s.port for s in config.services}
    found = asyncio.run(discover(exclude_ports={config.porter_port}))
    new = [s for s in found if s.port not in existing_ports]
    if not new:
        print("porter: no new services discovered.")
        return 0
    config.services = sorted(config.services + new, key=lambda s: s.port)
    cfg.save(config)
    print(f"porter: appended {len(new)} new service(s) to {cfg.CONFIG_PATH}:")
    for s in new:
        print(f"  - {s.port:>5}  {s.kind:<9}  {s.name}")
    return 0


def _cmd_install_autostart(_args: argparse.Namespace) -> int:
    executable = shutil.which("porter")
    if not executable:
        print(
            "porter: cannot find a 'porter' executable on PATH; install the package first (pip install -e .).",
            file=sys.stderr,
        )
        return 1
    log_dir = Path.home() / "Library" / "Logs"
    log_dir.mkdir(parents=True, exist_ok=True)
    rendered = PLIST_TEMPLATE.format(
        label=PLIST_LABEL,
        executable=executable,
        working_dir=str(Path.home()),
        stdout=str(log_dir / "porter.log"),
        stderr=str(log_dir / "porter.err"),
    )
    PLIST_PATH.parent.mkdir(parents=True, exist_ok=True)
    PLIST_PATH.write_text(rendered)
    print(f"porter: wrote {PLIST_PATH}")
    print("porter: to enable autostart, run:")
    print(f"  launchctl load {PLIST_PATH}")
    print("porter: to disable later:")
    print(f"  launchctl unload {PLIST_PATH}")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="porter", description="Local services dashboard."
    )
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_run = sub.add_parser("run", help="Start the Porter dashboard.")
    p_run.add_argument(
        "--port",
        type=int,
        default=None,
        help="Port to bind (default: from config or 7777).",
    )
    p_run.set_defaults(func=_cmd_run)

    p_disc = sub.add_parser(
        "discover", help="Scan common ports and append new services to services.toml."
    )
    p_disc.set_defaults(func=_cmd_discover)

    p_inst = sub.add_parser(
        "install-autostart",
        help="Write a launchd plist to ~/Library/LaunchAgents (does not load it).",
    )
    p_inst.set_defaults(func=_cmd_install_autostart)

    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
