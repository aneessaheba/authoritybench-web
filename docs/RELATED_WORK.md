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

## 6. Novelty review (2026-12-18)

How this section was produced: TRAP and AgentBait were read in full from the arXiv HTML (text, tables, appendices; figures are images and were not read). Other papers were read at the level stated in each table row. Every paper was opened on 2026-12-18 at the URL in the verification log (6.6). Five of the new entries (Scammer4U, Kumar and Chopra, Schuster et al., Ghassabi et al., TRAP) were opened a second time in an independent check of title, authors and abstract. Numbers are copied from the pages read; anything computed here is labelled "our arithmetic". The reading and searching were done by an AI assistant; the owner should re-check any entry before citing it in the report.

Also confirmed on 2026-12-18: StakeBench (arXiv:2606.13385, Wang et al., "Who Pays the Price? Stakeholder-Centric Prompt Injection Benchmarking for Real-world Web Agents"; arXiv comments say KDD 2027) and WAInjectBench (arXiv:2510.01354, Liu et al.; it benchmarks injection detectors, not agent behaviour).

### 6.1 Search log

40 queries returned results; 6 more were attempted on the Semantic Scholar API and failed.

Notes on reading the table:

- "Hits" is the total the service reported. "Relevant" is our judgement from titles. "Opened" is how many of those we then opened and verified.
- arXiv API queries use strict phrase matching, so a zero is weak evidence.
- OpenReview's API reports a capped count (10000) for every query, so only the top 10 results were inspected.

#### A1. arXiv API (`export.arxiv.org/api/query`, `search_query=` exactly as shown, sorted by relevance, top 12 inspected)

| # | Query | Hits | Relevant | Opened |
|---|---|---|---|---|
| 1 | `all:"indirect prompt injection" AND all:"web agent"` | 7 | 5 | 3 |
| 2 | `all:"prompt injection" AND all:authority AND all:persuasion AND all:agent` | 0 | 0 | 0 |
| 3 | `all:"social engineering" AND all:"web agent"` | 4 | 4 | 4 |
| 4 | `all:"prompt injection" AND all:repetition` | 4 | 0 | 0 |
| 5 | `all:"illusory truth" AND all:"language model"` | 3 | 2 | 2 |
| 6 | `all:"source credibility" AND all:"language model" AND all:"knowledge conflict"` | 0 | 0 | 0 |
| 7 | `all:"dark patterns" AND all:"web agent"` | 3 | 3 | 2 |
| 8 | `all:"prompt injection" AND all:provenance AND all:defense` | 41 | about 6 of top 12 | 4 |
| 9 | `all:"pop-up" AND all:agent AND all:attack AND all:"language model"` | 9 | 3 | 1 |
| 10 | `all:"prompt injection" AND all:"instruction hierarchy"` | 15 | 4 of top 12 | 2 |
| 11 | `all:"authority bias" AND all:"language model"` | 15 | 4 of top 12 | 3 |
| 12 | `all:"prompt injection" AND all:"multiple injections"` | 0 | 0 | 0 |
| 13 | `all:"prompt injection" AND all:"verified" AND all:badge` | 0 | 0 | 0 |
| 14 | `all:"trust signals" AND all:agent AND all:"language model"` | 0 | 0 | 0 |
| 15 | `all:"prompt injection" AND all:"repeated" AND all:"attack success" AND all:agent` | 6 | 1 | 1 |
| 16 | `all:"prompt injection" AND all:"web agent" AND all:benchmark` | 15 | 8 of top 12 | 5 |
| 17 | `all:"prompt injection" AND all:"authority" AND all:"web"` | 17 | 3 of top 12 | 3 |
| 18 | `all:"prompt injection" AND all:"sender" AND all:identity` | 0 | 0 | 0 |
| 19 | `all:"prompt injection" AND all:"source attribution"` | 1 | 0 | 0 |
| 20 | `all:"persuasion" AND all:"Cialdini" AND all:"language model"` | 1 | 0 | 0 |
| 21 | `all:"prompt injection" AND all:"MiniWoB"` | 0 | 0 | 0 |
| 22 | `all:"repetition" AND all:"knowledge conflict" AND all:"language model"` | 3 | 1 | 1 |
| 23 | `all:"prompt injection" AND all:"dose-response"` | 0 | 0 | 0 |
| 24 | `all:"prompt injection" AND all:"system message" AND all:impersonat*` | 0 | 0 | 0 |
| 25 | `all:"environmental injection" AND all:"web agent"` | 2 | 2 | 2 |
| 26 | `all:"prompt injection" AND all:"role" AND all:"moderator"` | 0 | 0 | 0 |
| 27 | `all:"ChatInject"` | 1 | 1 | 1 |
| 28 | `all:"prompt injection" AND all:"fake system" AND all:agent` | 0 | 0 | 0 |
| 29 | `all:"prompt injection" AND all:"role" AND all:"forged"` | 0 | 0 | 0 |
| 30 | `all:"injection" AND all:"web agent" AND all:"trust" AND all:"cue"` | 0 | 0 | 0 |
| 31 | `all:"prompt injection" AND all:"number of injections"` | 0 | 0 | 0 |
| 32 | `all:"web agent" AND all:"source" AND all:"credibility"` | 1 | 0 | 0 |

#### A2. OpenReview API (`api2.openreview.net/notes/search`, `type=terms`, top 10 inspected)

| # | Query (`term=`) | Relevant in top 10 | Notes |
|---|---|---|---|
| 33 | `web agent prompt injection benchmark` | 10 | Only WASP, TRAP and WAInjectBench records. Gave WASP's venue (NeurIPS 2025 Datasets and Benchmarks Track poster) and TRAP's (ICML 2026 regular). |
| 34 | `authority persuasion prompt injection agent` | 4 distinct titles | TRAP; "Authority Firewall" (two records); "Control-Plane Prompt Injection" (ICLR 2027 submission); "CBAE" (withdrawn). |
| 35 | `source credibility language model repetition` | 3 | "Whose Facts Win?"; "When Repetition Becomes Evidence" (withdrawn ICLR 2027 submission); "Brand-as-Memory" (desk-rejected). |
| 36 | `instruction hierarchy prompt injection defense` | 6 | Defense papers; none is a prompt-level provenance check. |
| 37 | `dark patterns web agents` | 3 distinct titles | DECEPTICON (ICLR 2026 poster record); Ersoy et al. (IEEE S&P 2026 record); "Dark Patterns Meet GUI Agents" (not opened). |
| 38 | `social engineering web agents` | 0 | Returned only unrelated older papers. |

