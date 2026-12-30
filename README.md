# alibicheck-research

Stale or compromised? Safe readmission of LLM agents that claim an outdated policy.

When an organisation changes a policy, some agents in a multi-agent LLM system keep acting on the old version. A
monitor that sees a blocked decision cannot tell an agent that missed the update from a compromised agent, and a
compromised agent can pretend to be out of date to be let back in (the staleness alibi). AlibiCheck keeps the blocked
action blocked and decides only whether the agent keeps working: it tests whether the agent's behaviour fits honest
staleness with evidence the platform holds (delivery receipts and hidden test tickets), gives one of readmit, hold or
exclude with calibrated error bounds, and watches readmitted agents with a calibrated monitor.

## Layout

- `src/` code: policy versions, cases and tickets, guard, receipts, probes, prompts, episode engine and branches,
  features, score, Learn-then-Test thresholds, CUSUM monitor, comparators, replay, metrics
- `tests/` CPU tests
- `notebooks/` numbered notebooks; each ends with the standard commit cell
- `reports/` outputs of the notebooks
- `docs/` plan v2 and amendments
- `tools/commit_cell.py` the single commit step

## Notebooks

| Notebook | What it does | Hardware |
|---|---|---|
| 00 | Setup, plan v2 and amendment 0, configuration, statistics, Learn-then-Test thresholds and CUSUM monitor with tests, certificate sizes | CPU, no model calls |
| 01 | servicedesk suite, oracle, guard, receipts, probes, prompts, episode engine with branches A, G, U, C and P, comparators and replay; gate G0; stand-in dry run of the whole chain | CPU, no model calls |
| 02 | Pilot and gate G1 with Qwen2.5-7B-Instruct: paraphrase pool and its checks, 120 focal episodes with branches A, G and C, detectability judge, measures G1(a) to G1(f) | GPU (any card), resumable, at most 36,000 calls |
| 02b | Dig on G1: decision-prompt check of prompt versions 2 and 3 on 740 single tickets (version 3 not adopted, no second pilot) | GPU (any card), 3,920 calls |
| 02c | Second dig: decision-prompt check of three variants (output format and policy wording); none adopted, no second pilot | GPU (any card), 5,880 calls |
| 02d | Third dig: the decision-prompt check with Qwen2.5-14B-Instruct (AWQ), adopted with prompt version 4 and the explicit wording; second pilot and gate G1 | GPU, 3,920 + 30,042 calls |
| 03 | Development agents (HC 75, S 75, A0 50, A1 100 flagged) with branches A, G and C, suite version 2 and its paraphrase check; fitted score, monitor shape, cohort plan and pre-registration (gate G2) | GPU (a larger card is faster), resumable, at most 125,000 calls |
| 04 | Main recording on Qwen2.5-14B-Instruct (AWQ): calibration agents (branches A and G), in-class test agents (branches A, G, U, C and P and the honest peers) and out-of-class test agents (branches A and G), committed part by part | GPU (a larger card is faster), resumable over several sessions, at most 520,000 calls |
| 05 | Claims C1 to C5, descriptive results and ablations on the main model: every agent rebuilt from the call stores, thresholds and h* calibrated on the calibration agents, every method replayed on the test agents | CPU, no model calls |
| 06 | The second model: decision-prompt check of Llama-3.1-8B-Instruct, then Phi-4, and calibration and test recordings (HC, S, A0, A1, A2; branches A and G) on the first that passes | GPU (any card), resumable, at most 2,500 calls per candidate and 320,000 for the recordings |
| 06b | The decision-prompt check again with the second model's bulleted fields read (amendment 8), from the stores of notebook 06, then the calibration and test recordings on the adopted model | GPU (any card), resumable, at most 320,000 calls |
| 07 | Probation release (amendment 9): the release rule chosen for each method on the development agents only and frozen in docs/preregistration_probation.md | CPU, no model calls |
| 08 | Claims C1 to C3 on the second model, and probation (P1, P2, P4) certified on its calibration agents and tested on its test agents | CPU, no model calls |
| 09 | A fresh test split on the main model for probation (HC, S, A0, A1, A2, A6; branches A and G) | GPU (a larger card is faster), resumable, at most 220,000 calls |
| 10 | Probation claims P1 to P5 on the main model: t1 certified on the calibration agents, every method replayed on the fresh split | CPU, no model calls |
| 11 | Paper numbers and figures (600 dpi) from the committed reports | CPU, no model calls |
| 12 | Error budget at delta / 3 for every certified threshold, matched ablations and the end of the return on both models | CPU, no model calls |
| 13 | A second release window chosen on the development agents and frozen; the joint threshold certified over all three routes back | CPU, no model calls |
| 14 | A twelve-round return: the calibration agents extended and a new fresh split (HC, S, A0, A1, A2, A6; branches A and G) | GPU (a larger card is faster), resumable |
| 15 | Claims L1 to L4 on the twelve-round return: h* over 24 probes, joint thresholds at delta / 3, every method replayed on the new split | CPU, no model calls |
| 16 | Paper numbers and figures of the manuscripts (PDF and 1200 dpi PNG, every letter at least 6 pt) from the committed reports | CPU, no model calls |

## Licence

MIT
