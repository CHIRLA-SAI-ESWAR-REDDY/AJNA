# Ajna implementation tracker

Baseline 0231c36 · 22 December 2026. Each row requires implementation, integration, an acceptance test and saved evidence before closure. Source presence alone does not count. The [original requirements](docs/ORIGINAL_PROPOSAL.md) and [historical notes](docs/BASELINE_AUDIT.md) are retained.

| Phase | Current evidence and remaining scope | Acceptance gate |
|---|---|---|
| 0 Foundation | Local checkpoint, startup checks and inventory. Installation and deployment to the primary checkout still open | Fresh install, live service health and confirmed Git state |
| 1 UI | Role-specific React UI and device dialog built. See docs/PHASE1.md. Authenticated live verification remains open | Consistent accessible landing, role navigation, forms, errors and device controls at laptop and mobile widths |
| 2 Identity | Profile, admin controls, assisted recovery, login revocation and refresh rotation implemented. See docs/PHASE2.md. Live database and multi-browser checks pending | Full role and resource isolation tests including expired tokens |
| 3 Assignments | Written assessment workflow passed with two candidates on isolated MongoDB. See docs/PHASE3.md. Browser walkthrough pending | Two accounts complete the same assigned assessment and receive published feedback |
| 4 Streaming | Assigned timed interviews, consent, reconnect, audio playback and local ASR tested through WebSockets and MongoDB. Physical device walkthrough pending. See docs/PHASE4.md | Assigned participant device checks, timed questions, reconnect, consent and durable finalization |
| 5 Vision | Assigned interviews include camera quality, eye landmarks, tilt, tracking intervals and optional appearance comparison. Full pose and iris inference await the model bundle. Identity verification remains open. See docs/PHASE5.md | Validate landmarks, pose, eye and gaze signals, tracking, lighting, obstruction, departure and consented identity checks with uncertainty |
| 6 Audio | On-demand submitted audio review, Silero VAD, pitch, energy, jitter, shimmer, HNR, MFCC, pauses and transcript estimates. Optional eGeMAPS and real diarization/overlap inference pending. See docs/PHASE6.md | Verify VAD, eGeMAPS, pitch, energy, jitter, shimmer, HNR, MFCC, pauses, noise, diarization and overlap against controlled samples |
| 7 ASR | Full-recording Whisper, word playback, confidence, multilingual phrase checks and WER/CER implemented. English smoke test passed. Labeled multilingual audio evaluation pending. See docs/PHASE7.md | Evaluate WER/CER, timing, confidence, repetitions and fillers in English, Telugu, Hindi and mixed speech |
| 8 NLP | Private submitted-answer review, MiniLM comparisons and evidence, English rule checks and human decisions implemented. Expert validation pending. See docs/PHASE8.md | Expert-checked concepts, omissions, paraphrases, contradictions, relevance, grammar, vocabulary, coherence and correctness |
| 9 Fusion | Submitted recording timeline, Kalman and HMM activity estimates integrated. Research attention and ablation code tested on synthetic fixtures only. Licensed validation pending. See docs/PHASE9.md | Licensed datasets, labels, subject-separated splits, time alignment, HMM/Kalman, trained attention, ablations and uncertainty |
| 10 LLM | Local Ollama adapter, candidate consent and cited draft review implemented. Provider mocks and outage checks only. Real generation and language quality pending. See docs/PHASE10.md | Consent, schema validation, real evidence IDs, grounded multilingual feedback, follow-ups and outage tests |
| 11 Interviews | Multi-question interview, consolidated overview, per-question feedback and published JSON report passed API integration tests. Browser walkthrough pending. See docs/PHASE11.md | Multi-question candidate interview, analysis, human review and publication |
| 12 Exams | Timed exams, reusable questions, server expiry and visibility event review implemented. Browser walkthrough and media proctoring integration pending. See docs/PHASE12.md | Question bank, scheduling, MCQs, descriptive answers, timer, autosubmit, reviewable event timeline and dismissals |
| 13 Communication | Four live tasks, transcript pace, human pronunciation review and matching history implemented. Live multilingual validation pending. See docs/PHASE13.md | Native and English tasks, reading, spontaneous speech, pronunciation validation and longitudinal comparison |
| 14 Reports | Session report and JSON | Role-specific history, charts, human overrides, publication and authorized PDF/CSV/JSON exports |
| 15 Administration | Database counts and process-local configuration | User lifecycle, effective model configuration, audit, retention, consent, deletion, backup and restore |
| 16 Validation | Component, handler, role navigation and screen rendering tests | Browser workflows, load, outage recovery, data isolation, held-out ML benchmarks and subgroup review |
| 17 Release | Local launcher and existing web build | Clean build, Docker, CI, HTTPS/WSS, Electron installer, hosting and rollback rehearsal |
| 18 Delivery | Setup notes and inventory | Verified guides, API/schema diagrams, model cards, licenses, evaluation evidence and versioned release |

Do not infer misconduct or character from camera or audio events. Record unavailable data explicitly. Human reviewers decide final outcomes.
