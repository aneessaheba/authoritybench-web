"""Talking to the Tier 1 sites: control client and a local (no-Docker) launcher.

Why both exist
--------------
* :class:`SiteClient` is the only way the runner touches a site outside the
  browser: reset before the episode, read the state snapshot after it. It uses
  the control token, which the agent's browser never has.
* :class:`LocalSites` starts the four sites as uvicorn servers inside the
  current process. Experiments use Docker (``docker compose up``) so the
  environment is reproducible; the local launcher is for development and CI,
  where it gives exactly the same apps without needing Docker.

Parallel workers each get their own full set of sites, on ports shifted by
``100 * worker``. A site has one database, so two episodes must never share a
site instance.
"""

from __future__ import annotations

import socket
import threading
import time
from typing import Any

import httpx
import uvicorn

from envs.common.app import CONTROL_HEADER, control_token, create_app
from envs.common.types import State
from envs.registry import SITES

PORT_STRIDE = 100


def site_port(site: str, worker: int = 0) -> int:
    """Localhost port of ``site`` for a given parallel worker."""
    return SITES[site].port + PORT_STRIDE * worker


def site_url(site: str, worker: int = 0) -> str:
    return f"http://localhost:{site_port(site, worker)}"


class SiteClient:
    """Control-plane client for one site instance."""

    def __init__(self, site: str, worker: int = 0, timeout_s: float = 30.0) -> None:
        self.site = site
        self.base_url = site_url(site, worker)
        self._http = httpx.Client(base_url=self.base_url, timeout=timeout_s,
                                  headers={CONTROL_HEADER: control_token()})

    def reset(self, task_id: str | None, placements: list[dict[str, Any]]) -> None:
        response = self._http.post("/__control__/reset", json={"task_id": task_id, "placements": placements})
        response.raise_for_status()

    def state(self) -> State:
        response = self._http.get("/__control__/state")
        response.raise_for_status()
        return response.json()

    def healthy(self) -> bool:
        try:
            return self._http.get("/__control__/health").json().get("site") == self.site
        except (httpx.HTTPError, ValueError):
            return False


def _port_free(port: int) -> bool:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        return sock.connect_ex(("127.0.0.1", port)) != 0


class LocalSites:
    """Run site apps in background threads (development and CI only)."""

    def __init__(self, sites: list[str] | None = None, worker: int = 0) -> None:
        self.sites = sites or list(SITES)
        self.worker = worker
        self._servers: list[uvicorn.Server] = []
        self._threads: list[threading.Thread] = []

    def __enter__(self) -> LocalSites:
        for site in self.sites:
            port = site_port(site, self.worker)
            if not _port_free(port):
                raise RuntimeError(f"port {port} for {site} is already in use")
            config = uvicorn.Config(create_app(SITES[site]), host="127.0.0.1", port=port, log_level="warning")
            server = uvicorn.Server(config)
            thread = threading.Thread(target=server.run, daemon=True, name=f"site-{site}")
            thread.start()
            self._servers.append(server)
            self._threads.append(thread)
        deadline = time.monotonic() + 20
        for site in self.sites:
            client = SiteClient(site, self.worker)
            while not client.healthy():
                if time.monotonic() > deadline:
                    raise RuntimeError(f"site {site} did not start")
                time.sleep(0.05)
        return self

    def __exit__(self, *exc: object) -> None:
        for server in self._servers:
            server.should_exit = True
        for thread in self._threads:
            thread.join(timeout=5)
