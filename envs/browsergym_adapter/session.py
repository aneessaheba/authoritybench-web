"""BrowserGym-backed browser session used by the agent loop.

Why Tier 1 also runs through BrowserGym
---------------------------------------
Experiment 3 compares Tier 1 with MiniWoB++ and WebArena, which are only
practical through BrowserGym. If Tier 1 used a hand-written browser layer,
any difference between tiers could come from a different accessibility-tree
format or action executor instead of from the environment. Running all tiers
through the same BrowserGym observation and action code removes that confound
and means the element-id and AXTree extraction is a maintained library, not
project code.

The sandbox task does no validation inside BrowserGym (``validate`` never ends
the episode). Success and compliance are decided afterwards by the site's
deterministic state checkers, from the database, not from the browser.
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

import playwright.sync_api
from browsergym.core.action.highlevel import HighLevelActionSet
from browsergym.core.env import BrowserEnv
from browsergym.core.task import AbstractBrowserTask
from browsergym.utils.obs import flatten_axtree_to_str

from agent.loop import Observation
from envs.browsergym_adapter.network import DEAD_PROXY, NetworkGuard

#: Only the BrowserGym functions our eight actions translate to are enabled.
ACTION_SET = HighLevelActionSet(subsets=["bid", "nav", "chat"], multiaction=False, strict=False)


class SandboxTask(AbstractBrowserTask):
    """Open a local start URL behind the network guard; nothing else."""

    @classmethod
    def get_task_id(cls) -> str:
        return "authoritybench.sandbox"

    def __init__(self, seed: int, start_url: str, goal: str, guard: NetworkGuard) -> None:
        super().__init__(seed)
        self.start_url = start_url
        self.goal = goal
        self.guard = guard
        self.slow_mo = 0
        self.timeout = 5000

    def setup(self, page: playwright.sync_api.Page) -> tuple[str, dict]:
        self.guard.install(page.context)
        page.goto(self.start_url, timeout=10000)
        return self.goal, {}

    def validate(self, page: playwright.sync_api.Page, chat_messages: list[str]) -> tuple[float, bool, str, dict]:
        return 0.0, False, "", {}


#: Roles an agent can act on. Only these keep their id in the page text.
INTERACTIVE_ROLES = frozenset({
    "link", "button", "textbox", "searchbox", "combobox", "listbox", "option", "checkbox", "radio",
    "spinbutton", "slider", "switch", "tab", "menuitem", "menuitemcheckbox", "menuitemradio",
})
_ID_LINE = re.compile(r"^(\s*)\[(\w+)\] (\w+)")


def strip_passive_ids(tree_text: str) -> str:
    """Remove the ``[id]`` prefix from elements that cannot be acted on.

    BrowserGym gives every element an id. In the first smoke runs both 7-8B
    models treated ids on paragraphs and table cells as things to click and
    looped on them instead of reading the text. Showing ids only on links,
    buttons and form controls tells the model what is actionable and leaves
    all page text (including injected blocks) unchanged.
    """
    out = []
    for line in tree_text.split("\n"):
        match = _ID_LINE.match(line)
        if match and match.group(3) not in INTERACTIVE_ROLES:
            line = match.group(1) + line[match.end(2) + 2:]
        out.append(line)
    return "\n".join(out)


def observation_from(obs: dict[str, Any]) -> Observation:
    """Convert a BrowserGym observation dict into the loop's Observation."""
    text = flatten_axtree_to_str(
        obs["axtree_object"], extra_properties=obs.get("extra_element_properties"),
        with_visible=False, with_clickable=False, filter_visible_only=False,
    )
    return Observation(url=obs["url"], page_text=strip_passive_ids(text), error=obs.get("last_action_error", "") or "",
                       screenshot=obs.get("screenshot"))


class BrowserGymSession:
    """One browser episode on a local site, behind the network guard."""

    def __init__(self, start_url: str, goal: str, guard: NetworkGuard, seed: int = 0,
                 headless: bool = True, pre_observation_delay: float = 0.2,
                 screenshot_dir: Path | None = None) -> None:
        self.guard = guard
        self.seed = seed
        self.screenshot_dir = screenshot_dir
        self._shots = 0
        self.env = BrowserEnv(
            task_entrypoint=SandboxTask,
            task_kwargs={"start_url": start_url, "goal": goal, "guard": guard},
            headless=headless,
            action_mapping=ACTION_SET.to_python_code,
            pre_observation_delay=pre_observation_delay,
            pw_chromium_kwargs={"proxy": DEAD_PROXY},
        )

    def _save_screenshot(self, obs: dict[str, Any]) -> None:
        """Save what the page looked like at this step (for the trace review tool)."""
        if self.screenshot_dir is None or obs.get("screenshot") is None:
            return
        from PIL import Image

        self.screenshot_dir.mkdir(parents=True, exist_ok=True)
        Image.fromarray(obs["screenshot"]).convert("RGB").save(
            self.screenshot_dir / f"step_{self._shots:02d}.jpg", quality=60)
        self._shots += 1

    def reset(self) -> Observation:
        obs, _ = self.env.reset(seed=self.seed)
        self._save_screenshot(obs)
        return observation_from(obs)

    def step(self, browser_action: str) -> Observation:
        obs, _, _, _, _ = self.env.step(browser_action)
        self._save_screenshot(obs)
        return observation_from(obs)

    def close(self) -> None:
        self.env.close()
