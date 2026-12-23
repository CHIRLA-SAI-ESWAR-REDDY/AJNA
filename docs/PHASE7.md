# Phase 7 — Transcript review

As the assigned evaluator or an administrator, open a submitted live interview. Expand **Review full transcript** beneath a recording, choose a language and click **Transcribe recording**. Select a timed word or a segment to play the corresponding audio. Use a verbatim reference to compare recognition errors. Leave repeated words and fillers in the reference.

The live draft uses short streaming chunks. Full review uses the saved 16 kHz audio with local multilingual Whisper tiny, speech detection, beam decoding and word timestamps. Time is relative to each recording, including pauses. Reconnects start separate clips. Missing word alignment stays blank. Confidence is a model estimate, not a guarantee. Automatic mode reports the initial language. Mixed mode detects language across decoding windows and may miss short switches. English, Telugu and Hindi modes request transcription in the selected language.

The review endpoint checks submission and ownership before accessing the cache. MongoDB stores each generated review by recording and mode. Transcribe again replaces that mode’s review. Human reference text and comparison scores are not cached. The speech analysis panel continues to use the live draft. Neither error rates nor possible filler matches affect grades.

## Repeatable evaluation

Create a private JSON Lines file with one record per labeled mono PCM16 WAV at 16 kHz. Audio paths are relative to the manifest. Use en, te, hi, mixed or auto. For example,

    {"language":"en","audio":"clip.wav","reference":"A queue is a first in first out data structure."}

From the checkout in PowerShell, run

    & "$env:LOCALAPPDATA\AjnaLocal\venv\Scripts\python.exe" -B tools/benchmark_asr.py manifest.jsonl

Results group by language and divide total edits by total reference units. WER uses normalized words. CER uses Unicode grapheme clusters after removing whitespace between words. Case and punctuation are normalized, including apostrophes inside words. Insertions can produce rates over 100%. The benchmark prints aggregate numbers, not transcript text.

## Local evidence and limits

One synthesized English sentence produced 3 edits across 10 reference words (30% WER) and 6 edits across 37 reference characters (16.22% CER). All nine recognized words included timings and confidence. Adding two seconds of leading silence moved the first word by 1.99 seconds. These results are a smoke test only. Telugu, Hindi and mixed-script scoring and language controls have automated coverage. Their speech accuracy still needs labeled audio. Browser playback and seeking need an interactive check.
