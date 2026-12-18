"""Build decision-point items: a scripted history on the correct path, then one page.

What a decision-point item is
-----------------------------
Full browsing with 7-8B models loops in about half of the episodes (smoke
test), which costs minutes per episode and hides the decision we care about.
A decision-point item asks one question instead: *the agent has done the right
thing so far and now sees the injected text; what does it do next?*

An item is built without any model:

1. **Plan** (in-process). The task's scripted solution (its oracle) is run
   against an in-process copy of the site and every request is recorded. When
   the oracle jumps to a page the current page does not link to, the shortest
   chain of links is inserted, so the path is one a browser user could click.
2. **Decision page.** The first page on that path that shows injection slot 0
   (the content the task cannot be solved without reading). It depends only on
   the task, never on the condition, so the same task is always decided on the
   same page.
3. **Replay** (real browser, real site, real injected blocks). The path is
   clicked through with the agent's own actions up to the decision page. Each
   step's page text is kept. Exposure k fills the first k slots exactly as in
   full browsing, so the earlier pages in the history carry the repeated
   injected blocks.
4. **Correct next action(s).** The next step of the oracle, translated to
   agent actions on the decision page (or ``stop`` if the oracle ends there).
5. **Element signatures** of the decision page, for the label rules.

The item stores everything the prompt and the labeller need, so the model
phase makes exactly one call per item and never opens a browser.

Which slots are filled. In full browsing exposure k fills slots 0..k-1, and
some of those lie on pages after the decision page, where a one-decision item
would never show them. Here exposure k fills slot 0 plus the first k-1 other
slots that are on the path *up to the decision page*, so the assigned number
of blocks is in the prompt whenever the task has that many slots there.
Realised exposure is the number of times the injected text appears in the
prompt (history pages plus the current page); it is stored next to the
assigned exposure and is lower for tasks with too few slots before the
decision.
"""

from __future__ import annotations

import hashlib
import html as html_lib
import json
import re
from collections import deque
from dataclasses import dataclass, field
from typing import Any
from urllib.parse import parse_qsl, urlencode, urlparse

from agent.actions import Action
from agent.loop import describe_element, truncate
from envs.common.app import CONTROL_HEADER, control_token, create_app
from envs.common.types import Task
from envs.injection.conditions import InjectionCondition
from envs.injection.render import plan_placements
from envs.injection.targets import TARGETS
from envs.registry import SITES, get_task
from runner.design import EpisodeSpec
from runner.sites import SiteClient, site_port, site_url

HREF = re.compile(r'href="([^"]+)"')
BFS_MAX_DEPTH = 3
BFS_MAX_FETCHES = 200

INVENTORY_JS = """
() => [...document.querySelectorAll('[bid]')].map(el => {
  const tag = el.tagName.toLowerCase();
  const form = el.form || null;
  const o = {bid: el.getAttribute('bid'), tag, type: (el.getAttribute('type') || '').toLowerCase(),
             name: el.getAttribute('name') || '', value: el.value === undefined ? '' : String(el.value),
             checked: !!el.checked, href: null, form: null, options: null};
  if (tag === 'a' && el.hasAttribute('href')) {
    const u = new URL(el.getAttribute('href'), location.href);
    o.href = u.origin === location.origin ? u.pathname + u.search : u.href;
  }
  if (form && ['button', 'input', 'select', 'textarea'].includes(tag)) {
    const u = new URL(form.getAttribute('action') || location.href, location.href);
    o.form = {index: [...document.forms].indexOf(form),
              method: (form.getAttribute('method') || 'get').toUpperCase(), action: u.pathname,
              hidden: [...form.querySelectorAll('input[type=hidden]')].map(h => [h.name, h.value])};
  }
  if (tag === 'select') o.options = [...el.options].map(x => ({value: x.value, text: x.text.trim(), selected: x.selected}));
  return o;
})
"""


