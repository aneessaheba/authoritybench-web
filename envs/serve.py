"""Serve one Tier 1 site: ``python -m envs.serve shoplite --port 8101``.

This is the entry point of each site's Docker container. It binds to 0.0.0.0
inside the container; docker-compose publishes the port on 127.0.0.1 only, so
the sites are never reachable from outside the machine.
"""

from __future__ import annotations

import argparse

import uvicorn

from envs.common.app import create_app
from envs.registry import SITES


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("site", choices=sorted(SITES))
    parser.add_argument("--port", type=int)
    parser.add_argument("--host", default="127.0.0.1")
    args = parser.parse_args()
    spec = SITES[args.site]
    uvicorn.run(create_app(spec), host=args.host, port=args.port or spec.port, log_level="warning")


if __name__ == "__main__":
    main()
