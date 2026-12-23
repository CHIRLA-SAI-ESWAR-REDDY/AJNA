# Phase 10 — Optional local AI feedback

## Setup and verification

Install Ollama from https://ollama.com/download/windows and run it locally. In PowerShell run `ollama pull qwen2.5:3b` to download the default model. This is a separate model download. To select another locally installed model set `$env:AJNA_LLM_MODEL = "name:tag"` before starting Ajna. The adapter uses 127.0.0.1 port 11434, disables environment proxies and redirects, and rejects cloud tags and remote model metadata. Use a trusted local service and keep cloud features disabled.

Run `python -B start.py --check-coaching` from the checkout. The check sends a synthetic queue example in three language modes. It checks response structure, script and citations. Human review is still required for language quality, factual relevance and safety. A failed check does not prevent normal startup or manual evaluation.

## Workflow

1. The candidate opens the assignment and selects **Allow local AI feedback** before starting or after submitting. This is optional. Permission can be withdrawn until publication. Withdrawal blocks new requests and discards a pending response if detected before return. It cannot recall material already viewed or copied.
2. The assigned evaluator or an administrator opens the submitted assessment. Reopen if permission changed. Expand **Draft AI feedback** under a question. For a recording, check the transcript against playback. Use the live draft or generate the selected full transcript for each clip first.
3. Choose English, Hindi or Telugu and select **Generate suggestions**. The model receives one question and the corresponding answer lines with evidence IDs. Answer text may itself contain personal information. No account fields, raw recordings, private notes, numeric scores or camera observations are added.
4. Inspect the quote and original line behind each suggestion. Text is displayed as plain text. Evidence validation checks source membership, not whether an interpretation logically follows. **Add to editable feedback** appends only the selected text. Edit and save or publish separately. The AI cannot set the score or publish. Unselected drafts are temporary.

## Failure handling

An unavailable service, timeout, malformed JSON, unsupported fields, unrecognized evidence ID or mismatched quote prevents returning the draft. The timeout is 90 seconds. Requests over 40 nonempty answer lines or 11,500 combined UTF-8 bytes are declined. Manual feedback remains available.

The automated tests use a simulated HTTP provider and isolated MongoDB. They cover three language scripts, consent, withdrawal, reviewer access, evidence matching, provider outages and manual publication. They do not establish actual model performance.
