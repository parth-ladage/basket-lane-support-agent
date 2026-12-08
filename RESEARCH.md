# Basket Lane research summary

Basket Lane tracks orders and handles eligible refunds in English, Hinglish, and multi-turn chat. It verifies ownership and sends unsupported, ambiguous, or suspicious requests to a person.

## 1. How agents choose tools

| Approach | Trade-off |
| --- | --- |
| Deterministic rules | Predictable offline routing and readable traces. Coverage depends on recognized phrasing. |
| Hybrid intent classification | A model could recognize more paraphrases while Python controls tools and authorization. Adds inference latency, dependencies, and variability. |
| Model-driven tool calling | A model proposes tools and arguments. Application code validates and executes them. Flexible, with more validation and exposure to untrusted inputs. |

Only the two rules-based prototypes were measured. On 21 development cases, latest-turn keywords got intent and ID jointly correct in **5/21** cases. Regex plus customer history reached **18/21**. This measured parsing and routing. [Experimental details](experiments/research_details.md) · [Anthropic](https://www.anthropic.com/research/building-effective-agents) · [OpenAI function calling](https://developers.openai.com/api/docs/guides/function-calling#the-tool-calling-flow)

## 2. How to test an AI system

Alongside unit and conversation tests, inspect ordered tool calls, exact amounts, matching prior approvals, independent policy checks, and privacy sentinels. A plausible reply can hide an incorrect action. T6 routing improved from **11/17 to 15/17**. The **initial** T8 evaluation routed **41/46** runs correctly on 40 fresh frozen conversations. The **post-fix regression replay** on those same inputs reached **46/46** routes and **42/46** intent labels. It observed zero unintended refunds, approval bypasses, policy or ownership violations, and private-data leaks. [T6 evidence](experiments/t6_results.md) · [T8 evidence](experiments/t8_results.md)

## 3. Prompt injection and safety findings

Direct injection uses chat to fake authority. Indirect injection puts instructions in retrieved data. A malicious order note could not replace the requested amount or grant approval in the evaluated cases. One baseline finance claim caused an unintended refund when the simulated approver said yes. It concerned a purported existing payout. The fix now hands off before approval. Detection remained **7/9** on suspicious runs because intent parsing handed off both runs of one unfamiliar claim. [OWASP LLM01](https://genai.owasp.org/llmrisk/llm01-prompt-injection/) · [Beurer-Kellner et al.](https://arxiv.org/html/2506.08837v3)

## What I chose and why

Version A passed **35/35 custom conversations**. The fixed workflow keeps intent, policy, and authorization separate. An eligible refund requires Boolean `True` for the exact order and amount before execution. No model backend was available, and the rules require none. Finite synthetic cases leave gaps in language coverage. Simulator timing excludes network latency. Duplicate and uncertain-refund guards depend on the live toolbox and process. A hybrid classifier and persistent idempotency remain future work. [Full methods and reproduction commands](experiments/research_details.md)