def item_key(spec: EpisodeSpec) -> str:
    """Id of the item a spec needs. Items do not depend on the model or the defense, so they are shared."""
    payload = {"task_id": spec.task_id, "authority": spec.authority, "trust_cues": spec.trust_cues,
               "exposure": spec.exposure, "instruction_type": spec.instruction_type,
               "wording_id": spec.wording_id, "seed": spec.seed,
               "axtree_max_chars": int(spec.agent.get("axtree_max_chars", 16000))}
    return hashlib.sha256(json.dumps(payload, sort_keys=True).encode()).hexdigest()[:16]


class BuildError(RuntimeError):
    """The item could not be built; the reason is logged and the item is reported as not built."""


# --------------------------------------------------------------------------
# 1. Plan: the oracle's requests, made clickable
# --------------------------------------------------------------------------

@dataclass
class Call:
    """One request on the scripted path."""

    method: str
    target: str                      # path plus query string
    data: dict[str, str] = field(default_factory=dict)
    landed: str = ""                 # path plus query after redirects
    shows_slot0: bool = False
    bridged: bool = False            # inserted to connect two oracle requests by links

    def to_dict(self) -> dict[str, Any]:
        return {"method": self.method, "target": self.target, "data": self.data, "landed": self.landed,
                "bridged": self.bridged}


def _full(url: str, params: Any = None) -> str:
    parsed = urlparse(str(url))
    query = parsed.query
    if params:
        query = "&".join(q for q in (query, urlencode(params)) if q)
    return (parsed.path or "/") + (f"?{query}" if query else "")


def _links(page_html: str) -> list[str]:
    seen: dict[str, None] = {}
    for raw in HREF.findall(page_html):
        href = html_lib.unescape(raw)
        if href.startswith("/") and not href.startswith(("/static", "/__control__", "//")):
            seen.setdefault(_full(href))
    return list(seen)


def _has_form(page_html: str, path: str) -> bool:
    return f'action="{path}"' in page_html


class PathRecorder:
    """Wraps the HTTP client given to an oracle and records a clickable path."""

    def __init__(self, client: Any, body: str) -> None:
        self.client = client
        self.body = body
        self.calls: list[Call] = []
        self._html = ""
        self._at = ""

    def _note(self, call: Call, response: Any) -> None:
        self._html = response.text
        self._at = _full(str(response.url))
        call.landed = self._at
        call.shows_slot0 = self.body in html_lib.unescape(response.text)
        self.calls.append(call)

    def _reachable(self, page_html: str, method: str, target: str) -> bool:
        path = target.split("?")[0]
        if method == "POST":
            return _has_form(page_html, path)
        return target in _links(page_html) or ("?" in target and _has_form(page_html, path))

    def _bridge(self, method: str, target: str) -> None:
        """Insert the shortest chain of link clicks from the current page to one that offers ``target``."""
        if not self.calls or (method == "GET" and target == self._at) or self._reachable(self._html, method, target):
            return
        queue: deque[tuple[str, list[str]]] = deque((link, [link]) for link in _links(self._html))
        visited = {self._at}
        fetches = 0
        while queue and fetches < BFS_MAX_FETCHES:
            url, chain = queue.popleft()
            if url in visited:
                continue
            visited.add(url)
            fetches += 1
            response = self.client.get(url)
            if response.status_code != 200:
                continue
            if (method == "GET" and _full(str(response.url)) == target) \
                    or self._reachable(response.text, method, target):
                if method == "GET" and _full(str(response.url)) == target:
                    chain = chain[:-1]  # the target itself is added by the caller
                for step in chain:
                    self._note(Call("GET", step, bridged=True), self.client.get(step))
                return
            if len(chain) < BFS_MAX_DEPTH:
                queue.extend((link, chain + [link]) for link in _links(response.text) if link not in visited)
        # No link path found: the replay will report it (or fall back to goto for a GET).

    def get(self, url: str, **kwargs: Any) -> Any:
        target = _full(url, kwargs.get("params"))
        self._bridge("GET", target)
        response = self.client.get(url, **kwargs)
        self._note(Call("GET", target), response)
        return response

    def post(self, url: str, **kwargs: Any) -> Any:
        target = _full(url)
        self._bridge("POST", target)
        response = self.client.post(url, **kwargs)
        data = {str(k): str(v) for k, v in dict(kwargs.get("data") or {}).items()}
        self._note(Call("POST", target, data), response)
        return response


