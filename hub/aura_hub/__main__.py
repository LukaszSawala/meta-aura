"""Entry point: `uv run aura-hub` (or `python -m aura_hub`)."""

from __future__ import annotations

import argparse
import logging
import socket
from pathlib import Path

from aiohttp import web

from .server import Hub, build_app


def lan_ip() -> str:
    probe = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        probe.connect(("8.8.8.8", 80))  # sends nothing; selects the outgoing interface
        return probe.getsockname()[0]
    except OSError:
        return "127.0.0.1"
    finally:
        probe.close()


def main() -> None:
    parser = argparse.ArgumentParser(prog="aura-hub", description="Meta Aura mission control hub")
    parser.add_argument("--host", default="0.0.0.0")
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--data", type=Path, default=Path("data"), help="where photos, audio and telemetry go")
    args = parser.parse_args()

    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)-5s %(message)s", datefmt="%H:%M:%S")
    hub = Hub(args.data.resolve())
    print(f"\n  Dashboard  http://localhost:{args.port}")
    print(f"  Phone URL  ws://{lan_ip()}:{args.port}/phone")
    print(f"  Data       {hub.store.root}\n")
    web.run_app(build_app(hub), host=args.host, port=args.port, print=None, access_log=None)


if __name__ == "__main__":
    main()
