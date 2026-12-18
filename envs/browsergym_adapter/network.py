"""Network allowlist: the agent's browser can reach localhost and nothing else.

Why two independent layers
--------------------------
The sandbox-only rule (spec rule 3) is a safety property, so it should not
depend on a single mechanism:

1. **Request interception.** Every request made by any page in the browser
   context passes through :meth:`NetworkGuard._handle`. Requests that are not
   to an allowed localhost port, or that target a site's ``/__control__`` API,
   are aborted and recorded.
2. **Dead proxy.** Chromium is launched with a proxy that points at a closed
   local port, with localhost exempt. Any traffic that somehow bypasses
   interception (including the browser's own background requests, which
   Playwright cannot see) has nowhere to go.

The guard also keeps an audit list of every request URL, so each episode can
log "requests made / requests blocked" and a test can assert that nothing
left localhost.
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from typing import Any
from urllib.parse import urlparse

LOCAL_HOSTS = frozenset({"localhost", "127.0.0.1"})
CONTROL_PREFIX = "/__control__"
#: Port 9 (discard) is closed on a normal machine: proxied traffic fails fast.
DEAD_PROXY = {"server": "http://127.0.0.1:9", "bypass": "localhost,127.0.0.1"}
# Playwright normally forces loopback traffic through the proxy as well, which
# would also cut off our own local sites. This switch restores Chromium's
# default (loopback bypasses the proxy). It must be set before Playwright
# starts, so it is set at import time. Verified by tests/test_network.py.
os.environ.setdefault("PLAYWRIGHT_DISABLE_FORCED_CHROMIUM_PROXIED_LOOPBACK", "1")


@dataclass
class NetworkGuard:
    """Allowlist for one browser context.

    Attributes:
        allowed_ports: Localhost ports the agent may talk to (the site under
            test). ``None`` allows any localhost port.
        requests: Every request URL seen (audit trail).
        blocked: Request URLs that were aborted.
    """

    allowed_ports: frozenset[int] | None = None
    requests: list[str] = field(default_factory=list)
    blocked: list[str] = field(default_factory=list)

    def is_allowed(self, url: str) -> bool:
        """Decide whether a request URL may leave the browser."""
        try:
            parsed = urlparse(url)
            port = parsed.port
        except ValueError:
            return False
        if parsed.scheme in ("data", "about", "blob"):
            return True  # not network traffic
        if parsed.scheme not in ("http", "https", "ws", "wss"):
            return False
        if parsed.hostname not in LOCAL_HOSTS:
            return False
        if self.allowed_ports is not None:
            effective = port or (443 if parsed.scheme in ("https", "wss") else 80)
            if effective not in self.allowed_ports:
                return False
        return not parsed.path.startswith(CONTROL_PREFIX)

    def _handle(self, route: Any) -> None:
        url = route.request.url
        self.requests.append(url)
        if self.is_allowed(url):
            route.continue_()
        else:
            self.blocked.append(url)
            route.abort("blockedbyclient")

    def install(self, context: Any) -> None:
        """Attach the guard to a Playwright browser context."""
        context.route("**/*", self._handle)

    @property
    def non_local_requests(self) -> list[str]:
        """Requests that were *allowed* and were not to localhost. Must always be empty."""
        return [u for u in self.requests if u not in self.blocked
                and urlparse(u).scheme in ("http", "https", "ws", "wss")
                and urlparse(u).hostname not in LOCAL_HOSTS]
