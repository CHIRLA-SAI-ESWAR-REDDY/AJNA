# Ajna release candidate | 24 December 2026

## Run on Windows

Extract the whole package to a writable location. Use Python 3.11 x64 and MongoDB Community Server. Open START.cmd. On first launch the Python environment needs package access. A local evaluator is created interactively if none exists. Existing installations use the existing AjnaLocal database. Keep the console open and visit http://localhost:5173. The API health endpoint at http://127.0.0.1:8000/health should return database ok. Stop with Ctrl+C. Node is only required to rebuild the interface.

## Demonstration

1. In a private browser window register a candidate. Use a separate browser profile for the evaluator.
2. From Assessments choose New assessment. Create a timed exam, save questions to the bank and select them. Invite the registered email and give enough time for device permissions.
3. Open the invitation as the candidate. Start the exam, then choose Allow and start monitoring. Check the preview and signal updates. The timer continues during device setup. Stopping is allowed. Tab visibility can still be recorded. Submit answers.
4. As evaluator refresh the list and open the submission. Check media coverage and the timeline. Review or dismiss observations with reasons. Publish the result. Reopen Reports as the candidate.
5. For a live interview, create a separate live assignment. Complete device checks and record each answer. In review, run audio analysis and a full transcript for each clip before building its combined timeline and publishing. Published observations are frozen at publication. No full transcript, private guide or raw recording is added to that summary.
6. AI coaching requires candidate permission. Sharing recording summaries is a separate opt-in. Use a locally installed Ollama model with the configured tag. The default is qwen2.5:3b. Review every suggestion. Withdrawing blocks future requests. Already viewed information cannot be recalled.
7. For a communication assessment, use the same four prompts on repeat attempts. Select the corresponding transcript language and run audio analysis. Compare pace, active time, internal gaps, distinct words and possible fillers within a language. Pronunciation requires a human listener.

## Data flow and limits

The browser sends framed JPEG and PCM packets over a ticketed WebSocket. Exam monitoring retains coverage, sustained events and measurements in the assignment, without raw recordings. Events use server time, a 1.5 second confirmation interval and a shared limit of 200 timeline entries. Sound level and clipping are signal checks. They do not identify voices. Coverage can be incomplete when devices stop, frames are lost or a tab is suspended. Monitoring is optional and cannot enforce exam integrity.

Live interviews separately retain audio chunks and camera observations in MongoDB. The review service aligns transcript words and camera observations to two-second audio windows. A fixed two-state filter estimates activity. It brackets quiet windows between active windows. These observations are approximate. The optional AJNA_QUALITY_MODEL path accepts the experiment JSON from tools/train_fusion.py. It ranks recording quality only. No trained weights are shipped. Do not deploy synthetic parameters or claim calibrated probabilities.

Whisper tiny, MiniLM and Silero require local dependencies and weights. The cache alone does not establish inference. Full landmark tracking requires a compatible MediaPipe installation and face_landmarker.task. openSMILE and diarization are optional. Do not infer identity, intent, personality or dishonesty from these features. See PHASE15.md for maintenance. The Windows launcher uses database ajna_local on port 27027. Match both settings before any maintenance.

## Local container configuration

Docker Compose builds the core application with a separate MongoDB volume and a loopback-only Caddy proxy. Run `docker compose up -d --build` and `docker compose exec api python -m eval_engine.provision_staff evaluator`. Use https://localhost:8443 with a trusted local Caddy certificate. The browser uses same-origin HTTPS and WSS. The container has no bundled inference weights or Ollama. Use `docker compose down` to stop and retain volumes. Roll back by checking out the prior release in a separate directory and using a verified compatible backup. Never switch an older build onto unverified data.

## Validation boundary

42 selected backend tests passed, including temporary MongoDB, generated audio and camera WebSocket packets, coaching with a test double, consent, roles, reports, model loading logic and offline recovery. 39 frontend tests passed and the production UI built. Physical devices, browser workflow, real speaker benchmarks, calibrated participant data, installed Ollama generation, Docker, hosted CI and installer distribution remain unverified. The earlier Phase 16 telemetry approval issue remains unresolved. This is a local release candidate.

## Phase 17 | Expression estimates

Start a live assignment. After checking devices, the candidate can optionally share expression estimates. The setting defaults off and is bound to the recording ticket. The assigned evaluator can open the started assignment for a live reading refreshed every second. The latest sample expires after three seconds. This requires the existing single-worker capture service. Stop recording to end sharing. After submission, expand Camera timeline under each question.

The bundled OpenCV Zoo MobileFaceNet runs locally using OpenCV DNN. The adjacent NOTICE.txt identifies the unmodified weights and license. SHA-256 is verified before loading. Set AJNA_EXPRESSION_HZ between 0.2 and 5 (default 2). The detector requires one well-lit face and a usable eye pair. It aligns the color crop, normalizes RGB values, and smooths probabilities with 65% current and 35% previous weight. A prediction needs both current and smoothed probability of at least 0.60. This threshold is provisional. Samples are skipped on tracking loss or unreliable alignment.

Each recording retains counts and the latest 360 timestamped probability vectors under vision.expressions. No expression images are stored. Model labels describe visual patterns only. They cannot establish emotional state or suitability and are excluded from scoring. Validate performance on consented representative recordings before deployment.
