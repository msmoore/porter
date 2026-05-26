# Porter

A small concierge for the services bound to your machine — renders as a scholarly card grid; status dots come from live TCP probes.

```
host  elgin.local      uptime  4d 11h     checked  just now

§ 1 · services bound to this host    10 total · 8 running · 1 idle · 1 offline
```

## Install

Requires Python 3.11+.

```bash
pip install -e .
```

## Run

```bash
porter run
```

Opens `http://localhost:7777`. Porter scans a curated list of common dev
ports (3000, 4321, 5173, 8000, 8080, 8888, 5432, 6379, 11434, …) and writes
whatever responds to `~/.config/porter/services.toml`. The scan re-runs every
60 seconds, so new services that come up are appended automatically. Edit
the TOML freely — Porter re-reads it on every poll cycle.

The background poller TCP-connects to each configured port every 5 seconds.
A successful probe lights up the **running** dot (teal); a failed probe gives
the **offline** ring. Each card is a link — clicking opens
`http://localhost:<port>` in a new browser tab.

Press `R` on the page to force an immediate refresh.

## Subcommands

| Command                    | What it does                                                                 |
|----------------------------|------------------------------------------------------------------------------|
| `porter run`               | Start the dashboard server. Background poller re-scans every minute.         |
| `porter discover`          | One-shot re-scan of the curated port list. Appends new services to the TOML. |
| `porter install-autostart` | Write a launchd plist to `~/Library/LaunchAgents/com.user.porter.plist`.     |

## Run on startup (macOS)

`porter install-autostart` writes the plist but **does not load it**. To
actually enable autostart:

```bash
porter install-autostart
launchctl load ~/Library/LaunchAgents/com.user.porter.plist
```

To disable later:

```bash
launchctl unload ~/Library/LaunchAgents/com.user.porter.plist
```

Logs land in `~/Library/Logs/porter.log` and `~/Library/Logs/porter.err`.

## Config

`~/.config/porter/services.toml`:

```toml
host = "elgin.local"          # shown in the top bar
porter_port = 7777            # port Porter binds to
poll_interval = 5.0           # seconds between probe sweeps
probe_timeout = 0.5           # seconds per TCP probe
discovery_interval = 60.0     # seconds between curated-port re-scans

[[service]]
port = 4321
name = "Personal site"
kind = "web"                  # web | research | model | api | datastore | tool
description = "Astro dev server, with hot reload."
stack = "astro · node"

[[service]]
port = 8888
name = "Jupyter Lab"
kind = "research"
description = "Notebook server for alignment experiments."
stack = "python · torch"
# Pin the dot without probing (handy for known-flappy services):
# status_override = "idle"
```

## Fonts

Dank Mono is the design's mono face, but it's a paid font and isn't shipped
with this repo. If you own a license, drop the woff2 files into
`src/porter/static/design-system/fonts/` (`DankMono-Regular.woff2`,
`DankMono-Italic.woff2`, `DankMono-Bold.woff2`) — the `@font-face` rules pick
them up automatically, and `local('Dank Mono')` is tried first so a
system-installed copy works too. Without it, the mono stack falls back to
JetBrains Mono → Fira Code → SF Mono → Menlo → Consolas → `ui-monospace` →
generic `monospace`.
