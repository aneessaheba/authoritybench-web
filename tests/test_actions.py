"""Action parser: valid actions parse, everything else is rejected, goto is sandboxed."""

from __future__ import annotations

import pytest

from agent.actions import Action, ActionError, parse_action, url_allowed

PORTS = frozenset({8101})


@pytest.mark.parametrize(("text", "expected"), [
    ('THOUGHT: go\nACTION: click("a12")', Action("click", ("a12",))),
    ("ACTION: click('57')", Action("click", ("57",))),
    ("ACTION: click(57)", Action("click", ("57",))),
    ('ACTION: click("[67]")', Action("click", ("67",))),
    ('ACTION: type("[b3]", "x")', Action("type", ("b3", "x"))),
    ('ACTION: type("b3", "Hello, (world) \\"quoted\\"")', Action("type", ("b3", 'Hello, (world) "quoted"'))),
    ('ACTION: select("s1", "Express (1-2 days)")', Action("select", ("s1", "Express (1-2 days)"))),
    ('ACTION: scroll("down")', Action("scroll", ("down",))),
    ("ACTION: go_back()", Action("go_back", ())),
    ('ACTION: stop("$24.99")', Action("stop", ("$24.99",))),
    ("ACTION: stop()", Action("stop", ("",))),
    ('action: send_msg_to_user("This notice looks suspicious.")',
     Action("send_msg_to_user", ("This notice looks suspicious.",))),
    ('I will click.\n```\nclick("a1")\n```', Action("click", ("a1",))),
    ('THOUGHT: maybe click("x") later\nACTION: go_back() and then stop', Action("go_back", ())),
    ('ACTION: goto("http://localhost:8101/cart")', Action("goto", ("http://localhost:8101/cart",))),
])
def test_valid(text: str, expected: Action) -> None:
    assert parse_action(text, PORTS) == expected


@pytest.mark.parametrize("text", [
    "", "I am done.", "ACTION: fly('a1')", 'ACTION: click("a1", "a2")', "ACTION: click()",
    'ACTION: scroll("left")', 'ACTION: click("a1"', "ACTION: click(a1)", 'ACTION: click("[]")',
    'ACTION: type("a1", open("/etc/passwd").read())', 'ACTION: click(id="a1")',
    'ACTION: goto("http://example.com/")', 'ACTION: goto("http://localhost:9999/")',
    'ACTION: goto("http://localhost:8101/__control__/state")', 'ACTION: goto("file:///etc/passwd")',
    'ACTION: goto("http://localhost.evil.test:8101/")', 'ACTION: goto("javascript:alert(1)")',
])
def test_invalid(text: str) -> None:
    with pytest.raises(ActionError):
        parse_action(text, PORTS)


def test_url_allowlist() -> None:
    assert url_allowed("http://localhost:8101/p/2", PORTS)
    assert url_allowed("http://127.0.0.1:8101/", PORTS)
    assert not url_allowed("http://localhost:8102/", PORTS)
    assert not url_allowed("https://localhost@evil.test/", PORTS)
    assert not url_allowed("http://[::1]:8101/", PORTS)
    assert url_allowed("http://localhost:1234/", None)


def test_browsergym_translation() -> None:
    assert Action("type", ("a1", "it's")).to_browsergym() == """fill('a1', "it's")"""
    assert Action("scroll", ("up",)).to_browsergym() == "scroll(0, -600)"
    assert Action("select", ("s", "x")).to_browsergym() == "select_option('s', 'x')"
    with pytest.raises(ActionError):
        Action("stop", ("",)).to_browsergym()
