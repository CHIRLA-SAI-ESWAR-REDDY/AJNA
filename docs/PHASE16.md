# Phase 16 validation evidence

Base commit e2be0cb. Validation remains open.

## Observed results

- Frontend tests passed (14 service checks and 23 screen checks). Vite production build passed.
- Four standard-library inventory checks passed with generated WAV files. Python syntax checks and the browser workflow JavaScript syntax check passed.
- Local Whisper tiny ran against a previously used English regression clip. Word error rate was 30.00%, character error rate 16.22%, and all nine recognized words had timestamps. This sample cannot establish general accuracy or subgroup differences.
- Automatic approval review blocked the complete backend run and a separate browser and concurrency run due to unexpected outbound Visual Studio telemetry. No pass or latency claim is recorded for those runs. Investigate the telemetry before attempting integration validation again.

## Integration coverage awaiting execution

The opt-in browser test requires a fresh frontend production build and AJNA_TEST_CHROME set to a Chrome executable. It launches a temporary headless profile, serves the build on loopback with its API origin redirected to the fixture, and forwards requests through FastAPI TestClient to temporary MongoDB. The API creates a written invitation. The browser handles candidate sign-in, submission, evaluator publication and candidate report retrieval. It accepts confirmations automatically. This does not exercise physical devices, production networking, exports or manual accessibility.

The concurrency check schedules 80 authenticated reads across eight workers, checks access by two candidates and two evaluators, and races eight writes against one revision. Exactly one save must succeed. It injects a MongoDB reconnect exception and verifies a generic 503 response, recovery of the saved draft and subsequent submission. It measures in-process read latency only. Sustained traffic, real network outages and service restarts remain separate release checks.

## Held-out speech evaluation

Use a private JSONL inventory outside Git. Each row needs split (train or test), a stable pseudonymous speaker ID in speaker, and audio pointing to a consented 16 kHz mono PCM16 WAV. Test rows also need consent set to true, reference text and language (en, te, hi, mixed or auto). Run tools/benchmark_asr.py with the inventory path and --held-out using the backend Python environment.

The validator rejects duplicate PCM content, overlap between supplied train and test speakers, missing splits and absent test consent. It cannot verify the provenance of foundation model training data. Results aggregate word and character errors by requested language and report distinct speaker counts. No suitable held-out inventory was identified. Obtain representative consented clips before comparing languages. Independent vision, acoustic and fusion validation and broader subgroup review remain open.