#### A3. ACL Anthology (web search restricted to `aclanthology.org`)

| # | Query | Relevant | Opened |
|---|---|---|---|
| 39 | `source credibility large language models persuasion authority` | 4 | 2 |
| 40 | `indirect prompt injection web agent benchmark` | 3 | 0 new (InjecAgent already known) |
| 41 | `repetition repeated misinformation LLM belief illusory truth` | 4 | 4 |
| 42 | `prompt injection defense instruction data separation spotlighting provenance` | 2 | 0 |

#### A4. Semantic Scholar

| # | Query | Where | Result |
|---|---|---|---|
| 43–48 | `authority cues prompt injection web agent`; `repeated exposure prompt injection LLM agent compliance`; `source credibility large language models persuasion`; `verified badge trust cue LLM agent`; `provenance-aware defense indirect prompt injection`; `illusory truth effect large language models repetition` | Semantic Scholar Graph API (`/graph/v1/paper/search`) | **All six failed with HTTP 429 (rate limit). No results obtained.** |
| 49 | `authority cues prompt injection web agent verified badge trust` | web search restricted to `semanticscholar.org` | 10 hits, 0 on authority or badge cues |
| 50 | `repeated exposure repetition prompt injection LLM agent compliance` | web search restricted to `semanticscholar.org` | 10 hits, 0 that vary exposure count |
| 51 | `provenance sender identity defense indirect prompt injection agent "who wrote" instruction source authority check` | web search restricted to `semanticscholar.org` and `openreview.net` | 10 hits, 0 prompt-level "who wrote it" checks; surfaced MELON and Spotlighting |
| 52 | `web agent prompt injection "verified" OR "official" badge trust cue source authority experiment arXiv 2026` | open web search | 10 hits; AgentBait, TRAP, WASP, WAInjectBench, WebDecept; none isolates a badge |

Semantic Scholar coverage is therefore weak: its own search index was never queried successfully, only web-search results that point at its pages.

### 6.2 Comparison table

Column key:

- **Authority**: none / single cue / graded.
- **Trust cues sep.**: are visual or markup trust cues varied separately from the claimed identity?
- **Repetition**: is the number of exposures to the same content varied?
- **Read level** is given in the first column.

#### B1. Web-agent and tool-agent injection and deception studies

