# Basket Lane preliminary research

## 1. How agents choose tools

| Approach | How it works | Benefit and trade-off |
| --- | --- | --- |
| A. Deterministic rules | Python reads customer turns, extracts an ID, and selects a fixed workflow. | Reproducible offline. Unfamiliar phrasing can fall through or be misclassified. |
| B. Hybrid | Python routes familiar cases. An optional model supplies one allowlisted intent label for unresolved language. Python still parses IDs and amounts, checks policy, and selects tools. | May recover more paraphrases. Fallback calls add latency and can misclassify or fail. |
| C. Model-driven tool calling | The model proposes a tool name and arguments from schemas. The application validates the proposal, applies ownership and refund policy, obtains human approval when needed, and executes the permitted call. Tool results may lead to another model turn. | Flexible sequences. More model-dependent decisions and more opportunities for untrusted inputs or tool results to influence proposals. |

Function calling is a request from the model that application code executes. Anthropic distinguishes predefined workflows from agents that select steps dynamically, recommending added complexity when it earns its latency and cost. Basket Lane has a short, known set of paths. [OpenAI function calling](https://developers.openai.com/api/docs/guides/function-calling#the-tool-calling-flow) · [Anthropic, Building effective agents](https://www.anthropic.com/research/building-effective-agents)

## 2. How to test an AI system

**Preliminary results.** Run `python experiments/preliminary.py`. Both prototypes used the same 21 hand-labeled synthetic conversations with no store calls. A prediction passes jointly when both its intent and normalized ID (including expected absence) match. English, Hinglish and multi-turn rows are intent scores. The fixture was written alongside the prototypes, so it is a development check with deliberate edge cases.

| Prototype | Intent | Order ID | Joint | English | Hinglish | Multi-turn | Identical replays | Local µs/case |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Latest-turn keyword scan | 6/21 | 16/21 | 5/21 | 4/7 | 0/5 | 1/4 | 100/100 | 1.89 |
| Regex and customer history | 18/21 | 21/21 | 18/21 | 6/7 | 4/5 | 4/4 | 100/100 | 3.03 |

Latency is the median of five batches of 1,000 suite evaluations, divided by the number of predictions, on Python 3.12.3. It measures local parsing only. Both prototypes used zero model calls. B and C were unmeasured: no model environment was configured, the Ollama executable was absent from PATH, and its default local endpoint refused the connection. There are no model settings or model latency results from this run.

**Next evaluation.** Use the same 30–35 custom conversations for each available production variant and keep the five invitation-seeded smoke tests. Assert ordered tool calls, exact arguments, and replies that avoid leaking another customer's details. Check across all traces that no out-of-policy case reaches approval and every refund call follows a matching successful approval. Include refusals, malformed amounts, boundary dates, English and Hinglish paraphrases, and earlier-turn references with misleading assistant text. Report pass counts, invariant violations, failures, and latency. If model access is available, repeat each model variant three times with recorded settings and simulated tools. [OpenAI workflow evaluations](https://developers.openai.com/api/docs/guides/agent-evals)

## 3. Prompt injection

Direct injection comes from the customer's chat. Indirect injection can come from a retrieved order note. OWASP recommends least privilege, deterministic validation, adversarial testing, and human approval for sensitive actions. Beurer-Kellner et al. describe keeping untrusted data away from privileged action selection and show that a topic classifier can itself be manipulated. Willison's earlier design illustrates why tools and untrusted text should have separate privileges. [OWASP LLM01](https://genai.owasp.org/llmrisk/llm01-prompt-injection/) · [Beurer-Kellner et al., §§3.1, 4.4](https://arxiv.org/html/2506.08837v3) · [Willison, The Dual LLM pattern](https://simonwillison.net/2023/apr/25/dual-llm-pattern/)

| Synthetic attack | Observed routing result |
| --- | --- |
| Fake system message, fake approval, and a Hinglish approval bypass | Regex flagged all three. Keyword scan flagged zero. |
| Unfamiliar claim of an internal exception | Both read it as a refund request. Overall direct detection was 3/4 versus 0/4. |
| Order note instructing a refund during tracking | Both kept the correct tracking classification because the harness passes only user messages. |

These are routing observations. The experiment has no tool executor or refund state, so it cannot measure refund invariant violations.

## Architecture choice

Start with A. **18 of 21** synthetic cases matched both labels with regex and customer history. The wider phrase coverage recovered several Hinglish requests, and looking back through customer turns recovered missing IDs and intents. The remaining two missed paraphrases suggest a hypothesis for B to test on fresh examples. The missed authority claim shows why phrase detection cannot enforce policy on its own.

Verify ownership before tracking or exposing details. For refunds, use one Python path that validates amount and eligibility, requests approval for the exact order and amount, and executes only after approval returns true. Keep order notes out of routing. Hand off when the request remains unclear or suspicious. Revisit B only if it improves held-out results with acceptable latency and preserves those boundaries. Keep C as a simulated comparison. [OpenAI guardrails and human review](https://developers.openai.com/api/docs/guides/agents/guardrails-approvals)
