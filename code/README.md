# Invoice Exception Desk

Associate Engineer / Part A. A hosted-model orchestrator routes invoices through four model-powered specialists: duplicate, vendor risk, three-way matching and GST. Read-only tools provide evidence; independent deterministic policy checks validate agent findings before saving the mock decision.

## Set up and run

Use Python **3.12**. From repository root in PowerShell:

```powershell
py -3.12 -m venv code/.venv
.\code\.venv\Scripts\Activate.ps1
python check_setup.py
cd code
python -m pip install -r requirements.txt
Copy-Item .env.example .env  # only if .env does not already exist
```

The prepared local workspace already has a working Python 3.12 environment; activate it instead of recreating it. Enter a free Groq or Gemini API key privately in `.env`. Never commit it. Standard library only: no third-party dependencies are needed.

```powershell
$env:DATA_DIR = (Resolve-Path ..).Path
python -m app run --case ../samples/UC1-S02.json --out out/UC1-S02.json
python -m app eval --cases ../samples
python -m app eval --cases tests/cases
python -m unittest discover -s tests -v
```

`DATA_DIR` is the root of the source pack and defaults to repository root. All business-data reads use that folder. Results go to the requested `--out` file; ERP updates go to repository-root `mock_system/erp_payment_status.jsonl`, hold letters to `mock_system/outbox/<invoice_id>.md`, and traces to `code/traces/<trace_id>.jsonl`.

The terminal prints the model's plan, rationale, specialist outcomes and saved decision. This is Part A: `needs_human` accurately flags every hold/escalation and payment above INR 500000, but no approval gate is implemented. `--auto-approve` is accepted for compatibility; `approve` explicitly reports that restart/resume belongs to Part B. No external payment or email is sent.

## Design

See [architecture](docs/architecture.md) and [approved design](docs/design.md). The planner sees a triage summary from tools and chooses agent order. Safety validation requires duplicate, vendor-risk and matching checks before ordinary payment; tax is required when PO and receipts exist. On a verified duplicate or decisive fraud risk, remaining lower-priority checks are skipped. Missing PO/GRN paths omit unnecessary tax work. The trace records exactly what ran and what was skipped.

Every specialist independently reports reason codes, explanation and exact citations. Invalid JSON, unsupported citations or findings that disagree with the verifier are retried up to twice. Reason precedence follows AP-POL 7.1. Other reasons include those discovered by completed checks; skipped checks are never represented as performed. Monetary comparisons use Decimal, including signed agreement dates, +/-2% price tolerance, duplicate normalization, bank-change thresholds and summed received quantities.

## Tools

| Named tool | Input | Output |
|---|---|---|
| get_invoice / get_invoice_lines | Invoice ID | Header and ordered lines |
| get_vendor | Vendor ID | Status and bank-change date |
| get_po / get_po_lines | PO ID | PO header and lines |
| get_goods_receipts / get_received_lines | PO ID | GRNs and quantities |
| find_duplicate_candidates | Vendor, total, invoice | Other matching recorded invoices |
| get_item_tax_rates | Invoice ID | Relevant item-master rates |
| read_document | Pack-relative path | Policy, signed agreement, covering email |
| Mock writer | Verified final decision | ERP audit row and hold letter |

SQLite uses read-only connections and parameterized queries. Documents cannot escape DATA_DIR. Agents receive only tool-returned evidence; no filesystem, SQL or shell capability is exposed to a model. Vendor text is untrusted information and cannot grant approval.

## Models used and why

Groq defaults and verified configuration: `openai/gpt-oss-20b` for planning and `openai/gpt-oss-120b` for specialists. Live checks showed that the larger specialist was more reliable on quantity discrepancies; the smaller model handles constrained routing. Gemini is also supported, defaulting to `gemini-2.5-flash`, but was not live-tested. Model availability and free quotas vary by account: set `ORCHESTRATOR_MODEL` and `SPECIALIST_MODEL` to available models. `MODEL_PROVIDER` can be `groq` or `gemini`; blank chooses Groq if its key exists, otherwise Gemini.

Keys and provider addresses are read only from the four original variables in `.env.example`. Process variables take precedence. Each request, reply, attempt, token usage and latency is traced. References: [Groq API](https://console.groq.com/docs/api-reference), [Gemini compatibility](https://ai.google.dev/gemini-api/docs/openai).

## Failure handling

Model calls have three total attempts. Groq calls are spaced by at least 6.2 seconds per model within a process to accommodate the tested 10-request/minute tier. HTTP 429/5xx retries honor fractional Retry-After and provider-message delays, up to 45 seconds. Authentication/model configuration failures stop immediately. Missing invoice/vendor/item/policy or inconsistent PO lines fail closed; missing PO/GRN follows its defined escalation/hold rule. A failed model run saves a failure trace, exits nonzero and writes no ERP decision for that run. Logs redact configured keys, and authorization headers are not logged. The HTTP adapter supplies an application User-Agent to avoid Groq rejecting Python's default client identity.

Repeated successful runs append ERP audit rows; this is a mock history, not an idempotent payment integration. Concurrent writers and multi-file transactional recovery are outside Part A.

## Tests and score

Ten cases and expected answers cover all nine reason codes. Five are the supplied samples; five additional records are independently checked in [test provenance](docs/test-provenance.md). Unit tests additionally cover price/date/amount boundaries, split-line quantity, retries, rate limits, write suppression and untrusted covering text.

`python -m app eval --cases tests/cases` writes `tests/score.json`. Decision, accepted reason, amount tolerance, required citations and needs_human are equally scored. Failed runs score zero and cause a nonzero exit. `completed` and `status` distinguish failures from completed evaluation.

**Verified live result: 100% across all ten supplied/custom cases, completed 16 December 2026.** The initial folder evaluation scored 60% because four cases stopped on rate limits. Those cases were rerun live after fixes, and every successful output was verified against its exact saved decision and model trace. `tests/score.json` records that methodology and per-case trace IDs. This is an aggregate after live retries, not a claim that the first fresh batch passed. Hidden-case performance is unmeasured. Offline tests inject explicit scripted replies and are separate from this live score. A fresh full evaluator run makes new model calls and can take several minutes on free quotas.

## Demo and submission

Follow [demo and submission](docs/demo-and-submission.md). Preserve supplied pack files and recording settings, include AI_USAGE.md and the genuine score, and exclude keys/virtual environments. The recording check accepting the endpoint is not itself evidence of captured editor activity.
