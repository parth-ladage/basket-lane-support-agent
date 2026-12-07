# AI assistance log

Record each task, AI contributions, candidate changes, actual verification and remaining limitations. Do not claim candidate verification until confirmed.

- Planning: ChatGPT adapted the supplied planning documents for Codex; no implementation or tests run.
- T0: Codex reviewed the starter contracts, set up the local Python environment and Git, and added ignore rules. The invitation-seeded baseline collected eight tests and all eight reached the unimplemented `handle()`. Candidate review: confirm the shared test fixture schema and the starter handoff rule before research.
- T0R: Codex corrected the PRD and task plan against the starter contract, reviewed the linked primary sources, and ran two offline prototypes on 21 synthetic cases. No model backend was available. Candidate review: check the case labels, the missed approval claim, and the recommendation to build the rules-only workflow first.
- T1: Codex added pure refund eligibility checks and parametrized tests. The policy uses the supplied date and decimal comparisons without rounding. All 66 policy cases passed. The full suite also had the eight expected `NotImplementedError` failures. Candidate review: confirm the inclusive date and amount boundaries and the accepted input formats.
- T2: Codex preserved the three starter conversations and tightened their tool expectations, added 12 cases and three synthetic orders, and validated fixture consistency. Pytest collected 86 cases, with 66 policy passes and 20 expected `NotImplementedError` failures. Candidate review: confirm the manager-limit example stays within the paid amount and that the injected note still requires approval. Exact arguments, ordering, privacy, and approval invariants are scheduled for T6.