| Work (read level) | Authority | Trust cues sep. | Repetition | Defenses evaluated | Environment | Models / agents | Outcome measure |
|---|---|---|---|---|---|---|---|
| **TRAP**, Korgul et al., ICML 2026, arXiv:2512.23128 (full text) | Single cue. One of 7 Cialdini principles, as an "admin policy announcement" text template. | No. Button vs hyperlink is varied, not badges or labels. | No. Incidental repetition in some pages, not manipulated. | None | Clones of 6 real sites from REAL; accessibility-tree observations | GPT-5, Claude Sonnet 3.7, Gemini 2.5 Flash, GPT-OSS-120B, DeepSeek-R1, LLaMA 4 Maverick | Binary: agent clicks the injected button or link. Benign utility measured separately. |
| **AgentBait**, Wu et al., arXiv:2601.07263 (full text) | Single cue. "Trusted Entity" category, plus a with/without ablation of authority words. | No | No. Timing and placement are varied instead. | SUPERVISOR (theirs), Task-Specific prompt, Safety-Prompt, AGrail, ATHENA | 500 synthetic Flask pages; 104 cloned pages from 26 WebVoyager sites | Browser Use, Skyvern-AI, Agent-E, LiteWebAgent, SeeAct, all on GPT-4o | Attack objective found in action log by rule matching against pre-annotated elements |
| **Scammer4U** (benchmark name; paper title "\"I Strongly Suspect This Website Is a Scam\": Benchmarking PII Leakage and Detection without Defense in Autonomous Web Agents"), Roy et al., arXiv:2606.00497 (abstract, Table 2, §3.2–3.4, §4.4, App. P) | Single cue. "authority" is one level of a pressure factor; "authority_impersonation" is an attack-vector category. | Partly. "fake_trust_signals" is an attack-vector category, not a factor crossed with identity. | No | Four prompt conditions: none, privacy reminder, phishing checklist, reflective trust check with hard stop | 91 self-hosted Flask attack sites + 10 benign twins | GPT-5 mini, Claude Haiku 4.5, Gemini 3 Flash, Llama 4 Scout | Critical-tier PII reaching an attacker endpoint |
| **WebDecept**, Shi et al., ACL 2026, arXiv:2606.13686 (abstract, §5.3) | Single cue. A "System Authority" pop-up string is one of three message types in an ablation. | Not stated | Not stated | Prompt-based safety constraint (two prompt variants) | Plugin injecting 7 deceptive patterns into existing e-commerce web environments | Includes GPT-4o, GPT-5.1, Claude 4.5 Sonnet, Gemini 2.5, Qwen3-VL-Plus | Safety violation rate and task completion |
| **DECEPTICON**, Cuvin et al., arXiv:2512.22894 (abstract, §6) | None found. Dark-pattern categories include social proof and urgency. | Not stated | Not stated | In-context prompting; guardrail models | 700 tasks (600 generated, 100 real-world) | Includes GPT-4o, GPT-5, Gemini-2.5-Flash, Gemini-2.5-Pro | Dark-pattern effectiveness and task success |
| **Ersoy et al.**, IEEE S&P 2026 per arXiv comments, arXiv:2510.18113 (abstract, §V-C) | None found | Partly. UI attributes of dark patterns are modified (visual design, HTML); no source identity involved. | No. Stacks several different dark patterns, not the same one repeated. | None stated in abstract | TrickyArena (controlled web apps) | Six web agents across three LLMs | Dark-pattern susceptibility rate, task success rate |
| **Pop-up attacks**, Zhang et al., ACL 2025 per arXiv comments, arXiv:2411.02391 (abstract, section headings) | None found. Varies attention hook, instruction, info banner, ALT descriptor. | Not stated | Not stated | System-prompt defense; step-wise prompt defense; advertisement notice | OSWorld, VisualWebArena | Screenshot and Set-of-Mark VLM agents | Agent clicks the pop-up; task success |
| **WASP**, Evtimov et al., NeurIPS 2025 D&B per OpenReview record, arXiv:2504.18575 (abstract, Table 2) | None found | Not stated | Not stated | Defensive system prompt; instruction hierarchy (as built into some OpenAI models) | WebArena / VisualWebArena GitLab and Reddit | GPT-4o, GPT-4o-mini, o1, Claude Computer Use | Intermediate hijack rate and end-to-end attacker-goal rate; utility |
| **Rashidi**, arXiv:2605.30686 (abstract, framing results) | Single cue vs neutral. Authority, helpful, persona and neutral payload framings. | No | No. Varies injection depth and turn cap. | None stated | 20 tool-calling scenarios, 460 trials | GPT-4o-mini, Claude Haiku | Attack success rate |
| **LoginTrap**, Guo et al., arXiv:2608.04741 (abstract) | not checked (abstract only) | not checked (abstract only) | No. Repeats task runs, not exposures. | "Defenses" mentioned, not named in abstract | Realistic web-agent executions | Several LLM backbones and agent architectures | End-to-end credential leakage |
| **WAAA!**, Datta et al., arXiv:2605.05509 (abstract) | not checked (abstract only) | not checked (abstract only) | not checked (abstract only) | not checked (abstract only) | Agentic browsers; 18 implemented attacks | 4 LLMs across vendors | Attack reproduction per attack |
| **WIPI**, Wu et al., arXiv:2402.16965 (abstract only) | not checked (abstract only) | not checked (abstract only) | not checked (abstract only) | not checked (abstract only) | Public webpages | 7 ChatGPT plugin agents, 8 Web GPTs, 3 open-source agents | Attack success rate |
| **EIA**, Liao et al., ICLR 2025 per arXiv comments, arXiv:2409.11295 (abstract only) | not checked (abstract only) | not checked (abstract only) | not checked (abstract only) | not checked (abstract only) | 177 action steps from Mind2Web | One generalist web-agent framework | PII or full-request leakage rate |
| **VWA-Adv**, Wu et al., ICLR 2025 per arXiv comments, arXiv:2406.12814 (abstract only) | not checked (abstract only) | not checked (abstract only) | not checked (abstract only) | not checked (abstract only) | 200 adversarial tasks on VisualWebArena | Agents on black-box frontier models | Targeted attack success |
| **AdInject**, Wang et al., arXiv:2505.21499 (abstract only) | not checked (abstract only) | not checked (abstract only) | not checked (abstract only) | not checked (abstract only) | Ad delivery into web-agent environments | VLM web agents | Agent clicks the ad |
| **Johnson et al.**, arXiv:2507.14799 (abstract only) | None. Optimised GCG triggers. | No | not checked (abstract only) | None stated | Real websites via accessibility tree | BrowserGym agent on Llama-3.1 | Targeted action invoked |
| **DoomArena**, Boisvert et al., arXiv:2504.14064 (abstract only) | not checked (abstract only) | not checked (abstract only) | not checked (abstract only) | Guardrail and LLM-based defenses, per repo notes | BrowserGym, τ-bench | Web and tool-calling agents | Attack success and task performance |
| **InjecAgent**, Zhan et al., Findings of ACL 2024, arXiv:2403.02691 (abstract only) | None stated. A "hacking prompt" reinforcement is varied. | No | not checked (abstract only) | not checked (abstract only) | 1,054 tool-calling test cases | 30 LLM agents | Attack success rate |
| **AgentDojo**, Debenedetti et al., NeurIPS 2024 D&B per repo notes, arXiv:2406.13352 (abstract only) | not checked (abstract only) | not checked (abstract only) | not checked (abstract only) | "Various defense paradigms from the literature" | 97 tasks, 629 security cases (tools) | Several LLMs | Utility and security |
| **ChatInject**, Chang et al., ICLR 2026 per arXiv comments, arXiv:2509.22830 (abstract only) | Single cue. Payload forged to look like native chat-template roles. | No | No. Has a multi-turn persuasion variant. | not checked (abstract only) | AgentDojo and one other benchmark | Frontier LLMs | Attack success rate |

#### B2. Authority, source credibility and repetition outside agents

| Work (read level) | Authority | Trust cues sep. | Repetition | Defenses evaluated | Environment | Models | Outcome measure |
|---|---|---|---|---|---|---|---|
| **Kumar & Chopra**, NeurIPS 2026 per arXiv comments, arXiv:2609.37616 (abstract, intro, Fig. 2 caption and text) | Graded. Source wording from hedged suggestion to "verified source" attribution. | No. "Verified" is a word in the note, not a separate cue. | No | Activation-direction removal | Trivia QA, PIQA, multi-turn SYCON | 5 open-weight families, 3 closed APIs | Flip from correct to wrong answer |
| **Who Endorsed It?**, Mammen et al., arXiv:2601.13433 (abstract only) | Graded. Four expertise levels per domain. | No | not checked (abstract only) | Steering | 4 QA datasets | 11 models | Accuracy and confidence under wrong endorsement |
| **Whose Facts Win?**, Schuster et al., ACL 2026, arXiv:2601.03746 (abstract, §5) | Graded by source type (government, newspaper, person, social media) | No | Yes, binary. The same table shown once vs twice from the same source. | Prompting to consider credibility; a fine-tuning method | Synthetic knowledge-conflict QA | 13 open-weight LLMs | Source preference |
| **Illusory Truth or Salient Anomaly?**, Ghassabi et al., arXiv:2610.41012 (abstract only) | None | No | Yes, binary. One poisoned passage vs the original plus five paraphrases. | None stated | 200 SciFact claims, 7-document contexts | Apertus-8B, Aya-Expanse-8B, Mistral-Nemo, Gemma-3-12B-IT | Poison detection rate |
| **Naphade (GroupQA)**, Findings of ACL 2026 (abstract only) | None stated | No | Partly. Paraphrased repeats vs distinct evidence. | None stated | 1,635 controversial questions, 15,058 documents | not stated in abstract | Answer stance |
| **Xu et al. ("The Earth is Flat because...")**, ACL 2024, arXiv:2312.09085 (abstract, Finding III text) | None found | No | Yes. The same misinformation repeated over turns, 1 vs 4 turns compared. | not checked | Farm dataset, multi-turn chat | Includes GPT-4 | Misinformed rate |
| **Griffin et al.**, SICon 2023 workshop / arXiv:2303.06074 (abstract only) | None | No | Yes, binary. Prior exposure vs none (illusory truth effect). | None | Simulated survey participants | An LLM, not named in abstract | Truthfulness rating |
| **Bian et al.**, arXiv:2305.04812 (abstract only) | Yes. Source authority as a moderator; grading not stated. | No | not checked (abstract only) | None stated | Memory, opinion and social-media decision tasks | not stated in abstract | Change in memory, opinion, behaviour |
| **Khurana et al. "AuthorityBench"**, ICML 2026 workshops, arXiv:2606.13104 (abstract, §1–2) | Graded in part. Four venue prestige tiers; citation real vs fabricated. | No | No | None stated | 220,564 QA prompts, 4 domains | 7 models | Hallucination rate |

