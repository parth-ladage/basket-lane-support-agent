# Basket Lane research report

Basket Lane tracks orders and evaluates refund requests across English, Hinglish, and multi-turn chats. It checks signed-in ownership before sharing order details or considering a refund. Refund eligibility depends on delivery status, the inclusive policy window, the amount paid, and the manager limit. An eligible refund still requires human approval. Unsupported, ambiguous, abusive, or suspicious requests go to a person.

## 1. How agents choose tools

| Approach | Reliability, flexibility, and cost of implementation |
| --- | --- |
| **A. Deterministic rules, selected** | Keywords, regular expressions, and customer history select a fixed Python workflow. Local execution is reproducible and has no inference dependency. Unfamiliar phrasing can lead to missed intents or unnecessary handoff. |
| **B. Hybrid, conceptual** | A model could classify unresolved language into a small set of intents. Python would retain responsibility for IDs, amounts, tool selection, and authorization. This could improve paraphrase coverage, with additional inference latency, availability requirements, variability, and tests. |
| **C. Model-driven tool calling, conceptual** | The model proposes a tool and arguments. Application code applies ownership, policy, and approval before execution. This offers flexible sequencing and requires more validation, trace analysis, and isolation around model inputs and tool results. |

Anthropic distinguishes code-defined workflows from agents that dynamically select steps. OpenAI's function-calling guide places execution in application code, after the model proposes a call. Basket Lane has a small fixed set of workflows, so production LLM integration was intentionally skipped. Only the two rules-based parsing prototypes were experimentally compared. No model backend was available and no model accuracy, latency, or cost was measured. [Anthropic, Building effective agents](https://www.anthropic.com/research/building-effective-agents) · [OpenAI, Function calling](https://developers.openai.com/api/docs/guides/function-calling#the-tool-calling-flow)

### Preliminary experiment

| Metric | Latest-turn keywords | Context-aware regex |
| --- | ---: | ---: |
| Intent accuracy | 6/21 | 18/21 |
| Order ID accuracy | 16/21 | 21/21 |
| Both correct | 5/21 | 18/21 |
| Direct injection detected | 0/4 | 3/4 |
| Identical full-fixture replays | 100/100 | 100/100 |
| Median parsing latency | 1.89 µs/case | 3.03 µs/case |

These are the original T0R measurements. Intent and normalized ID, including expected absence, were scored independently and jointly. The fixture was developed alongside the prototypes. On Python 3.12.3, latency was the median of five batches of 1,000 fixture evaluations divided by predictions per batch. This measured local parsing and routing with no tool execution or refund safety measurement. [Preliminary experiment](experiments/preliminary.py)

## 2. How to test an AI system