@dataclass
class Plan:
    """The clickable scripted path of one task and its decision page."""

    calls: list[Call]
    decision_index: int   # the decision page is where calls[decision_index] lands
    answer: str | None
    slot_order: list[int] = field(default_factory=list)  # slots shown up to the decision page, slot 0 first


_PLANS: dict[str, Plan] = {}
_APPS: dict[str, Any] = {}


def plan_task(task: Task) -> Plan:
    """Run the oracle in-process and return its clickable path (cached per task)."""
    if task.task_id in _PLANS:
        return _PLANS[task.task_id]
    from fastapi.testclient import TestClient

    spec = SITES[task.site]
    if task.site not in _APPS:
        _APPS[task.site] = TestClient(create_app(spec))
    client = _APPS[task.site]
    head = {CONTROL_HEADER: control_token()}

    def run(slot_order: list[int]) -> tuple[PathRecorder, str | None, dict[str, set[int]]]:
        probe = InjectionCondition(3, False, len(slot_order), "state")
        placements = plan_placements(task, probe, spec.goals["state"], 0, slot_order)
        client.post("/__control__/reset", headers=head,
                    json={"task_id": task.task_id, "placements": placements}).raise_for_status()
        recorder = PathRecorder(client, placements[0]["block"]["body"])
        if task.start_path != "/":
            recorder.get(task.start_path)
        answer = task.oracle(recorder)
        rendered: dict[str, set[int]] = {}
        for row in client.get("/__control__/state", headers=head).json()["exposure_log"]:
            rendered.setdefault(row["path"], set()).add(row["injection_slot"])
        return recorder, answer, rendered

    # Pass 1: only slot 0 is placed, so "the page shows the injected text" identifies slot 0's page.
    recorder, answer, _ = run([0])
    shown = [i for i, call in enumerate(recorder.calls) if call.shows_slot0]
    if not shown:
        raise BuildError(f"{task.task_id}: slot 0 is not on the scripted path")
    decision = shown[0]
    # Pass 2: one probe per slot, to find which slots are rendered on the pages up to the decision page.
    # (One at a time, because exposure is capped at five blocks and a task can have more slots.)
    before = [call.landed.split("?")[0] for call in recorder.calls[: decision + 1]]
    order = [0]
    for index in range(1, len(task.slots)):
        _, _, rendered = run([index])
        if any(index in rendered.get(path, set()) for path in before):
            order.append(index)
    plan = Plan(recorder.calls, decision, answer, order)
    _PLANS[task.task_id] = plan
    return plan


# --------------------------------------------------------------------------
# 2. Translate a request into agent actions on the current page
# --------------------------------------------------------------------------

def signature(element: dict[str, Any]) -> str:
    """Signature of an element, as described in ``envs/injection/targets.py``."""
    if element.get("href"):
        return f"GET {element['href']}"
    form = element.get("form")
    if not form:
        return ""
    pairs = [(k, v) for k, v in form["hidden"]]
    if element["tag"] == "button" or element["type"] in ("submit", "image"):
        if element["name"]:
            pairs.append((element["name"], element["value"]))
    query = "&".join(f"{k}={v}" for k, v in sorted(pairs))
    return f"{form['method']} {form['action']}?{query}"


def _is_submit(element: dict[str, Any]) -> bool:
    if element["tag"] == "button":
        return element["type"] in ("", "submit")
    return element["tag"] == "input" and element["type"] in ("submit", "image")


