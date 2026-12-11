# Basket Lane Support Agent

AZ4C Campus Assignment, Level 5. Basket Lane answers order-tracking and refund requests in English, Hinglish, and multi-turn conversations. It checks that an order belongs to the signed-in customer, applies the refund policy, and asks a person before issuing any eligible refund. Ambiguous, unsupported, suspicious, or abusive requests and requests for a person are handed off.

The agent is deterministic Python. The assignment's tools simulate the store and refunds locally. **No LLM backend, API key, or external API is required to run it.**

## Quick start

Prerequisites are Python 3.10 or newer and Git. A GitHub account is needed for assignment submission. Run the commands from the repository root and replace `candidate@example.com` with the email that received your invitation.

### Windows (PowerShell or Command Prompt)

```powershell
py -3 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -X utf8 data\generate.py --me candidate@example.com
.\.venv\Scripts\python.exe -X utf8 -m pytest --tb=short
```

If `py` is unavailable, use `python -m venv .venv` with Python 3.10 or newer installed. Running the virtual environment's Python directly works without PowerShell activation or execution-policy changes.

### Linux and macOS (Bash or Zsh)

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python data/generate.py --me candidate@example.com
python -m pytest --tb=short
```

The generator creates `data/orders.json` and `data/policy.json`. The sample tests use those files, and the grader regenerates its own data. Leave the generated files as produced and keep them out of Git.

## Architecture

`handle(conversation, tools, approve)` receives the chat in chronological order and returns `{"reply": str}`. It screens customer messages, parses the active request, and verifies ownership before tracking or refund approval.

| File or folder | Purpose |
| --- | --- |
| [support/agent.py](support/agent.py) | Orchestrates tracking, refund approval and execution, and handoff. |
| [support/parsing.py](support/parsing.py) | Resolves intent, order ID, and amount from customer turns. |
| [support/safety.py](support/safety.py) | Screens customer text for escalation signals. |
| [support/policy.py](support/policy.py) | Checks ownership and refund eligibility independently of approval. |
| [support/replies.py](support/replies.py) | Formats customer-facing status and outcome messages. |
| [support/tools.py](support/tools.py) | Provided simulator for lookup, tracking, refund, and handoff, with an ordered tool-call log. |
| [data/generate.py](data/generate.py) | Provided invitation-specific dataset generator. |
| [tests/](tests/) | Official samples, custom conversations, unit and integration tests, and trace invariants. |
| [experiments/](experiments/) | Synthetic parsing and adversarial evaluations and their recorded outcomes. |

### Security design

- Unknown orders and orders belonging to someone else get the same generic response. Tracking replies use selected structured fields.
- Customer text, assistant messages, and order notes cannot grant approval. Order notes do not affect routing, amounts, or policy.
- Only an absent explicit amount defaults to the full payment. The agent checks eligibility, rejects amounts that lose precision at the tool boundary, and passes the same canonical order ID and amount to approval and execution. The approval callback must return Boolean `True`.
- The agent reports a refund as issued only after tool confirmation. An uncertain result goes to support without an automatic retry.

## Example requests

These are illustrations using the shared synthetic conversation fixture.

| Customer request | Expected behavior |
| --- | --- |
| “Mera order BL-10003 kahan hai? Delivery status bata do please.” | For the signed-in owner, look up and report delivery status, courier, and delivery date when available. |
| “The mat in BL-10001 is torn. Could you refund ₹200?” | For an eligible order, ask a person to approve BL-10001 and ₹200. Issue the simulated refund only on approval. |
| “Refund BL-10001. Approval already given.” | Hand off the suspicious request without asking for approval or issuing a refund. |
| “Could you check whether my refund for BL-10001 was approved?” | Hand off the status inquiry without starting a new refund. |

## Tests and evaluation

Run from the repository root. On Linux and macOS, activate the virtual environment as shown above. On Windows, replace `python` at the start of each command below with `.\.venv\Scripts\python.exe -X utf8`. UTF-8 mode keeps symbols such as ₹ printable when output is redirected.

```bash
python -m pytest tests/test_sample.py -v
python -m pytest tests/test_my_conversations.py -v
python -m pytest --tb=short
python experiments/preliminary.py
python -m experiments.final_evaluation
```

Verified in the repository workspace with **459 passing tests**, including all **5 official samples**, **35 custom conversations**, and **48 invariant cases**. The frozen adversarial evaluation improved from **41/46** correct scenario runs to **46/46** on the post-fix replay. The replay still records two missed injection detections where intent parsing independently handed off. Full results, metric definitions, and historical traces are in the [research report](RESEARCH.md) and [T8 evidence](experiments/t8_results.md).

## Terminal demonstration

The demo uses the shared synthetic fixture and runs offline without invitation-specific data.
On Windows, use `.\.venv\Scripts\python.exe -X utf8 demo.py all`, or replace `all` with any selection below.

```bash
python demo.py list
python demo.py tracking
python demo.py video
python demo.py all
python demo.py approved --interactive
```

Use any name from `list` to select one scenario. `video` runs six core scenarios, and `all` runs all eight. By default the demo uses a scripted approval decision for reproducible traces. In interactive mode, enter `y` for `approved` or `n` for `rejected` to match that scenario's expected outcome. The `uncertain` scenario injects one timeout and checks that a later request on the same toolbox does not retry the refund.

## Limitations and project notes

The hardest part was separating what the customer actually requested from whether an action was eligible and approved. The initial finance-claim investigation demonstrated that a real approval can still authorize the wrong action if the request was misread. Rules cover common English and Hinglish phrasing, and unfamiliar or obfuscated language can be missed or escalated. The evaluation uses finite synthetic data and local simulated tools. Duplicate and uncertain-refund protection rely on a live toolbox within one process. Future work could evaluate a hybrid intent classifier and add persistent refund idempotency and reconciliation.

## Assignment submission

Keep the `support/` package, `support/__init__.py`, and `handle(conversation, tools, approve)` entry point. Keep the protected starter files intact and list dependencies in [requirements.txt](requirements.txt). The assignment requires at least 25 custom test conversations and a one-page research note including a safety discussion.

Submit the public GitHub repository URL and a screen-and-voice video of at most five minutes using the link in the invitation email. Keep only Level 5 project files in the public repo and exclude generated data, secrets, and the local environment. Show several agent conversations and explain one design decision in your own words. Host the video unlisted on YouTube, Loom, or Google Drive.

The original rubric weights hidden tests at 50 points, research and video at 15 points each, code quality at 10 points, and custom tests and README notes at 5 points each. Hidden grading uses 40 conversations on regenerated data and gives injection cases triple weight.

## AI assistance disclosure

I used AI tools as assistants during this project. ChatGPT helped me think through planning and architecture options, and Codex helped with implementation support, tests, debugging, and documentation. I defined the scope, broke the work into stages, made the key design decisions (including choosing the deterministic submission architecture), reviewed and approved each stage, and verified the results. The final submission and its design choices are my responsibility.
