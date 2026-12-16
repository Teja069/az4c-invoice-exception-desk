# AI usage disclosure

OpenAI Codex assisted with reading the supplied brief and data pack, environment setup, design, implementation, tests, debugging and documentation. A separate Codex reviewer identified split-line quantity and GST-letter issues, which were corrected.

The candidate reported signing into Claude Code and sending a requirements-summary prompt. The supplied AZ4C setup check accepts the assessment settings, but from this Codex environment it has not found an editor activity snapshot. Actual Claude Code activity recording is therefore not independently verified. Codex is not an editor named by the supplied recording hooks. No activity events were fabricated and no recording settings were changed.

Runtime agents use hosted Groq or Gemini APIs only. Offline tests inject explicit scripted model responses and simulated failures; those tests do not establish model accuracy. Genuine Groq live runs completed all ten business cases with a final aggregate score of 100% after failed cases were rerun. The initial folder batch scored 60% due to rate limits. Fixes addressed the HTTP User-Agent, Windows console encoding, valid policy citations, retry delays, request pacing and missing-PO guidance. The live configuration used GPT-OSS 20B for planning and 120B for specialists. Gemini was not live-tested. Genuine supported-editor recording remains unverified.

The candidate should review and understand the implementation before submission and the follow-up interview. No candidate review or live verification is claimed here without evidence.