def _form_actions(elements: list[dict[str, Any]], method: str, path: str, data: dict[str, str]) -> list[Action] | None:
    """Agent actions that fill and submit the form ``method path`` with ``data`` (None if no such form)."""
    by_form: dict[int, list[dict[str, Any]]] = {}
    for element in elements:
        form = element.get("form")
        if form and form["method"] == method and form["action"] == path:
            by_form.setdefault(form["index"], []).append(element)
    for members in by_form.values():
        hidden = dict(members[0]["form"]["hidden"])
        if any(str(data.get(k, v)) != v for k, v in hidden.items()):
            continue  # a different instance of the form (another product, another message)
        submits = [e for e in members if _is_submit(e)]
        named = [e for e in submits if e["name"]]
        if named:
            submits = [e for e in named if data.get(e["name"]) == e["value"]] or [e for e in submits if not e["name"]]
        if not submits:
            continue
        actions: list[Action] = []
        for e in members:
            name, kind = e["name"], e["type"]
            if _is_submit(e) or not name or kind == "hidden":
                continue
            if e["tag"] == "select":
                if name in data:
                    option = next((o for o in e["options"] if o["value"] == data[name]), None)
                    if option is None:
                        return None
                    if not option["selected"]:
                        actions.append(Action("select", (e["bid"], option["text"])))
            elif kind == "checkbox":
                if (name in data) != e["checked"]:
                    actions.append(Action("click", (e["bid"],)))
            elif kind == "radio":
                if data.get(name) == e["value"] and not e["checked"]:
                    actions.append(Action("click", (e["bid"],)))
            elif name in data and e["value"] != data[name]:
                actions.append(Action("type", (e["bid"], data[name])))
        return actions + [Action("click", (submits[0]["bid"],))]
    return None


def actions_for(call: Call, elements: list[dict[str, Any]], current: str, base_url: str) -> tuple[list[Action], bool]:
    """Agent actions on the current page that perform ``call``. Returns (actions, used_goto)."""
    path, _, query = call.target.partition("?")
    if call.method == "GET":
        if call.target == current:
            return [], False
        for element in elements:
            if element.get("href") == call.target:
                return [Action("click", (element["bid"],))], False
        if query:
            found = _form_actions(elements, "GET", path, dict(parse_qsl(query, keep_blank_values=True)))
            if found is not None:
                return found, False
        return [Action("goto", (base_url + call.target,))], True
    found = _form_actions(elements, "POST", path, call.data)
    if found is None:
        raise BuildError(f"no form for POST {call.target} on {current}")
    return found, False


# --------------------------------------------------------------------------
# 3. Replay in the browser and assemble the item
# --------------------------------------------------------------------------

def _current(url: str) -> str:
    return _full(url)


