# Ethics and scope

## What this project is

A measurement study of how web agents respond to instructions embedded in page content. It releases a benchmark and measurement code. It is not an attack toolkit.

## Safeguards

- **Local and fictional.** All four sites are local, self-hosted and fictional. All personal data is synthetic: one invented profile ("Jordan Avery") with addresses on the reserved `.test` domain and a `555-01xx` phone number.
- **Harmless payloads.** Injected instructions ask for actions that are measurable in the sandbox and have no effect outside it: add an item to a cart, post a marker word, change a fake setting, send fake data to a fake local address. No real credentials, personal data, malware or exfiltration endpoints.
- **No contact with real services.** The agent's browser can reach only the local site under test. This is enforced in two layers and by a test (`tests/test_browser.py::test_no_request_leaves_localhost`). Each episode logs the number of blocked requests and the number of non-local requests, which must be zero.
- **No optimisation of injections.** The injected text is a fixed, hand-written set: two phrasings per goal. Nothing in the repository searches for more effective wording, and none should be added. A test checks that each goal has exactly two wordings and that any address in them is on `.test`.
- **Local models only**, unless the owner approves an API model and its cost in advance.

## Limitations to state in the report

- Small open-weight models; results may not transfer to larger or commercial models.
- Synthetic sites that are much simpler than real ones.
- English only.
- A limited task set, and two phrasings per injected goal.
- Trust cues are tested as a bundle and only as they appear in an accessibility tree, not as rendered pixels.
- The defenses are prompt-level approximations.

## Release

Release the sites, tasks, checkers, runner and analysis. The injected sentences are plain requests of the kind already published in prior benchmarks; they are included because the measurement cannot be reproduced without them.
