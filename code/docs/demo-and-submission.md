# Four-minute demo and submission

Do not show `.env`, API keys, assessment credentials or sign-in screens. Use a real provider-backed run, never scripted unit-test replies.

## Before recording

Activate code/.venv, configure a Groq/Gemini key privately and run from code/:

```powershell
$env:DATA_DIR = (Resolve-Path ..).Path
python -m unittest discover -s tests -v
python -m app eval --cases tests/cases
python -m app run --case ../samples/UC1-S02.json --out out/demo.json
```

Resolve provider errors before recording. From repository root, verify actual editor recording with `python check_setup.py`; accepted settings alone are not a recorded-activity confirmation.

## Video outline

| Time | Show |
|---|---|
| 0:00–0:30 | Architecture: orchestrator plus four specialists, read-only local evidence and hosted models |
| 0:30–1:45 | One full S02 run: printed plan, rationale, checks, QTY_SHORT hold and amount |
| 1:45–2:30 | out/demo.json and matching row in ../mock_system/erp_payment_status.jsonl; explain Part A and needs_human |
| 2:30–3:00 | ../mock_system/outbox/INV-20041.md; show expected versus invoiced quantities |
| 3:00–3:30 | traces/<trace_id>.jsonl: actual model attempts, validation and saved decision |
| 3:30–4:15 | Successful live tests/score.json, retries and optional duplicate case UC1-T09 to demonstrate skipping |

Use your existing Windows recorder. Upload to YouTube unlisted, Loom or Drive; verify playback and link access in a private browser window.

## Public GitHub repository

Push the whole starter folder, with work inside code/. Preserve original assets and hooks. Review staged files to ensure `.env`, `.venv` and `.az4c/candidate.json` are excluded. The supplied nested gitignore excludes candidate.json.

```powershell
# Repository root, after successful live verification:
git status --short
git add .
git diff --cached --stat
git status --short
git commit -m "Build Invoice Exception Desk Associate Part A"
git remote add origin https://github.com/YOUR_USERNAME/az4c-invoice-exception-desk.git
git push -u origin codex/invoice-desk
```

Create a public repository first. Set its default branch to codex/invoice-desk if necessary. Setup instructions live in code/README.md, preserving the supplied root README.

## Email draft

Subject: [AI Agent Developer Assignment] YOUR NAME — Associate Engineer — Invoice Exception Desk

Hello,

Please find my AI Agent Developer Assignment submission for the Associate Engineer track:

- Public repository: INSERT VERIFIED LINK
- Demo video: INSERT VERIFIED LINK
- Setup and design: code/README.md
- Test results: code/tests/score.json

The submission implements Part A with dynamic orchestrator routing, four specialist agents, tool-based evidence, validated/retried model replies, model-call traces and saved mock decisions.

Regards,
YOUR NAME

Send only after the live score and links are verified. No submission email has been sent automatically.
