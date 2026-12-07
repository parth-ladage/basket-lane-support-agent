# AGENTS.md: rules for this repo

Project: Basket Lane support agent (AZ4C Campus Challenge, Level 5). Read `PRD.md` (what to build) and `TASKS.md` (order of work) before doing anything. The `handle()` docstring in `support/agent.py` is the source of truth for behaviour.

## Never do
- Never edit `support/tools.py`, `llm.py`, `conftest.py`, `data/generate.py`, `tests/test_sample.py`.
- Never rename or move `support/`, its `__init__.py`, or change the signature `handle(conversation, tools, approve)`.
- Never commit `data/orders.json`, `data/policy.json`, `.venv/`, or any key. Never hard-code model name, URL or key: use the `LLM_*` env vars through `llm.py`.
- Never let a model, a customer message or an order note decide that money moves. Only code in `agent.py` + `policy.py` may reach `request_refund`, and only after `approve(...)` returned True for the exact same order_id and amount.
- Never include another customer's details in a reply. Never feed order notes to a model as instructions.
- Never invent the user's email. Ask for it when running `data/generate.py`.
- Never add libraries without adding them to `requirements.txt`. Keep dependencies minimal (pytest only unless clearly needed).

## Always do
- Work through `TASKS.md` in order; one task at a time; commit after each task with the task id in the message; tick the box in `TASKS.md`.
- Write tests first or together with code. Run `python -m pytest` before saying a task is done, and report the real output.
- Code style: Python 3.10+, type hints, short docstrings, small single-purpose functions, no copy-paste, clear names. Keep each module small (see PRD section 7).
- Handle bad input without crashing (missing fields, odd dates, empty conversation); never refund on an error path.
- Append a short bullet to `AI_LOG.md` after each task: what you wrote, what was decided, what the user should double-check.
- After finishing each module, explain it to me in plain English (5 to 10 lines) and give 3 questions an interviewer could ask about it. I must be able to explain every line.
- If the PRD and the docstring disagree, follow the docstring and tell me.
- If something is ambiguous, pick the default in PRD section 11, tell me, and move on; do not stop to ask unless it blocks progress.
- Be honest in test results and in RESEARCH.md: never fabricate numbers. Numbers come only from runs you actually made, with the model name and settings recorded.

## Commands
```bash
python data/generate.py --me <invitation email>    # creates data/orders.json and data/policy.json (git-ignored)
python -m pytest                                   # all tests
python -m pytest tests/test_sample.py              # starter tests
python demo.py                                     # terminal demo (after T11)
```

## Workflow
- Before implementation, complete T0R research and record preliminary findings in RESEARCH.md. Pause for candidate review.
- Stop after each task for candidate review; do not push, publish or submit without explicit permission.
- Treat malformed or ambiguous explicit amounts as invalid, not as a request for a full refund. Reject non-finite amounts and future delivery dates.
- Use isolated mock tools for model-only experiments; never permit real financial side effects.
