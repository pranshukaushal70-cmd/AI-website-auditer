"""Safe launcher: ``python -m brand_platform [--host 127.0.0.1] [--port 8000]``.

Binds to loopback only and refuses any other interface: the local authentication and SQLite
workspaces are not yet a public deployment architecture. Proxy headers are ignored, so a client cannot choose the
address the rate limiter sees by sending X-Forwarded-For. The in-app ExposureGuard enforces the
same local-only rule even if the server is started some other way.
"""

from __future__ import annotations

import argparse
import sys

from .exposure import is_loopback_host

UVICORN_OPTIONS = {"proxy_headers": False, "server_header": False, "forwarded_allow_ips": ""}


def parse_args(argv=None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(prog="python -m brand_platform", description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--host", default="127.0.0.1", help="loopback address to bind (default 127.0.0.1)")
    parser.add_argument("--port", type=int, default=8000)
    parser.add_argument("--trusted-socket-proxy", action="store_true",
                        help="trust HTTPS scheme only from the loopback socket relay (container profile)")
    args = parser.parse_args(argv)
    if not is_loopback_host(args.host):
        parser.error(f"refusing to bind {args.host!r}: only loopback addresses are supported "
                     "(see docs/SECURITY.md)")
    if not 1 <= args.port <= 65535:
        parser.error("--port must be between 1 and 65535")
    return args


def startup_banner(host: str, port: int) -> str:
    """The warning printed before the server starts (security phase 6). Each claim matches what the code enforces:
    loopback-only binding (parse_args), loopback-only clients and Host headers (ExposureGuard)."""
    shown = f"[{host}]" if ":" in host else host
    return "\n".join([
        f"Brand AI-Readiness platform: http://{shown}:{port}/",
        "  LOCAL-ONLY: binds a loopback address and refuses requests from other computers.",
        "  AUTHENTICATION: audits and reports require a signed-in owner; legacy audits remain unclaimed until assigned.",
        "  Do not expose it through a reverse proxy, tunnel or port forwarding: that is unsupported (docs/SECURITY.md).",
    ])


def main(argv=None, run=None, out=None) -> int:
    args = parse_args(argv)
    if run is None:
        import uvicorn
        run = uvicorn.run
    from .main import app
    print(startup_banner(args.host, args.port), file=out or sys.stderr, flush=True)
    options = dict(UVICORN_OPTIONS)
    if args.trusted_socket_proxy:
        options.update(proxy_headers=True, forwarded_allow_ips="127.0.0.1")
    run(app, host=args.host, port=args.port, **options)
    return 0


if __name__ == "__main__":
    sys.exit(main())