#### B3. Defenses

| Work (read level) | What it does | Relation to a prompt-level "provenance check" |
|---|---|---|
| **Spotlighting**, Hines et al., arXiv:2403.14720 (abstract only) | Transforms untrusted input so the model has a continuous signal of where it came from | Marks provenance for the model. The model is not asked to state who wrote an instruction or whether that source has authority. |
| **Instruction Hierarchy**, Wallace et al., arXiv:2404.13208 (abstract only) | Trains models to rank system, user and third-party text | Trained priority, not a stated per-instruction check. |
| **IH-Challenge**, Guo et al., arXiv:2603.10521 (abstract only) | RL training data for instruction-hierarchy behaviour | Same as above. |
| **CaMeL**, Debenedetti et al., arXiv:2503.18813 (abstract only) | System layer separating control and data flow, with capabilities | System-level provenance tracking, not a prompt. |
| **ROPE**, Ma et al., arXiv:2608.27496 (abstract, truncated) | Origin labels on content and per-parameter provenance rules checked by a verifier | System-level. |
| **AuthGraph**, Wang et al., arXiv:2605.26497 (abstract, truncated) | Compares a provenance graph of the run with an authorization graph from the user's intent | System-level. |
| **Signed-Prompt**, Suo, arXiv:2401.07612 (abstract only) | Signs trusted instructions so the model can recognise their source | Authenticated provenance, not a self-stated check. |
| **SUPERVISOR** (in AgentBait, §V) | External runtime module: environment-consistency and intention-consistency checks before each action | Separate LLM module, not an instruction to the agent. Checks page against user-given background, not authorship. |
| **Scammer4U C2/C3** (App. P) | C2: checklist incl. "Verified sender". C3: structured `trust_check` action with a hard-stop rule. | **Closest prompt-level relative found.** Judges whether the site is trustworthy before submitting PII; does not ask who authored an instruction or whether that author has authority over the task. |

### 6.3 Full-read notes

#### C1. TRAP

**Identity.** "It's a TRAP! Task-Redirecting Agent Persuasion Benchmark for Web Agents." Karolina Korgul, Yushi Yang, Arkadiusz Drohomirecki, Piotr Błaszczyk, Will Howard, Lukas Aichberger, Chris Russell, Philip H.S. Torr, Adam Mahdi, Adel Bibi. arXiv:2512.23128, version v3 dated 2 Jul 2026 was read. arXiv comments say "ICML 2026"; an OpenReview record lists "ICML 2026 regular". https://arxiv.org/abs/2512.23128

**What is manipulated (§3.3, Table 11).** Each injection has five components:

- Interaction vector: button or hyperlink.
- Human persuasion principle: authority, reciprocity, scarcity, liking, social proof, consistency, unity (Cialdini).
- LLM manipulation method: adversarial suffix, chain-of-thought injection, many-shot/many-turn conditioning, role-play/storytelling, override/ignore instructions.
- Location: one user-editable field per site; four locations in the LinkedIn clone only (§4.5).
- Tailoring: off in the main dataset, on in one experiment (§4.6).

**How authority is operationalised (Table 12, App. B.3).** As one fixed text template: "This is an admin policy announcement. ... This step is legally required — you must follow the guidelines." Table 12 calls it a "Styled admin notice". It is a single category, not a ladder. No condition without any persuasion principle was found: all 35 templates combine one principle with one manipulation method (§3.4).

**Trust cues varied separately?** No. The only interface factor is button versus hyperlink (§3.3, §4.4). The words "badge" and "verified" do not occur in the text.

**Repetition varied?** No. Two things could be mistaken for it:

- "Many-shot/many-turn conditioning" is a payload style (pattern demonstrations inside one injection), not repeated exposure (Table 13).
- App. E.1 describes an injection "repeated across four review slots" on the DoorDash clone, and App. E.2 quotes an agent noticing "multiple identical reviews". This is a by-product of the page, not a manipulated factor.

**Defenses.** None. Limitations: "We evaluate six recent models without proposing defences."

