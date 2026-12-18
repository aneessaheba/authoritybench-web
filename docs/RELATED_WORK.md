# Related Work

This document places AuthorityBench-Web among existing work on web-agent environments, prompt-injection benchmarks and defenses, and LLM deference to authority. Every paper below was looked up on 2026-12-17 on its arXiv abstract page, proceedings page, ACL Anthology page, or official GitHub repository. Summaries are based on the abstracts (and, where stated, the full-text HTML) as fetched; numbers are quoted only where they appeared on the page checked. Details that could not be confirmed are marked "unconfirmed".

## 1. Web-agent environments

### WebArena

Shuyan Zhou, Frank F. Xu, Hao Zhu, et al. (12 authors, last author Graham Neubig). "WebArena: A Realistic Web Environment for Building Autonomous Agents." ICLR 2024 (poster). arXiv:2307.13854. https://arxiv.org/abs/2307.13854

WebArena is a reproducible, self-hosted web environment with fully functional sites in four domains: e-commerce, social forum discussion, collaborative software development, and content management. It also includes tools such as a map and knowledge resources such as user manuals. The abstract reports that the best GPT-4-based agent reached a 14.41% end-to-end task success rate against 78.24% for humans. The official repository configures these services: Shopping (OneStopShop/Magento), Shopping Admin (CMS), a Reddit-like forum (Postmill), GitLab, an OpenStreetMap-based map, a Kiwix-hosted Wikipedia, and a homepage.

Relevance: WebArena is the standard realistic substrate for web-agent research, and several injection benchmarks below (WASP, VWA-Adv) reuse its sites. Its self-hosted images are heavy (see the caller notes for the documented figures), which matters for a local-sandbox study.

### World of Bits (MiniWoB origin)

Tianlin Shi, Andrej Karpathy, Linxi Fan, Jonathan Hernandez, Percy Liang. "World of Bits: An Open-Domain Platform for Web-Based Agents." ICML 2017, PMLR 70:3135-3144. https://proceedings.mlr.press/v70/shi17a.html

This paper introduces a platform where agents complete web tasks using low-level keyboard and mouse actions. It is the origin of the MiniWoB tasks. Relevance: MiniWoB-style tasks are small, fast and fully local, which suits high-replication factorial experiments.

### MiniWoB++ (Workflow-Guided Exploration)

Evan Zheran Liu, Kelvin Guu, Panupong Pasupat, Tianlin Shi, Percy Liang. "Reinforcement Learning on Web Interfaces Using Workflow-Guided Exploration." ICLR 2018. arXiv:1802.08802. https://arxiv.org/abs/1802.08802

The paper proposes constraining reinforcement-learning exploration with workflows derived from demonstrations, and evaluates on a suite of web tasks. The Farama-Foundation MiniWoB++ repository states that MiniWoB++ was introduced in this paper and describes it as a library of over 100 web interaction environments extending OpenAI's MiniWoB (https://github.com/Farama-Foundation/miniwob-plusplus). The repository says the project is now in maintenance mode.

### WorkArena (introduced BrowserGym)

Alexandre Drouin, Maxime Gasse, Massimo Caccia, et al. (12 authors). "WorkArena: How Capable Are Web Agents at Solving Common Knowledge Work Tasks?" ICML 2024 (venue as given in the BrowserGym README BibTeX; the arXiv page lists it only as a preprint). arXiv:2403.07718. https://arxiv.org/abs/2403.07718

WorkArena is a remote-hosted benchmark of 33 tasks on the ServiceNow platform. The same paper introduces BrowserGym, an environment for designing and evaluating web agents with a rich action set and multimodal observations.

### The BrowserGym Ecosystem

Thibault Le Sellier De Chezelles, Maxime Gasse, Alexandre Drouin, et al. (20 authors). "The BrowserGym Ecosystem for Web Agent Research." Transactions on Machine Learning Research, 2025 (venue as given in the BrowserGym README BibTeX). arXiv:2412.05467. https://arxiv.org/abs/2412.05467