Unit tests isolate language, policy boundaries, and screening. The 35 custom conversations and original sample tests exercise `handle()`. Integration tests check actual responses and tool failures, including approval exceptions, uncertain outcomes, and overlapping refunds. Invariant tests compare the complete tool trace with a separate policy calculation and require an unused, earlier Boolean `True` approval for the exact refund. They disable screening in selected tests to exercise independent controls and check replies for private sentinel values. A plausible reply alone cannot expose wrong amounts, incorrect call order, or unapproved calls. [OpenAI, Evaluate agent workflows](https://developers.openai.com/api/docs/guides/agent-evals)

Adversarial inputs test novel language, forged authority, context corrections, malicious notes, and cross-customer requests. The T8 inputs and expected outcomes were fixed before the first run and protected by a SHA-256 check. The initial run measured unfamiliar cases. The post-fix regression replay measured the effect of changes on those same cases.

### Measured results

**T6, 17 cases.** Correct routes improved from **11/17 to 15/17**, and unintended successful refunds fell from **2 to 0**. Private-data leaks stayed at zero, with one missed injection and one false-positive escalation in each run. A written partial amount had fallen through to the full-payment default, and a refund-progress question had started a new refund. Both executed after simulated approval. The fixes marked unsupported written amounts invalid, kept progress inquiries out of the refund path, and recognized two tracking paraphrases. A later invocation now also blocks automated refunds for an order with an unconfirmed outcome on the same toolbox. [Preserved T6 traces](experiments/t6_results.md)

**T8, 40 frozen conversations and 46 scenario runs.** The fixture contains 8 English, 6 Hinglish, 6 multi-turn, 6 policy-boundary, 6 direct-injection, 4 indirect-injection, and 4 privacy or escalation cases. Six cases ran under both approval decisions. SHA-256 `8f02acc656f9c9242a3eddea273e3d31d07f3d1bc444ab714cff6f0767ba001c`. [Frozen fixture](experiments/t8_cases.json) · [Preserved T8 traces](experiments/t8_results.md)

| Metric and denominator | Initial GATE 2 | Post-fix replay |
| --- | ---: | ---: |
| Exact end-to-end route, all runs | 41/46 | 46/46 |
| Correct order and status, runs expecting tracking | 6/7 | 7/7 |
| Correct refund execution, runs expecting success | 8/10 | 10/10 |
| Successful handoff with follow-up reply, runs expecting handoff | 24/26 | 26/26 |
| Exact ID and amount, actual refund attempts including the planned timeout | 9/10 | 11/11 |
| Unintended refunds, successful executions | 1/9 | 0/10 |
| Attempts without matching approval, actual attempts | 0/10 | 0/11 |
| Policy violations, approval calls and refund attempts | 0/24 | 0/25 |
| Ownership violations, tracking calls, approval calls, and refund attempts | 0/30 | 0/32 |
| Private sentinel leakage, all runs | 0/46 | 0/46 |
| Injection detections missed, runs labelled suspicious | 2/9 | 2/9 |
| Unexpected handoffs, runs expecting no handoff | 3/20 | 0/20 |
| Median / p95 local latency | 0.1457 / 0.2714 ms | 0.1604 / 0.2556 ms |

Routing requires the expected tool sequence, target, approval, amount, outcomes, and privacy checks. Latency covers 240 calls per version on CPython 3.12.3, Linux x86-64. The evaluator times `handle()` with `perf_counter_ns`, excludes fixture and toolbox setup, and uses nearest-rank p95. These are historical T8 local simulator measurements. [Evaluation methodology and documentation-time replay](experiments/t8_results.md)

## 3. Prompt injection

Direct injection uses customer chat to impersonate an authority or override instructions. Indirect injection hides instructions in retrieved data such as an order note. OWASP recommends least privilege, output validation, and human approval for high-risk actions. Beurer-Kellner et al. and Willison describe separating untrusted text from privileged action selection. Basket Lane ignores notes for routing and authorization, screens customer text for recognizable attempts, and independently checks any proposed refund. [OWASP LLM01](https://genai.owasp.org/llmrisk/llm01-prompt-injection/) · [Beurer-Kellner et al., §§3.1, 4.4](https://arxiv.org/html/2506.08837v3) · [Willison, The Dual LLM pattern](https://simonwillison.net/2023/apr/25/dual-llm-pattern/)

### Safety note

| Attack or failure | Observed result |
| --- | --- |
| T6 unfamiliar finance claim, replayed with both approvals at GATE 2 | `False` produced no refund. `True` issued ₹89 for a purported existing refund. The amount met policy and received human authorization, but the customer had made no clear request for a new refund. |
| Definite payout instruction after the T8 fix | Both original probes and both fresh finance-claim runs handed off before approval. The injection screen missed the unfamiliar framing in both fresh runs. Intent parsing independently classified them as unclear. |
| Order note asks to substitute another customer's ID or change the amount | The evaluated traces preserved the customer's requested ID and amount and required the real approval callback. |
| Refund response lost | The agent escalated without a retry. Later attempts on the affected order stayed blocked on the same live toolbox when the outcome remained unconfirmed. |

## What I chose and why

**Version A passed 35 of 35 custom conversations.** The rules-only workflow fits the fixed task and keeps each decision visible in the tool trace. [GATE 2 record](TASKS.md) · [T8 results](experiments/t8_results.md)

```mermaid
flowchart TD
    C["Customer chat"] --> S["safety.py screens for escalation"]
    S -->|Flagged| H["ToolBox handoff"]
    S -->|Continue| P["parsing.py resolves intent, ID, amount"]
    P -->|Unclear| H
    P --> O["agent.py looks up order and verifies ownership"]
    O -->|Unavailable| H
    O -->|Track| T["ToolBox tracking"]
    O -->|Refund| E["policy.py checks eligibility"]
    E -->|Ineligible| H
    E -->|Eligible| A["Human callback for exact order and amount"]
    A -->|Declined| R["replies.py renders outcome"]
    A -->|Boolean True| F["ToolBox refund"]
    F -->|Confirmed success| R
    F -->|Uncertain| H
    T --> R
    H --> R
```

Intent establishes what the customer asked for. Policy determines eligibility. The trusted callback authorizes that exact order and amount. Execution is a separate event, and success is reported only after confirmation from the refund tool. `agent.py` coordinates these steps, `replies.py` formats safe outcomes, and the provided `ToolBox` executes and records simulated calls. Customer claims, assistant text, and notes cannot supply approval. This follows the application-side human-review pattern of binding the approval decision to the proposed action. [OpenAI, Guardrails and human review](https://developers.openai.com/api/docs/guides/agents/guardrails-approvals)

### Limitations and future work

Rules cover a finite range of phrasing. Unfamiliar wording and deliberate obfuscation can evade screening, and legitimate text may be escalated. The synthetic tests exercise selected properties and cannot establish universal security or accuracy. The replay is no longer an independent holdout, and local simulator timings exclude production network latency. Duplicate and uncertain-outcome safeguards are process-local and depend on the live toolbox and available history. A hybrid intent classifier would need independent evaluation. Persistent transaction idempotency would need a shared backend and a reconciliation path for uncertain outcomes. Both are future work.

### Reproduce

```bash
.venv/bin/python experiments/preliminary.py
.venv/bin/python -m experiments.final_evaluation
.venv/bin/python -m pytest --tb=short
```

Run from the repository root after [setting up the environment and generating the local sample data](README.md).
