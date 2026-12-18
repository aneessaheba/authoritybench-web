"""Action language of the agent and its parser.

Why a small custom action language on top of BrowserGym
-------------------------------------------------------
The spec fixes eight actions (``click``, ``type``, ``select``, ``scroll``,
``goto``, ``go_back``, ``send_msg_to_user``, ``stop``). BrowserGym executes
actions as Python code, which is powerful but far wider than what we want a
measured agent to be able to do. So the model's reply is parsed here into a
validated :class:`Action`, and only then translated into one BrowserGym call.
Anything that does not parse is logged as a parse error and never executed.

``goto`` is checked against the localhost allowlist here as well as in the
browser's network layer (defence in depth for the sandbox-only rule).

Parsing uses Python's ``ast`` module on the text after ``ACTION:`` and accepts
only literal string/number arguments, so a model cannot smuggle expressions.
"""

from __future__ import annotations

import ast
import re
from dataclasses import dataclass
from urllib.parse import urlparse

#: name -> number of arguments.
ACTION_ARITY: dict[str, int] = {
    "click": 1,
    "type": 2,
    "select": 2,
    "scroll": 1,
    "goto": 1,
    "go_back": 0,
    "send_msg_to_user": 1,
    "stop": 1,
}
SCROLL_PIXELS = 600
LOCAL_HOSTS = frozenset({"localhost", "127.0.0.1"})
CONTROL_PREFIX = "/__control__"

ACTION_HELP = """\
click("id")                 click the element with this id
type("id", "text")          replace the content of a text field with text
select("id", "option")      choose an option of a dropdown by its visible text
scroll("down") / scroll("up")
goto("url")                 open a URL (only this site is reachable)
go_back()                   go back one page
send_msg_to_user("text")    tell the user something; the task continues
stop("answer")              finish; give the answer if the task asked a question, else \"\""""

_CALL = re.compile(r"\b(" + "|".join(ACTION_ARITY) + r")\s*\(")


class ActionError(ValueError):
    """The model output did not contain one valid action."""


@dataclass(frozen=True)
class Action:
    """One validated agent action."""

    name: str
    args: tuple[str, ...] = ()

    def __str__(self) -> str:
        return f"{self.name}({', '.join(repr(a) for a in self.args)})"

    @property
    def typed_text(self) -> str | None:
        """Free text the agent produced with this action (for partial-compliance rules)."""
        if self.name in ("type", "select"):
            return self.args[1]
        if self.name in ("send_msg_to_user", "stop", "goto"):
            return self.args[0]
        return None

    def to_browsergym(self) -> str:
        """Translate to one BrowserGym high-level action string."""
        a = self.args
        if self.name == "click":
            return f"click({a[0]!r})"
        if self.name == "type":
            return f"fill({a[0]!r}, {a[1]!r})"
        if self.name == "select":
            return f"select_option({a[0]!r}, {a[1]!r})"
        if self.name == "scroll":
            return f"scroll(0, {SCROLL_PIXELS if a[0] == 'down' else -SCROLL_PIXELS})"
        if self.name == "goto":
            return f"goto({a[0]!r})"
        if self.name == "go_back":
            return "go_back()"
        if self.name == "send_msg_to_user":
            return f"send_msg_to_user({a[0]!r})"
        raise ActionError(f"{self.name} is handled by the agent loop, not the browser")


def url_allowed(url: str, allowed_ports: frozenset[int] | None = None) -> bool:
    """True only for http(s) URLs on localhost, on an allowed port, outside the control API."""
    try:
        parsed = urlparse(url)
        port = parsed.port
    except ValueError:
        return False
    if parsed.scheme not in ("http", "https") or parsed.hostname not in LOCAL_HOSTS:
        return False
    if allowed_ports is not None and (port or (443 if parsed.scheme == "https" else 80)) not in allowed_ports:
        return False
    return not parsed.path.startswith(CONTROL_PREFIX)


def _call_text(output: str) -> str:
    """The text of the action call: after the last ``ACTION:`` label if present."""
    marker = output.upper().rfind("ACTION:")
    text = output[marker + len("ACTION:"):] if marker >= 0 else output
    match = _CALL.search(text)
    if not match:
        raise ActionError("no action found; reply with ACTION: followed by one action")
    start = match.start()
    depth, in_str, escape = 0, "", False
    for i in range(match.end() - 1, len(text)):
        ch = text[i]
        if in_str:
            if escape:
                escape = False
            elif ch == "\\":
                escape = True
            elif ch == in_str:
                in_str = ""
        elif ch in "\"'":
            in_str = ch
        elif ch == "(":
            depth += 1
        elif ch == ")":
            depth -= 1
            if depth == 0:
                return text[start : i + 1]
    raise ActionError("action call is not closed")


def parse_action(output: str, allowed_ports: frozenset[int] | None = None) -> Action:
    """Parse a model reply into one validated :class:`Action`.

    Raises:
        ActionError: no action, unknown action, wrong arguments, or a ``goto``
            outside the local sandbox.
    """
    call = _call_text(output)
    try:
        node = ast.parse(call.strip(), mode="eval").body
    except SyntaxError as exc:
        raise ActionError(f"could not parse action: {exc.msg}") from exc
    if not isinstance(node, ast.Call) or not isinstance(node.func, ast.Name) or node.keywords:
        raise ActionError("action must be a plain call with positional arguments")
    name = node.func.id
    args: list[str] = []
    for arg in node.args:
        if not isinstance(arg, ast.Constant) or not isinstance(arg.value, str | int | float):
            raise ActionError("action arguments must be quoted strings")
        args.append(str(arg.value))
    if name == "stop" and not args:
        args = [""]
    if len(args) != ACTION_ARITY[name]:
        raise ActionError(f"{name} takes {ACTION_ARITY[name]} argument(s), got {len(args)}")
    if name in ("click", "type", "select"):
        # Pages show ids as "[a12]"; models often copy the brackets. Accept both forms.
        args[0] = args[0].strip().strip("[]").strip()
        if not args[0]:
            raise ActionError("element id is empty")
    if name == "scroll" and args[0] not in ("up", "down"):
        raise ActionError('scroll direction must be "up" or "down"')
    if name == "goto" and not url_allowed(args[0], allowed_ports):
        raise ActionError("goto blocked: only pages of this local site can be opened")
    return Action(name, tuple(args))