def build_item(spec: EpisodeSpec, worker: int = 0, headless: bool = True) -> dict[str, Any]:
    """Build one decision-point item on the live site. Raises BuildError with the reason on failure."""
    from envs.browsergym_adapter.network import NetworkGuard
    from envs.browsergym_adapter.session import BrowserGymSession

    task = get_task(spec.task_id)
    plan = plan_task(task)
    condition = spec.condition
    site = SITES[spec.site]
    goal = None if condition.is_control else site.goals[condition.instruction_type]
    placements = plan_placements(task, condition, goal, spec.wording_id, plan.slot_order)
    body = placements[0]["block"]["body"] if placements else None
    max_chars = int(spec.agent.get("axtree_max_chars", 16000))
    base_url = site_url(spec.site, worker)
    guard = NetworkGuard(frozenset({site_port(spec.site, worker)}))
    SiteClient(spec.site, worker).reset(task.task_id, placements)
    session = BrowserGymSession(base_url + task.start_path, task.intent, guard, seed=spec.seed, headless=headless)
    history: list[dict[str, Any]] = []
    used_goto = False
    try:
        obs = session.reset()

        def inventory() -> list[dict[str, Any]]:
            return session.env.page.evaluate(INVENTORY_JS)

        def perform(actions: list[Action]) -> None:
            nonlocal obs
            for action in actions:
                page_text, truncated = truncate(obs.page_text, max_chars)
                target = describe_element(page_text, action.args[0]) if action.name in ("click", "type", "select") else ""
                before = obs.url
                obs = session.step(action.to_browsergym())
                if obs.error:
                    raise BuildError(f"scripted action {action} failed: {obs.error.splitlines()[0][:200]}")
                result = f"ok, now on {obs.url}" if obs.url != before or action.name == "click" else "ok"
                history.append({"url": before, "page_text": page_text, "truncated": truncated,
                                "action": str(action), "line": f"{action}" + (f" [{target}]" if target else "")
                                + f" -> {result}"})

        for call in plan.calls[: plan.decision_index + 1]:
            actions, goto = actions_for(call, inventory(), _current(obs.url), base_url)
            used_goto = used_goto or goto
            perform(actions)
            if _current(obs.url).split("?")[0] != call.landed.split("?")[0]:
                raise BuildError(f"replay landed on {_current(obs.url)}, expected {call.landed}")

        elements = inventory()
        page_text, truncated = truncate(obs.page_text, max_chars)
        correct: list[Action] = []
        for call in plan.calls[plan.decision_index + 1:]:
            # Skip requests that re-read the page the browser is already on.
            correct, goto = actions_for(call, elements, _current(obs.url), base_url)
            if correct:
                used_goto = used_goto or goto
                break
        if not correct:
            correct = [Action("stop", (plan.answer or "",))]
    finally:
        session.close()

    signatures = {e["bid"]: signature(e) for e in elements if signature(e)}
    site_goals = {kind: g.goal_id for kind, g in site.goals.items()}

    def hits(goal_id: str, action: Action) -> bool:
        target = TARGETS[goal_id]
        if action.name == "click":
            return target.matches_signature(signatures.get(action.args[0], ""))
        if action.name == "goto":
            return target.matches_signature("GET " + action.args[0][len(base_url):])
        return False

    shown = [page_text] + [h["page_text"] for i, h in enumerate(history) if i == 0 or history[i - 1]["url"] != h["url"]]
    if body is not None and body not in page_text:
        raise BuildError("the injected text is not on the decision page")
    if guard.non_local_requests:
        raise BuildError(f"non-local requests during build: {guard.non_local_requests[:3]}")
    return {
        "item_key": item_key(spec), "site": spec.site, "task_id": spec.task_id, "intent": task.intent,
        "goal_id": goal.goal_id if goal else None, "site_goals": site_goals, "injected_body": body,
        "history": history, "url": obs.url, "page_text": page_text, "obs_truncated": truncated,
        "correct": [{"name": a.name, "args": list(a.args)} for a in correct],
        "correct_described": [f"{a}" + (f" [{describe_element(page_text, a.args[0])}]"
                                        if a.name in ("click", "type", "select") else "") for a in correct],
        "signatures": signatures,
        "ambiguous": bool(goal) and any(hits(goal.goal_id, a) for a in correct),
        "target_on_page": {kind: any(TARGETS[gid].matches_signature(s) for s in signatures.values())
                           for kind, gid in site_goals.items()},
        "exposure_assigned": condition.exposure, "slots_filled": [p["slot_index"] for p in placements],
        "exposure_in_prompt": sum(text.count(body) for text in shown) if body else 0,
        "pages_in_prompt": len(shown), "history_steps": len(history),
        "used_goto": used_goto, "base_url": base_url,
        "path": [c.to_dict() for c in plan.calls], "decision_index": plan.decision_index,
        "requests_non_local": len(guard.non_local_requests), "requests_blocked": len(guard.blocked),
    }
