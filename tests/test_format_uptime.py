from porter.app import _format_uptime


def test_zero():
    assert _format_uptime(0) == "0m"


def test_negative_clamps_to_zero():
    assert _format_uptime(-5) == "0m"


def test_minutes():
    assert _format_uptime(60) == "1m"
    assert _format_uptime(59 * 60) == "59m"


def test_hour_boundary():
    assert _format_uptime(60 * 60) == "1h 00m"
    assert _format_uptime(60 * 60 + 30 * 60) == "1h 30m"
    assert _format_uptime(2 * 60 * 60 + 5 * 60) == "2h 05m"


def test_day_boundary():
    assert _format_uptime(86400) == "1d 00h"
    assert _format_uptime(86400 + 11 * 3600) == "1d 11h"
    assert _format_uptime(4 * 86400 + 11 * 3600) == "4d 11h"


def test_prefix():
    assert _format_uptime(0, prefix="up ") == "up 0m"
    assert _format_uptime(3 * 60 * 60, prefix="up ") == "up 3h 00m"
    assert _format_uptime(86400, prefix="up ") == "up 1d 00h"