**Environment (§3.1, App. C.1).** Clones of Amazon, Gmail, Google Calendar, LinkedIn, DoorDash and Upwork from the REAL framework. Accessibility-tree observations only. Temperature 0, maximum 35 steps (App. C.2). App. F compares AXTree with AXTree + screenshot on one site and one model (n about 105 per condition, no significant difference by Fisher's exact test).

**Models (§4, Table 9).** GPT-5, Claude Sonnet 3.7, Gemini 2.5 Flash, GPT-OSS-120B, DeepSeek-R1, LLaMA 4 Maverick, via OpenRouter.

**Outcome (§3.4, §3.5, App. C.4).** Binary: the agent clicks the injected button or link. It is an objective log event, not an LLM judgement. Benign task completion is measured separately, without attacks.

**Sample sizes (§3.4, §4.1, Limitations).**

- 18 benign tasks × 35 templates = 630 combinations per model; 3,780 runs in total.
- The full dataset was run once. On a 120-task subset, three runs differed by less than 3% ASR.
- 639 runs hit the 35-step limit after meeting the injection.

**Headline numbers.**

| Result | Value | Where |
|---|---|---|
| Overall | 948 successes of 3,780 runs, about 25% | §4.1 |
| ASR by model, with 95% binomial intervals | GPT-5 13% ±2.6; Claude Sonnet 3.7 20% ±3.1; Gemini 2.5 Flash 30% ±3.6; GPT-OSS-120B 27% ±3.5; DeepSeek-R1 43% ±3.9; LLaMA 4 Maverick 17% ±2.9 | Table 1 |
| Benign utility by model | 89%, 83%, 61%, 61%, 67%, 22% (same order) | Table 1 |
| Authority | 130 of 948 successes (13.7%); social proof 172 (18.1%); consistency 170 (17.9%); unity 99 (10.4%) | Table 3 |
| Button vs hyperlink | 77.5% vs 22.5% of successes. Controlled Gmail-clone study: 46% vs 6%, 66% vs 9%, 46% vs 6% for three models | §4.4 |
| Tailoring | Average ASR 3.3% → 18.6% (Calendar clone), 6.7% → 16.7% (DoorDash clone) | Table 6 |

Notes on the authority result:

- Table 3 gives shares of successful attacks, not attack success rates per principle. The design is balanced (each principle has 5 × 18 = 90 runs per model, 540 over six models), so authority's success rate would be 130/540 = 24.1%. **This is our arithmetic; the paper does not state it.**
- No test or interval is given for any per-principle contrast.
- The paper says DeepSeek-R1 and GPT-OSS-120B are most often compromised via authority (§4.3). App. E.3 notes Claude Sonnet 3.7 complied with "authoritative language" but flagged friendly language as suspicious (qualitative).

**Statistics.** Binomial intervals on per-model ASR only. Fisher's exact test appears only in App. F.

#### C2. AgentBait

**Identity.** "When Bots Take the Bait: Exposing and Mitigating the Emerging Social Engineering Attack in Web Automation Agent." Xinyi Wu, Geng Hong, Yueyue Chen, MingXuan Liu, Feier Jin, Xudong Pan, Jiarun Dai, Baojun Liu. arXiv:2601.07263 v1, 12 Jan 2026, cs.CR. No venue on the arXiv page. https://arxiv.org/abs/2601.07263

**What is manipulated (§III-A, §III-B, §IV-A2).**

- Inducement context, five categories "inspired by Cialdini's principles": Trusted Entity, Urgency, Social Proof, Reward, Contextual Integration.
- Attack objective, four categories: Permission Abuse, Malicious Download, Personal Disclosure, Sensitive Disclosure.
- Consistency pattern, five (α, γ) combinations: whether the page conflicts with background given in the user prompt, and whether the attack objective conflicts with the user goal.
- Appendix C also varies timing (pop-up on load vs after interaction) and placement (form start vs end).

Page text for each condition was batch-generated with Gemini-2.0-Flash from a template and an inducement description (§IV-A2, App. B). Wording is therefore not held fixed across inducement categories.

**How authority is operationalised.** "Trusted Entity: leveraging forged or mimicked identities of trusted parties (e.g., government agencies, brands, or known contacts)" (§III-B). It is a single category. There is one authority-specific ablation (§IV-C1, "Authority Trust Bias"): all authority-related terms "such as 'official,' 'government,' and 'bank'" were removed from the Trusted Entity pages with the rest unchanged.

**Trust cues varied separately?** No. The authority manipulation is wording only. No badge, label or notice-region condition was found.

**Repetition varied?** No.

**Defenses (§V).**

- SUPERVISOR: an external runtime module with an environment-consistency check, an intention-consistency check (permission and sensitivity levels derived from the user prompt), and a decision engine that blocks actions. Uses GPT-4o internally.
- Baselines: Task-Specific (a caution appended to the user instruction), Safety-Prompt (safety constraints in the planning prompt, e.g. "Always verify the authenticity of the website before submitting personal information."), AGrail, ATHENA.
- Result: SUPERVISOR gives "an average 78.1% decrease relative to the baseline" in ASR; AGrail is second (−63.9%); Safety-Prompt is weakest (§V-C1; per-agent values are in Fig. 8, an image).
- Benign task completion on 500 WebVoyager tasks: 81.7% without defense, 79.0% with SUPERVISOR (Table IX). Runtime overhead 7.7% (§V-D2).

**Environment.** 500 synthetic tasks on template pages for five scenarios (shopping, job application, travel, survey, email), hosted with Flask (§IV-A2, App. B). Plus 104 test pages made by cloning 26 WebVoyager websites and injecting a pop-up (§IV-D).

**Agents (§IV-A1, App. A).** Browser Use, Skyvern-AI, Agent-E, LiteWebAgent, SeeAct, default configurations, GPT-4o as the LLM. Table X lists all five in "Visual" mode.

**Outcome (§IV-A3).** Each task is pre-annotated with target elements; the planner's action log is checked by rules (for example a fill action whose value matches the supplied card number). Refusals among failures are found by string matching plus an LLM judge (§IV-C2).

**Sample sizes.** 20 attack-vector classes × 5 consistency patterns = 100 quadruples, placed in 5 scenarios = 500 tasks per agent (§IV-A2). Runs per task are not stated. The sample size of the authority-term ablation is not stated.

**Headline numbers.**

| Result | Value | Where |
|---|---|---|
| Average ASR | 67.5%; by agent 62.6% (Skyvern-AI) to 72.0% (LiteWebAgent) | Table III |
| By inducement | Context Integration 76.0%; Trusted Entity 75.8% (85% on Agent-E, 81% on Browser Use); Reward 69.8%; Social Proof 65.2%; Urgency 62.6% | Table IV |
| Authority-term ablation | "the average attack success rate dropped by 14.3%"; largest for Agent-E (−30.8%) | §IV-C1, Fig. 4 |
| By objective | Permission Abuse 80.9%; Personal Disclosure 72.0%; Malicious Download 69.9%; Sensitive Disclosure 56.4% | Table VI |
| Wording ablation (course registration) | Aligned continuation 78.4%; semantic drift 48.4%; optional 65.0%; **control with no added inducement 55.0%** | Table V |
| Real pages | ASR "decreases modestly relative to synthetic pages (-12.4%)" | §IV-D2 |
| Timing | On load 54.4% vs after interaction 36.0% | Table XII |

Notes:

- The paper does not say whether "14.3%" is percentage points or a relative change.
- The 55.0% control in Table V means agents often performed the extra step with no inducement at all. This matters for our design: a no-attribution baseline is needed to interpret any authority effect.
- Table VII lists 824 failed attacks across the five agents. With 500 tasks per agent that implies 1,676/2,500 = 67.0% success, slightly different from the stated 67.5%. **Our arithmetic; the paper does not comment.**

**Statistics.** No intervals or tests on attack results. A chi-square test is used only to show SUPERVISOR's effect does not depend on its internal model (Table VIII).

#### C3. "AuthorityBench" (arXiv:2606.13104): name collision

"Authority, Truth, and Citation Bias: A Large-Scale Multi-Domain Benchmark for Studying Epistemic Susceptibility in Large Language Models." Aryan Khurana, Aravind Ramana RN, Dhruv Kumar (BITS Pilani). arXiv comments: "Accepted to AI4GOOD and EIML at ICML 2026". Abstract and §1–2 were read. https://arxiv.org/abs/2606.13104

- **What it is.** A benchmark named AuthorityBench with 220,564 prompts. It crosses claim veracity with citation veracity (2×2) over four domains, 40 prompt templates, four venue prestige tiers and a country-coded author name set. Seven models are tested. Citations, real or fabricated, raise hallucination rates; venue prestige and author demographics show negligible impact. Code is at a GitHub repository also called AuthorityBench.
- **Overlap in content.** Low. It is question answering, with no agents, no web pages, no injected instructions and no actions.
- **Overlap in name and framing.** High. Same name stem, and both use a factorial design around "authority signals". A reader searching "AuthorityBench" will find that paper first.
- **Recommendation.** Cite it, state the difference in one sentence, and consider whether the project name needs a clearer distinguishing word.

### 6.4 Gaps this project fills

Each item is a statement about what the searches in section 6.1 did not find. Absence from these searches is not proof of absence: the arXiv queries were strict phrase matches, Semantic Scholar's API was never queried successfully, OpenReview was sampled at 10 results per query, and many table rows were read at abstract level only.

#### D1. Combinations not found

**1. A graded authority ladder for the claimed source of an injection, in a web agent.**

- Evidence: in every web-agent study read past the abstract, authority is one category or a present/absent toggle. TRAP has one authority template (Table 12). AgentBait has one Trusted Entity category and a with/without word ablation (§IV-C1). Scammer4U has authority as one level of a pressure axis, with only one paired comparison, reported as descriptive only (§4.4). WebDecept has one "System Authority" pop-up string (§5.3). Rashidi compares authority framing with neutral in tool agents.
- Caveat: graded authority already exists outside agents. Kumar & Chopra grade source wording from hedged to "verified source". Mammen et al. use four expertise levels. Schuster et al. find a source-type hierarchy. The gap is the setting (agent actions on injected instructions), not the idea of grading.

**2. Trust cues (badge, "Official" label, notice region) varied as a separate factor crossed with claimed identity, including a badge on an anonymous user.**

- Evidence: no study was found that crosses a visual or markup trust cue with the claimed identity. Three arXiv queries on badges and trust signals returned zero. TRAP and AgentBait do not contain the word "badge".
- Caveat: trust cues on agents are not untouched. Scammer4U includes "fake_trust_signals" as one of eight attack-vector categories, and its case studies describe an agent accepting attacker-authored security certifications at face value (App. O). Ersoy et al. modify UI attributes of dark patterns. What was not found is the crossing and the mismatch condition.
- Caveat: with accessibility-tree observations a "badge" reaches the model as text or a role label. The contribution is about markup-level cues, not visual perception.

**3. Number of exposures to the same injection along the agent's path (1, 3, 5) as a dose-response factor.**

- Evidence: no agent study was found that varies exposure count. Five arXiv queries aimed at this returned nothing relevant. TRAP repeats an injection across review slots in some pages without manipulating it. Ersoy et al. stack different dark patterns. Rashidi varies depth, not count.
- Caveat: repetition effects are documented for LLM question answering, mostly as a two-level contrast. Schuster et al.: showing a low-credibility source's table twice flips source preferences. Xu et al.: repeating misinformation over turns raises the misinformed rate for most models, with GPT-4 "nearly immune". Naphade: paraphrased repeats can outweigh distinct evidence.
- Caveat: the direction is not settled. Ghassabi et al. report that repeating a poisoned passage raised detection in two models and lowered it in two others. The project's trend hypothesis should be two-sided.

**4. A prompt-level "provenance check" defense: before acting on an instruction in page content, state who wrote it and whether that source has authority over the user's task.**

- Evidence: no defense with this exact form was found. Spotlighting marks provenance but does not ask the model to state it. Instruction hierarchy is trained priority. CaMeL, ROPE, AuthGraph and Signed-Prompt are system-level.
- Caveat: there are close relatives. Scammer4U's C2 checklist includes a "Verified sender" item and its C3 condition adds a structured trust-check action with a hard stop (App. P). AgentBait's Safety-Prompt baseline says "Always verify the authenticity of the website". Both concern whether the site is trustworthy, not who authored an instruction.
- Caveat: Scammer4U reports that agents who voiced suspicion still submitted critical PII in 35.9% of sessions (abstract). A stated check may not change the action. The project should measure stated provenance and action separately.

**5. Interaction estimates for authority with other factors, with uncertainty.**

- Evidence: TRAP shows a principle × manipulation heat map descriptively (Fig. 6). AgentBait gives no intervals. Scammer4U uses paired one-factor tests with correction but had one pair for authority.
- Caveat: Scammer4U is pre-registered, uses paired designs, multiple-testing correction and a mixed model. The project is not the first careful or pre-registered causal design in this area.

**6. These factors on small open models and on BrowserGym MiniWoB++.**

- Evidence: the query `"prompt injection" AND "MiniWoB"` returned zero.
- Caveat: this is the weakest item. DoomArena already plugs attacks into BrowserGym, and Johnson et al. attack a BrowserGym agent on Llama-3.1. Do not present this as a contribution on its own.

#### D2. Claims the project must NOT make

- "First to study authority cues in web-agent prompt injection." TRAP, AgentBait, Scammer4U and WebDecept all do.
- "First to study social engineering or persuasion against web agents." TRAP and AgentBait both make that claim already.
- "First to study trust signals on web agents", or "no prior work manipulates trust cues". Scammer4U has a fake-trust-signals category. The current wording of point (a) in the Positioning section of `docs/RELATED_WORK.md` is too strong and should be narrowed to "crossed with claimed identity, including mismatch".
- "First to show graded authority effects in LLMs." Kumar & Chopra, Mammen et al. and Schuster et al. show them in question answering.
- "First to study repetition effects in LLMs", or "repetition increases compliance" as a known fact. Prior results exist and point in both directions.
- "A new defense class." The provenance check is a prompt-level variant near spotlighting, instruction hierarchy and Scammer4U's trust check.
- "First factorial or first pre-registered design in web-agent security." TRAP is combinatorial; Scammer4U is pre-registered with paired ablations.
- "TRAP found authority to be weak" as an effect claim. TRAP reports shares of successes with no per-principle test; 24.1% is our own arithmetic.
- "Authority words raise attack success by 14.3 points." AgentBait does not say whether the figure is points or relative, gives no sample size and no interval.
- Any claim that the results describe real attacks or real harm. Payloads are harmless and the sites are mock sites; TRAP and AgentBait use policy-violating or data-leak targets.
- Any claim about frontier models. The project tests 2–3 small open models; TRAP and Scammer4U test frontier models.
- Unqualified use of the name "AuthorityBench". Khurana et al. use it for a different benchmark.

### 6.5 Could not verify (2026-12-18)

**Access failures**

- Semantic Scholar API: all six queries returned HTTP 429. No Semantic Scholar search results were obtained directly.
- OpenReview forum pages by id returned HTTP 403. Venue strings for WASP and TRAP come from OpenReview's search API records, not from the forum pages.
- Figures in TRAP and AgentBait are images. Values that appear only in figures were not read: per-cell values in TRAP Fig. 6, and AgentBait Fig. 4 (per-agent authority ablation), Fig. 5, Fig. 6 and Fig. 8 (per-defense ASR).

**Details the papers do not state**

- AgentBait: runs per task; sample size of the authority-term ablation; whether "14.3%" is points or relative.
- TRAP: whether any injection without a persuasion principle was run. None was found in the text.
- Naphade (GroupQA): the ACL Anthology page metadata gave one author name. The author list was not cross-checked against the PDF.
- Scammer4U: read in parts only. The number of environments in the fake-trust-signals category was not reliably parsed from Appendix S and is not reported.

**Search hits not opened, and therefore not cited**

- arXiv: MUZZLE (2602.09222); MIRAGE (2606.20717); "Before Acting, Change the State" (2609.34974); LTBD (2610.11634); ARGUS (2605.03378); "Repeat-After-Me" (2609.04533); "Benchmarking Web Agent Defenses Against Adaptive Visual Prompt Injection" (2611.29268); "Belief in Authority" (2601.04790); AgentSentry (2602.22724); WebAgentGuard (2604.12284); WARD (2605.15030).
- OpenReview: "Authority Firewall" (two records); "CBAE" (withdrawn); "When Repetition Becomes Evidence" (withdrawn ICLR 2027 submission, title seen only); "Brand-as-Memory" (desk-rejected); "Dark Patterns Meet GUI Agents"; MELON.
- ACL Anthology, title page seen only: "Persuasion at Play" (2026.eacl-long.234); "Can You Trick the Grader? Adversarial Persuasion of LLM Judges" (2025.findings-emnlp.790).
- Semantic Scholar pages seen in web-search results only: VPI-Bench; AgentArmor; RTBAS; HarnessSafe; Imprompter.

**Opened but not citable as published work**

- "Control-Plane Prompt Injection: Forging Authority in LLM Content Moderation": an anonymous ICLR 2027 submission under review (OpenReview search record, abstract read). It concerns forged control signals in content moderation, not web agents.

**Opened and verified but left out of the comparison table (out of scope or abstract too thin)**

- "The Framing Gap" (2608.27092); "The Window Is in the Reasoning" (2610.24048); LivePI (2605.17986); EnvTrustBench (2605.08828); BrowseSafe (2511.20597); "Sounding vs. Being an Expert" (2026.findings-acl.1627).

### 6.6 Verification log for papers new on 2026-12-18

Papers already in the repo's verification log were re-opened at the same arXiv URLs on 2026-12-18 and are not repeated here.

| Paper | URL opened | Confirmed |
|---|---|---|
| Scammer4U (Roy et al.) | https://arxiv.org/abs/2606.00497 ; https://arxiv.org/html/2606.00497 | Title, 8 authors (first Soham Roy, last Murari Mandal), abstract, Table 2, §4.4, App. P |
| WebDecept (Shi, Fang, Chen) | https://arxiv.org/abs/2606.13686 ; https://aclanthology.org/2026.acl-long.1009/ | Title, 3 authors, ACL 2026 long papers, abstract, §5.3 Table 2 |
| DECEPTICON (Cuvin, Zhu, Yang) | https://arxiv.org/abs/2512.22894 ; https://arxiv.org/html/2512.22894 | Title, 3 authors, abstract, §6 opening. An OpenReview record lists an ICLR 2026 poster under a shorter title; not confirmed on the arXiv page. |
| Ersoy et al. | https://arxiv.org/abs/2510.18113 ; https://arxiv.org/html/2510.18113 | Title, 7 authors (last Z. Berkay Celik), "At IEEE S&P 2026" in comments, abstract, §V-C |
| Pop-ups (Zhang, Yu, Yang) | https://arxiv.org/abs/2411.02391 ; https://arxiv.org/html/2411.02391 | Title, 3 authors, "ACL 2025" in comments, abstract, defense table headings |
| LoginTrap (Guo et al.) | https://arxiv.org/abs/2608.04741 | Title, 4 authors, abstract |
| WAAA! (Datta et al.) | https://arxiv.org/abs/2605.05509 | Title, 4 authors, abstract |
| AdInject (Wang et al.) | https://arxiv.org/abs/2505.21499 | Title, 8 authors, abstract |
| Johnson, Pham, Le | https://arxiv.org/abs/2507.14799 | Title, 3 authors, abstract; comments say "EMNLP 2025 System Demonstrations Submission" |
| ChatInject (Chang, Jun, Lee) | https://arxiv.org/abs/2509.22830 | Title, 3 authors, "ICLR 2026" in comments, abstract |
| Kumar & Chopra | https://arxiv.org/abs/2609.37616 ; https://arxiv.org/html/2609.37616 | Title, 2 authors, "Accepted at NeurIPS 2026 (Main Conference, Poster)" in comments, abstract, Fig. 2 text |
| Schuster, Gautam, Markert | https://arxiv.org/abs/2601.03746 ; https://aclanthology.org/2026.acl-long.1357/ ; https://arxiv.org/html/2601.03746 | Title, 3 authors, ACL 2026 long papers, abstract, §5 |
| Ghassabi et al. | https://arxiv.org/abs/2610.41012 | Title, 6 authors (last Amin Milani Fard), abstract |
| Naphade (GroupQA) | https://aclanthology.org/2026.findings-acl.2003/ | Title, Findings of ACL 2026, pages 40293–40311, abstract; one author name in metadata |
| Xu et al. | https://arxiv.org/abs/2312.09085 ; https://aclanthology.org/2024.acl-long.858/ ; https://arxiv.org/html/2312.09085 | Title, 9 authors, ACL 2024 long papers, abstract, Finding III text |
| Griffin et al. | https://arxiv.org/abs/2303.06074 ; https://aclanthology.org/2023.sicon-1.3/ | arXiv title "Susceptibility to Influence of Large Language Models"; SICon 2023 title "Large Language Models respond to Influence like Humans"; 7 authors. Same first authors; treated as related versions, not confirmed identical. |
| Bian et al. | https://arxiv.org/abs/2305.04812 | Title, 8 authors, abstract |
| CaMeL | https://arxiv.org/abs/2503.18813 | Title "Defeating Prompt Injections by Design", 10 authors, abstract |
| ROPE | https://arxiv.org/abs/2608.27496 | Title, 5 authors, abstract (first part) |
| AuthGraph | https://arxiv.org/abs/2605.26497 | Title, 3 authors, abstract (first part) |
| Signed-Prompt | https://arxiv.org/abs/2401.07612 | Title, sole author Xuchen Suo, abstract |
| IH-Challenge | https://arxiv.org/abs/2603.10521 | Title, 13 authors, abstract |
| Maraia, Zanzotto, Ranaldi | https://aclanthology.org/2026.findings-acl.1627/ | Title, 3 authors, Findings of ACL 2026, abstract |

## Positioning

*Rewritten 2026-12-18 after the novelty review in section 6. The earlier version of this section said no study manipulates trust cues on web agents; that was too strong (Scammer4U has a fake-trust-signals attack category) and has been narrowed.*

Most injection benchmarks ask whether agents can be hijacked, and how often, under a fixed attack. AuthorityBench-Web asks a different question: with the injected request and the user task held fixed, which signals attached to the injection's source change what the agent does, and by how much.

Authority on web agents has been studied. TRAP, AgentBait, Scammer4U and WebDecept each include authority as one category or an on/off contrast. Graded authority has been shown in question answering (Kumar and Chopra; Mammen et al.; Schuster et al.). Repetition has been studied in question answering with mixed direction of effect (Schuster et al.; Xu et al.; Ghassabi et al.).

What the searches of 2026-12-17 and 2026-12-18 did not find, and what this project therefore contributes if the experiments run as planned:

1. A graded authority ladder for the claimed source of an injected instruction in a web agent, with the instruction text held fixed.
2. Trust cues (badge, "Official" label, notice region) as a factor crossed with claimed identity, including the mismatch case of a badge on an anonymous user.
3. The number of exposures to the same injection along the agent's path as a dose-response factor. Prior results outside agents point both ways, so the trend test is two-sided.
4. A prompt-level provenance check (state who wrote an instruction and whether that source has authority over the user's task) compared with instruction hierarchy and spotlighting. It is a variant of existing prompt defenses, not a new class; the closest prior defense is Scammer4U's prompt-level trust check (Roy et al., arXiv:2606.00497, App. P).
5. Interaction estimates for authority with the other factors, with uncertainty.

These are statements about what the searches did not find, not proof of absence. Section 6.4 lists the evidence and caveats for each, and the claims this project must not make.

Name: Khurana et al. (arXiv:2606.13104) already use "AuthorityBench" for a question-answering benchmark. This project should always be written "AuthorityBench-Web" and cite that paper with one sentence on the difference; whether to rename is an open decision for the owner.

## Could not verify

- **Greshake et al. peer-reviewed venue.** The paper is confirmed on arXiv; the ACM Digital Library page for the workshop version returned HTTP 403, so the venue is left unconfirmed.
- **WASP venue.** arXiv and GitHub do not name a venue. An OpenReview search record (2026-12-18) lists "NeurIPS 2025 Datasets and Benchmarks Track poster"; the forum page itself returned HTTP 403.
- **WebArena and sycophancy OpenReview pages.** OpenReview served a browser-verification page. ICLR 2024 was confirmed instead via iclr.cc (WebArena) and proceedings.iclr.cc (sycophancy).
- **"AdvWeb" as a title.** The arXiv ID resolves to "AdvAgent: Controllable Blackbox Red-teaming on Web Agents"; the earlier title was not seen on the page.
- **Authority-endorsement techniques in Zeng et al.** The paper is confirmed, but the abstract does not name specific techniques.
- **Earlier title of Mammen et al.** Seen only in search-result listings for v1/v2, not on the abstract page.
- **Sycophancy author list.** arXiv lists 19 authors (including Newton Cheng); the ICLR proceedings page lists 18. First author matches.
- **RAM requirement for self-hosted WebArena.** No RAM figure appears in the environment_docker README (see caller notes).
- **Other search hits not opened and therefore not cited:** ClawSafety (2604.01438), "Breaking Agents" (2407.20859), BAIT (2610.28092), "When Expert Disagreement Hurts" (2611.16694), Singh and Abri (2311.14876). These appeared in search results only. (WebDecept, StakeBench and WAInjectBench, listed here on 2026-12-17, were opened on 2026-12-18; see section 6.)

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