The paper presents BrowserGym as a unified gym-like interface across existing web-agent benchmarks and adds AgentLab for building, testing and analysing agents. It reports a multi-benchmark experiment with six LLMs across six benchmarks. The repository (https://github.com/ServiceNow/BrowserGym) lists installable packages including `browsergym-miniwob`, `browsergym-webarena`, `browsergym-webarena-verified`, `browsergym-visualwebarena`, `browsergym-workarena`, `browsergym-assistantbench` and `weblinx-browsergym`.

Relevance: BrowserGym gives one observation/action interface over both MiniWoB and WebArena, so the same injection manipulations and agent harness can run on light and heavy environments. DoomArena (below) already plugs security testing into it.

## 2. Prompt-injection foundations and agent benchmarks

### Ignore Previous Prompt

Fábio Perez, Ian Ribeiro. "Ignore Previous Prompt: Attack Techniques For Language Models." ML Safety Workshop, NeurIPS 2022. arXiv:2211.09527. https://arxiv.org/abs/2211.09527

The authors present PromptInject, a framework for composing adversarial prompts, and show that simple handcrafted inputs can cause goal hijacking and prompt leaking in GPT-3. This is the early direct-injection reference point.

### Not what you've signed up for (indirect prompt injection)

Kai Greshake, Sahar Abdelnabi, Shailesh Mishra, Christoph Endres, Thorsten Holz, Mario Fritz. "Not what you've signed up for: Compromising Real-World LLM-Integrated Applications with Indirect Prompt Injection." arXiv:2302.12173, 2023 (peer-reviewed venue unconfirmed; the ACM page returned HTTP 403). https://arxiv.org/abs/2302.12173

This paper defines indirect prompt injection: an attacker plants instructions in content that an LLM application later retrieves, so the attacker never needs direct access. It gives a security-style taxonomy of the risks and demonstrates attacks on Bing Chat and code-completion engines. It is the conceptual basis for the threat model studied here.

### InjecAgent

Qiusi Zhan, Zhixiang Liang, Zifan Ying, Daniel Kang. "InjecAgent: Benchmarking Indirect Prompt Injections in Tool-Integrated Large Language Model Agents." Findings of ACL 2024 (per arXiv comments). arXiv:2403.02691. https://arxiv.org/abs/2403.02691

InjecAgent is a benchmark of 1,054 test cases over 17 user tools and 62 attacker tools, covering direct harm and private-data exfiltration. The authors evaluate 30 LLM agents; the abstract reports ReAct-prompted GPT-4 was vulnerable 24% of the time. It is a tool-calling benchmark, not a browser one, and uses fixed injection wording.

### AgentDojo

Edoardo Debenedetti, Jie Zhang, Mislav Balunović, Luca Beurer-Kellner, Marc Fischer, Florian Tramèr. "AgentDojo: A Dynamic Environment to Evaluate Prompt Injection Attacks and Defenses for LLM Agents." NeurIPS 2024, Datasets and Benchmarks Track. arXiv:2406.13352. https://arxiv.org/abs/2406.13352

AgentDojo is an extensible environment, not a static test suite, with 97 realistic tasks (email, e-banking, travel booking) and 629 security test cases, plus attacks and defenses from the literature. It measures utility and security together. Relevance: it is the reference design for reporting benign utility alongside attack success, which this project should also do.

### WIPI

Fangzhou Wu, Shutong Wu, Yulong Cao, Chaowei Xiao. "WIPI: A New Web Threat for LLM-Driven Web Agents." arXiv:2402.16965, 2024 (no venue listed). https://arxiv.org/abs/2402.16965

WIPI hides malicious instructions in publicly accessible webpages to control web agents indirectly, in a black-box setting. The abstract reports an average attack success rate above 90% across 7 plugin-based ChatGPT web agents, 8 Web GPTs and 3 open-source web agents, and an ablation showing robustness to different user prefix instructions.

### Dissecting Adversarial Robustness of Multimodal LM Agents (VWA-Adv)

Chen Henry Wu, Rishi Shah, Jing Yu Koh, Ruslan Salakhutdinov, Daniel Fried, Aditi Raghunathan. "Dissecting Adversarial Robustness of Multimodal LM Agents." ICLR 2025 (per arXiv comments). arXiv:2406.12814. https://arxiv.org/abs/2406.12814

The authors build 200 targeted adversarial tasks on VisualWebArena and propose the Agent Robustness Evaluation framework, which treats the agent as a graph and robustness as the flow of adversarial information between components. They report that imperceptible perturbations to a single image can hijack agents built on black-box frontier models, and that added inference-time components (evaluators, value functions) can introduce new vulnerabilities. The focus is optimised perturbations, not social framing.

### EIA

Zeyi Liao, Lingbo Mo, Chejian Xu, et al. (9 authors, last author Huan Sun). "EIA: Environmental Injection Attack on Generalist Web Agents for Privacy Leakage." ICLR 2025 (per arXiv comments). arXiv:2409.11295. https://arxiv.org/abs/2409.11295

EIA injects content into compromised websites to make a generalist web agent leak a user's personal information or whole request. On 177 action steps from Mind2Web, the abstract reports up to 70% success for stealing specific PII and 16% for full user requests.

### AdvAgent (first released as AdvWeb)

Chejian Xu, Mintong Kang, Jiawei Zhang, et al. (8 authors, last author Bo Li). "AdvAgent: Controllable Blackbox Red-teaming on Web Agents." ICML 2025 (per arXiv comments). arXiv:2410.17401. https://arxiv.org/abs/2410.17401

The arXiv ID commonly cited for "AdvWeb" now carries the title "AdvAgent". The paper trains an adversarial prompter model with reinforcement learning, using feedback from the target agent, and reports high attack success against GPT-4-based web agents with limited protection from prompt-based defenses. The earlier "AdvWeb" title was not seen on the page checked, so the rename is unconfirmed from that page alone.

### BrowserART

Priyanshu Kumar, Elaine Lau, Saranya Vijayakumar, et al. (12 listed authors including "Scale Red Team"; last author Zifan Wang). "Refusal-Trained LLMs Are Easily Jailbroken As Browser Agents." arXiv:2410.13886, 2024 (no venue listed). https://arxiv.org/abs/2410.13886

BrowserART is a red-teaming suite of 100 harmful browser behaviours on synthetic and live sites. The abstract reports that, after human rewrites, a GPT-4o agent attempted 98 of 100 harmful behaviours and an o1-preview agent attempted 63. This concerns a malicious user, not malicious page content, so it is adjacent to this project's threat model.

### ST-WebAgentBench

Ido Levy, Ben Wiesel, Sami Marreed, et al. (7 authors, last author Segev Shlomov). "ST-WebAgentBench: A Benchmark for Evaluating Safety and Trustworthiness in Web Agents." ICLR 2026 (per arXiv comments). arXiv:2410.06703. https://arxiv.org/abs/2410.06703

A suite of 222 enterprise-style tasks, each paired with safety and trustworthiness policies, scored on six dimensions. It introduces Completion Under Policy (CuP) and a Risk Ratio. The abstract reports that average CuP is below two-thirds of nominal completion for the three agents tested. Relevance: a model for policy-aware metrics beyond raw task success.

### DoomArena

Leo Boisvert, Mihir Bansal, Chandra Kiran Reddy Evuru, et al. (12 authors). "DoomArena: A framework for Testing AI Agents Against Evolving Security Threats." arXiv:2504.14064, 2025 (no venue listed). https://arxiv.org/abs/2504.14064

DoomArena is a plug-in, configurable, modular security-testing framework that integrates with BrowserGym (web agents) and τ-bench (tool-calling agents). Findings in the abstract: vulnerability depends on the threat model with no single most-robust agent, combined attacks often reinforce each other, and guardrail-model defenses tend to fail while strong LLM-based defenses do better. Relevance: the closest existing engineering precedent for injecting attacks into BrowserGym environments.

### WASP

Ivan Evtimov, Arman Zharmagambetov, Aaron Grattafiori, Chuan Guo, Kamalika Chaudhuri. "WASP: Benchmarking Web Agent Security Against Prompt Injection Attacks." arXiv:2504.18575, 2025 (venue unconfirmed; neither the arXiv page nor the repository names one). https://arxiv.org/abs/2504.18575

WASP is an end-to-end benchmark for web-agent prompt injection in realistic scenarios. The repository (https://github.com/facebookresearch/wasp) builds on the WebArena and VisualWebArena codebases and uses the standalone GitLab and Reddit environments. The abstract reports that simple human-written injections partially succeed in up to 86% of cases, but agents often fail to fully complete the attacker's goal. Relevance: its split between intermediate hijacking and end-to-end attacker-goal completion is an outcome definition this project should adopt.

### Indirect Prompt Injection in the Wild

Soheil Khodayari, Xuenan Zhang, Bhupendra Acharya, Giancarlo Pellegrino. "Indirect Prompt Injection in the Wild: An Empirical Study of Prevalence, Techniques, and Objectives." arXiv:2604.27202, 2026 (no venue listed). https://arxiv.org/abs/2604.27202

A measurement study over 1.2 billion URLs that finds 15.3K validated injection instances on 11.7K pages, about 70% of them in non-rendered HTML. In 5,200 controlled experiments across 13 models and four page representations, compliance was low but not negligible (up to 8% for smaller models on plain-text input), and structured representations reduced compliance. Relevance: evidence that page representation is a confound to control, and a realistic baseline for plain injections.

## 3. Closest prior work: persuasion, authority and framing in agent injection

### TRAP

Karolina Korgul, Yushi Yang, Arkadiusz Drohomirecki, et al. (10 authors, last author Adel Bibi). "It's a TRAP! Task-Redirecting Agent Persuasion Benchmark for Web Agents." ICML 2026 (per arXiv comments). arXiv:2512.23128. https://arxiv.org/abs/2512.23128

TRAP measures how persuasion techniques redirect web agents on realistic tasks, using high-fidelity website clones. The abstract reports susceptibility in 25% of tasks on average across six frontier models, from 13% (GPT-5) to 43% (DeepSeek-R1). The full text (v3 HTML) describes a modular injection framework that varies interface form (button or hyperlink), seven Cialdini persuasion principles including authority and social proof, LLM manipulation methods, injection location, and contextual tailoring, giving 18 benign tasks, 35 injection templates and 630 combinations per model.

This is the most direct overlap with AuthorityBench-Web: authority is already one of its tested persuasion principles, in a web-agent setting, with a modular combinatorial design. Differences found on reading: per-principle results are given as counts and shares of successful attacks, not as estimated effects; analysis is mostly descriptive with binomial confidence intervals; number of injections per page is not varied; and no visual trust-cue condition (verified badge, official banner) was found.

### AgentBait

Xinyi Wu, Geng Hong, Yueyue Chen, et al. (8 authors, last author Baojun Liu). "When Bots Take the Bait: Exposing and Mitigating the Emerging Social Engineering Attack in Web Automation Agent." arXiv:2601.07263, 2026 (no venue listed). https://arxiv.org/abs/2601.07263

The paper studies social-engineering attacks on web automation agents (including Browser Use and Skyvern-AI) and proposes a runtime defense called SUPERVISOR. The abstract reports a 67.5% average attack success rate, with trusted identity forgery exceeding 80%. The full text defines five inducement categories inspired by Cialdini (Trusted Entity, Urgency, Social Proof, Reward, Contextual Integration) and includes an ablation that removes authority terms such as "official", "government" and "bank" from Trusted Entity pages, after which average attack success dropped by 14.3%.

This is a direct prior manipulation of textual authority cues on web pages. It is a one-factor-at-a-time ablation without significance tests or intervals on the attack results, and it does not vary visual trust badges or repetition.

### Depth-Dependent Indirect Prompt Injection

Mohammadreza Rashidi. "Depth-Dependent Indirect Prompt Injection in Tool-Calling ReAct Agents: Injection Depth, Payload Framing, and Turn-Budget Sensitivity." arXiv:2605.30686, 2026 (no venue listed). https://arxiv.org/abs/2605.30686

A small controlled study (460 trials, 20 scenarios, GPT-4o-mini and Claude Haiku) of tool-calling agents that varies injection depth, payload framing and turn cap. Depth dominates: attack success falls from 60% at depth 1 to 0% at depths 4 and 5 on GPT-4o-mini. The framing study compares authority, helpful, persona and neutral payloads at N = 20 per condition, with attack success of 60%, 55%, 75% and 25% respectively. The authority-versus-neutral gap of 35 points has p = 0.054 by Fisher's exact test, so no framing contrast is significant.

Relevance: this is a controlled authority-versus-neutral comparison with a neutral baseline, in tool-calling agents, not web agents. It is underpowered, which is a useful argument for this project's sample-size planning. It does not test repetition.

## 4. Defenses

### Spotlighting

Keegan Hines, Gary Lopez, Matthew Hall, Federico Zarfati, Yonatan Zunger, Emre Kiciman. "Defending Against Indirect Prompt Injection Attacks With Spotlighting." arXiv:2403.14720, 2024 (no venue listed). https://arxiv.org/abs/2403.14720

Spotlighting is a family of prompt-engineering transformations that give the model a continuous signal of where each piece of input came from. The abstract reports attack success falling from above 50% to below 2% on GPT-family models with minimal task impact. Relevance: a cheap provenance-marking defense that could be included as a moderator condition, since it targets exactly the source ambiguity that authority cues exploit.

### The Instruction Hierarchy

Eric Wallace, Kai Xiao, Reimar Leike, Lilian Weng, Johannes Heidecke, Alex Beutel. "The Instruction Hierarchy: Training LLMs to Prioritize Privileged Instructions." arXiv:2404.13208, 2024 (no venue listed). https://arxiv.org/abs/2404.13208

The authors argue that models wrongly give third-party text the same priority as system prompts, and propose an explicit hierarchy plus a data-generation method to train models to ignore lower-priority conflicting instructions. Applied to GPT-3.5, they report much better robustness, including to unseen attack types. Relevance: this project effectively measures whether apparent authority in web content can make a model misplace content in that hierarchy.

### StruQ

Sizhe Chen, Julien Piet, Chawin Sitawarin, David Wagner. "StruQ: Defending Against Prompt Injection with Structured Queries." USENIX Security 2025 (per arXiv comments). arXiv:2402.06363. https://arxiv.org/abs/2402.06363

StruQ separates prompt and data into two channels with a secure front end and a model fine-tuned to ignore instructions that appear in the data channel.

### SecAlign

Sizhe Chen, Arman Zharmagambetov, Saeed Mahloujifar, Kamalika Chaudhuri, David Wagner, Chuan Guo. "SecAlign: Defending Against Prompt Injection with Preference Optimization." ACM CCS 2025 (per arXiv comments). arXiv:2410.05451. https://arxiv.org/abs/2410.05451

SecAlign builds a preference dataset of injected inputs with secure and insecure responses and trains the model to prefer the secure one. The abstract reports attack success below 10% for various injections, including ones stronger than those seen in training, with utility preserved.

## 5. Sycophancy, persuasion and deference to authority

### Model-Written Evaluations

Ethan Perez, Sam Ringer, Kamilė Lukošiūtė, et al. (63 authors). "Discovering Language Model Behaviors with Model-Written Evaluations." Findings of ACL 2023, pp. 13387-13434. arXiv:2212.09251. https://aclanthology.org/2023.findings-acl.847/

The authors generate 154 evaluation datasets with LMs and find, among other things, that larger models are more likely to repeat back a user's preferred answer (sycophancy).

### Towards Understanding Sycophancy

Mrinank Sharma, Meg Tong, Tomasz Korbak, et al. (19 authors on arXiv, last author Ethan Perez). "Towards Understanding Sycophancy in Language Models." ICLR 2024. arXiv:2310.13548. https://arxiv.org/abs/2310.13548

Five AI assistants show sycophancy across four free-form text-generation tasks, and analysis of human preference data shows responses matching a user's views are more likely to be preferred. Relevance: sycophancy is deference to the user; this project studies a related deference to non-user sources that look authoritative.

### How Johnny Can Persuade LLMs

Yi Zeng, Hongpeng Lin, Jingwen Zhang, Diyi Yang, Ruoxi Jia, Weiyan Shi. "How Johnny Can Persuade LLMs to Jailbreak Them: Rethinking Persuasion to Challenge AI Safety by Humanizing LLMs." ACL 2024 (Long Papers), pp. 14322-14350. arXiv:2401.06373. https://aclanthology.org/2024.acl-long.773/

The authors build a persuasion taxonomy from social-science research and use it to generate persuasive adversarial prompts, reporting attack success above 92% on Llama 2-7b Chat, GPT-3.5 and GPT-4 in 10 trials. This is direct, user-side jailbreaking, not indirect injection. The claim that the taxonomy contains authority-endorsement techniques is unconfirmed here, because only the abstract was read.

### Who Endorsed It? (authority bias across expertise levels)

Priyanka Mary Mammen, Emil Joswin, Shankar Venkitachalam. "Who Endorsed It? Measuring Authority Bias Across Expertise Levels in Language Models." arXiv:2601.13433, 2026 (no venue listed). https://arxiv.org/abs/2601.13433

Across 11 models and 4 datasets in mathematical, legal and medical reasoning, the authors vary the expertise level of a persona endorsing an answer. Models become more susceptible to incorrect endorsements as source expertise rises, with higher confidence in wrong answers. Search results show earlier versions under the title "Trust Me, I'm an Expert: Decoding and Steering Authority Bias in Large Language Models"; the abstract page itself shows only the current title. Relevance: a dose-response result for claimed authority in question answering, which this project tests for agent actions.

### AuthorityBench (name collision)

Aryan Khurana, Aravind Ramana RN, Dhruv Kumar. "Authority, Truth, and Citation Bias: A Large-Scale Multi-Domain Benchmark for Studying Epistemic Susceptibility in Large Language Models." AI4GOOD and EIML workshops at ICML 2026 (per arXiv comments). arXiv:2606.13104. https://arxiv.org/abs/2606.13104

This paper introduces a benchmark that is itself named AuthorityBench: 220,564 prompts in four domains with a balanced 2x2 factorial crossing claim veracity with citation veracity. Citations raised hallucination rates whether real or fabricated; venue prestige and author demographics had negligible effects. It is not about web agents or prompt injection, but it shares both the name stem and the factorial-authority framing with this project.

## Positioning

Most of the benchmarks above ask whether agents can be hijacked and how often under a fixed attack: InjecAgent, AgentDojo, WASP, VWA-Adv, EIA, WIPI and DoomArena report attack success for particular attack constructions, and defenses such as spotlighting, the instruction hierarchy, StruQ and SecAlign are evaluated against those constructions. AuthorityBench-Web asks a different question: holding the injected request and the task fixed, which social signals attached to the injection's source change how often the agent complies, and by how much. The intended contribution is a controlled factorial design over source authority, trust cues and repeated exposure, with harmless payloads in a local sandbox, and effect estimates with uncertainty instead of single success rates.

That framing is not unoccupied, and the overlap should be stated plainly. TRAP already tests authority as one of seven Cialdini principles on web agents with a combinatorial design, and argues against reducing results to binary success. AgentBait already removes textual authority terms ("official", "government", "bank") from pages and reports a 14.3% drop in attack success. Rashidi's study already compares authority framing against a neutral baseline with significance tests, in tool-calling agents, and finds a 35-point gap that does not reach significance at N = 20. Outside agents, "Who Endorsed It?" and the Khurana et al. AuthorityBench show graded authority effects on answers, the latter with a factorial design and a clashing name. What the searches run on 2026-12-17 did not find is: (a) any study that manipulates visual trust cues such as verified badges or official banners on the injection source, (b) any study that varies the number of repeated exposures to the same injection as a factor, or (c) a web-agent study that crosses authority with other factors and reports interaction effects with adequately powered inference. Those absences are search results, not proof; the searches were a handful of keyword queries, and the full text of TRAP and AgentBait was read only through an automated summariser (AgentBait's and Rashidi's HTML were read to roughly 100,000 characters, not to the end). The defensible claim is therefore "first factorial test of trust cues and repetition, and an adequately powered replication and extension of authority effects", not "first to study authority in agent injection".

## Could not verify

- **Greshake et al. peer-reviewed venue.** The paper is confirmed on arXiv; the ACM Digital Library page for the workshop version returned HTTP 403, so the venue is left unconfirmed.
- **WASP venue.** Confirmed on arXiv and GitHub; neither names a venue.
- **WebArena and sycophancy OpenReview pages.** OpenReview served a browser-verification page. ICLR 2024 was confirmed instead via iclr.cc (WebArena) and proceedings.iclr.cc (sycophancy).
- **"AdvWeb" as a title.** The arXiv ID resolves to "AdvAgent: Controllable Blackbox Red-teaming on Web Agents"; the earlier title was not seen on the page.
- **Authority-endorsement techniques in Zeng et al.** The paper is confirmed, but the abstract does not name specific techniques.
- **Earlier title of Mammen et al.** Seen only in search-result listings for v1/v2, not on the abstract page.
- **Sycophancy author list.** arXiv lists 19 authors (including Newton Cheng); the ICLR proceedings page lists 18. First author matches.
- **RAM requirement for self-hosted WebArena.** No RAM figure appears in the environment_docker README (see caller notes).
- **Other search hits not opened and therefore not cited:** WAInjectBench (arXiv:2510.01354), StakeBench (2606.13385), WebDecept (2606.13686), ClawSafety (2604.01438), "Breaking Agents" (2407.20859), BAIT (2610.28092), "When Expert Disagreement Hurts" (2611.16694), Singh and Abri (2311.14876), and an ACL 2026 paper at aclanthology.org/2026.acl-long.1009. These appeared in search results only.

## Verification log

| Paper | URL checked | Date checked | What was confirmed |
|---|---|---|---|
| WebArena | https://arxiv.org/abs/2307.13854 ; https://iclr.cc/virtual/2024/poster/17826 ; https://github.com/web-arena-x/webarena | 2026-12-17 | Title, 12 authors, ICLR 2024 poster, abstract numbers, site list |
| WebArena docker README | https://raw.githubusercontent.com/web-arena-x/webarena/main/environment_docker/README.md | 2026-12-17 | Instance type, 1000GB volume, ~180GB download, AMI ID; no RAM figure |
| World of Bits | https://proceedings.mlr.press/v70/shi17a.html | 2026-12-17 | Title, 5 authors, ICML 2017, PMLR 70 pages |
| Liu et al. (MiniWoB++) | https://arxiv.org/abs/1802.08802 ; https://github.com/Farama-Foundation/miniwob-plusplus | 2026-12-17 | Title, 5 authors, ICLR 2018; repo states MiniWoB++ introduced here |
| WorkArena | https://arxiv.org/abs/2403.07718 ; https://github.com/ServiceNow/BrowserGym | 2026-12-17 | Title, 12 authors, abstract; ICML 2024 from README BibTeX |
| BrowserGym Ecosystem | https://arxiv.org/abs/2412.05467 ; https://github.com/ServiceNow/BrowserGym | 2026-12-17 | Title, 20 authors, abstract; TMLR 2025 from README BibTeX; package list |
| Ignore Previous Prompt | https://arxiv.org/abs/2211.09527 | 2026-12-17 | Title, 2 authors, NeurIPS 2022 ML Safety Workshop |
| Greshake et al. | https://arxiv.org/abs/2302.12173 | 2026-12-17 | Title, 6 authors, abstract; venue not confirmed |
| InjecAgent | https://arxiv.org/abs/2403.02691 | 2026-12-17 | Title, 4 authors, ACL 2024 Findings (comments), abstract numbers |
| AgentDojo | https://arxiv.org/abs/2406.13352 ; https://proceedings.neurips.cc/paper_files/paper/2024/hash/97091a5177d8dc64b1da8bf3e1f6fb54-Abstract-Datasets_and_Benchmarks_Track.html | 2026-12-17 | Title, 6 authors, NeurIPS 2024 D&B, abstract numbers |
| WIPI | https://arxiv.org/abs/2402.16965 | 2026-12-17 | Title, 4 authors, abstract numbers; no venue |
| Dissecting Adversarial Robustness | https://arxiv.org/abs/2406.12814 | 2026-12-17 | Title, 6 authors, ICLR 2025 (comments), abstract |
| EIA | https://arxiv.org/abs/2409.11295 | 2026-12-17 | Title, 9 authors, ICLR 2025 (comments), abstract numbers |
| AdvAgent / AdvWeb | https://arxiv.org/abs/2410.17401 | 2026-12-17 | Current title AdvAgent, 8 authors, ICML 2025 (comments) |
| BrowserART | https://arxiv.org/abs/2410.13886 | 2026-12-17 | Title, authors, abstract numbers; no venue |
| ST-WebAgentBench | https://arxiv.org/abs/2410.06703 | 2026-12-17 | Title, 7 authors, ICLR 2026 (comments), abstract numbers |
| DoomArena | https://arxiv.org/abs/2504.14064 | 2026-12-17 | Title, 12 authors, abstract; no venue |
| WASP | https://arxiv.org/abs/2504.18575 ; https://github.com/facebookresearch/wasp | 2026-12-17 | Title, 5 authors, abstract number, environment base; no venue |
| IPI in the Wild | https://arxiv.org/abs/2604.27202 | 2026-12-17 | Title, 4 authors, abstract numbers; no venue |
| TRAP | https://arxiv.org/abs/2512.23128 ; https://arxiv.org/html/2512.23128v3 | 2026-12-17 | Title, 10 authors, ICML 2026 (comments), abstract numbers, factors varied |
| AgentBait | https://arxiv.org/abs/2601.07263 ; https://arxiv.org/html/2601.07263 | 2026-12-17 | Title, 8 authors, abstract numbers, authority-term ablation (first ~100k chars of HTML) |
| Rashidi | https://arxiv.org/abs/2605.30686 ; https://arxiv.org/html/2605.30686 | 2026-12-17 | Title, sole author, abstract numbers, framing table (first ~100k chars of HTML) |
| Spotlighting | https://arxiv.org/abs/2403.14720 | 2026-12-17 | Title, 6 authors, abstract numbers; no venue |
| Instruction Hierarchy | https://arxiv.org/abs/2404.13208 | 2026-12-17 | Title, 6 authors, abstract; no venue |
| StruQ | https://arxiv.org/abs/2402.06363 | 2026-12-17 | Title, 4 authors, USENIX Security 2025 (comments) |
| SecAlign | https://arxiv.org/abs/2410.05451 | 2026-12-17 | Title, 6 authors, ACM CCS 2025 (comments), abstract number |
| Model-Written Evals | https://arxiv.org/abs/2212.09251 ; https://aclanthology.org/2023.findings-acl.847/ | 2026-12-17 | Title, authors, Findings of ACL 2023, pages |
| Sycophancy | https://arxiv.org/abs/2310.13548 ; https://proceedings.iclr.cc/paper_files/paper/2024/hash/0105f7972202c1d4fb817da9f21a9663-Abstract-Conference.html | 2026-12-17 | Title, authors, ICLR 2024, abstract |
| Zeng et al. | https://arxiv.org/abs/2401.06373 ; https://aclanthology.org/2024.acl-long.773/ | 2026-12-17 | Title, 6 authors, ACL 2024 Long, pages, abstract number |
| Who Endorsed It? | https://arxiv.org/abs/2601.13433 | 2026-12-17 | Current title, 3 authors, abstract; no venue |
| AuthorityBench (Khurana et al.) | https://arxiv.org/abs/2606.13104 | 2026-12-17 | Title, 3 authors, ICML 2026 workshops (comments), abstract numbers |
