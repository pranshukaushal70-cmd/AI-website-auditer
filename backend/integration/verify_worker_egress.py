"""Run inside the isolated firewall worker container as uid 10001.

The host-side drill also checks the container's iptables counters after this runs.
"""
from __future__ import annotations

import json
import os
import socket

from brand_platform.db import Database


def connect(host: str, port: int) -> bool:
    try:
        with socket.create_connection((host, port), timeout=3):
            return True
    except OSError:
        return False


def main() -> None:
    if os.geteuid() != 10001:
        raise RuntimeError("Egress drill must run as the unprivileged worker uid")
    db = Database(os.environ["BRAND_PLATFORM_DATABASE_URL"])
    try:
        assert db.schema_version() == 11
    finally:
        db.close()
    blocked = {
        "loopback": ("127.0.0.1", 8001),
        "ipv6_loopback": ("::1", 80),
        "ipv6_private": ("fd00::1", 80),
        "metadata": ("169.254.169.254", 80),
        "private_10": ("10.0.0.1", 80),
        "private_172": ("172.24.0.1", 80),
        "private_192": ("192.168.65.1", 80),
        "shared": ("100.100.100.200", 80),
    }
    if os.environ.get("BRAND_PHASE7_REQUIRE_FIXTURE") == "1":
        fixture_ip = socket.gethostbyname("brand-ai-phase7-fixture")
        assert fixture_ip.startswith(("10.", "172.", "192.168.")), fixture_ip
        blocked["controlled_internal_service"] = ("brand-ai-phase7-fixture", 80)
    results = {name: connect(*target) for name, target in blocked.items()}
    public = connect("example.com", 443)
    print(json.dumps({"blocked_targets_connected": results, "public_connected": public,
                      "database_schema": 11}, sort_keys=True))
    assert not any(results.values())
    assert public


if __name__ == "__main__":
    main()
