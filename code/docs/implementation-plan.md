# Invoice Exception Desk Implementation Plan

> Execute inline using executing-plans and test-driven-development.

**Goal:** Deliver the approved Associate Part A solution.
**Architecture:** Read-only tools, model planner and four specialists, deterministic validation, saved decisions.
**Tech Stack:** Python 3.12 standard library; hosted Groq/Gemini HTTP APIs.
**Spec:** design.md plus unchanged START_HERE.md, COMMON.md and AP-POL.

## Global constraints
- Work only inside code/; preserve supplied hooks.
- DATA_DIR controls all source reads; no local models or other providers.
- python -m app run/eval; 10 expected cases and score.json.
- Never represent scripted tests as live model evaluation.

## Review focus
Missing records fail closed; duplicate boundaries and price/date boundaries use policy; untrusted text cannot change tools; retries are bounded; no saved decision on model failure.

### Task 1: policy and evidence
- [ ] Add failing unit tests for samples, rule precedence, date/price boundaries and read-only DATA_DIR tools.
- [x] Implement tools.py and policy.py, then run tests.
### Task 2: agent workflow and provider
- [ ] Add failing tests for dynamic routing, invalid replies/retries and write suppression on failure.
- [x] Implement model.py, workflow.py and storage.py with injectable model transport; run tests.
### Task 3: CLI and deliverables
- [x] Test CLI run/eval, scoring, hold letter and mock ERP output.
- [x] Implement __main__.py; create 10 cases and independent expected answers; run tests.
- [x] Add README, diagram, AI_USAGE and demo/submission instructions.
- [ ] Run live evaluation if a provider key is available, preserving honest verification status otherwise.
- [x] Review whole change and verify unchanged starter assets and no secrets staged.

## Verification ledger

17 offline unit/integration tests pass, including all 10 business fixtures with explicitly scripted model responses. Python compileall passes. Review corrections: aggregate invoice quantities per PO line/item, and include actual versus expected GST figures in hold letters. All root source-pack files and supplied code hooks match archive bytes. Staged files were checked against assessment tokens and model secrets; none were found.

Live CLI evaluation was attempted but completed zero cases because no provider key exists. score.json records this as incomplete with errors, not successful accuracy. Real editor activity capture remains unverified. GitHub publication and video recording are pending those external setup steps.

Ruling: work in the extracted standalone repository on codex/invoice-desk to preserve the folder opened for recording; no duplicate worktree is needed. Runtime model adapter is standard-library HTTP so requirements.txt contains no third-party dependencies. Test failures caused by the desktop sandbox temporary directory were resolved by setting TEMP/TMP to the workspace scratch directory for test commands.
