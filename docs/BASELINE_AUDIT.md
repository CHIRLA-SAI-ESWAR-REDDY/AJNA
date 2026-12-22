# Historical notes before Phase 0

Do not use this file as a current status report.

# Ajna implementation plan
Baseline 5614cda · 19 December 2026 · Windows working copy. This is a source audit. No live assessment or accuracy study has been performed.

## Latest checkpoint after plan approval

20 December 2026. Session Dossiers now displays saved evidence and checks session IDs before display and export. Evidence and event reads return 503 on storage failure. Refresh closes stale capture panels. Nine handler tests and six Node tests passed. Run node --test frontend/tests/*.test.js from root. Real API, database, Electron and device checks remain pending.


This section takes precedence over earlier baseline and checkpoint entries. The workspace copy is the implementation target until the original checkout becomes writable. The update bundle is cumulative against 5614cda.

- AJNA-004. Sessions receive the creator's account ID on insert. Evaluators list only their own sessions. A shared request dependency restricts individual sessions, reports, review data, evidence and telemetry. Admins can see legacy records lacking an owner. No existing record is reassigned. Ownership is checked again for ticket issuance and socket connection, which require an active record. Session stop closes the local stream. Only one backend worker is supported. Reassignment and remote candidate invitations remain undecided.
- AJNA-006. In the evaluator Session Dossiers tab, create and start a session, choose Set up live capture, then explicitly start local camera and microphone with consent. Closing the panel stops devices. Stop the session separately. The older preview dashboard is separate. The capture panel receives face counts, audio RMS and transcripts. It uses the audio worklet at 16 kHz and JPEG frames at 5 fps, only sends after acknowledgement, and requests fresh tickets on bounded retries. Hardware errors end capture without simulated input. This is local capture on the evaluator device, not a remote candidate session.
- Verification. From root run python -B -m unittest discover -s backend/tests -p test_handlers.py and node --test frontend/tests/capture.test.js. Eight Python checks and four Node tests passed with doubles. Node tests cover packet layout, handshake, throttling, reconnect, denial and cleanup. No live media was used. HTTP tests could not load FastAPI. The bundled pnpm could not register project symlinks. JSX build and Mongo persistence remain unverified.
- Next gate. Run backend/tests/test_api.py with dependencies and a disposable database. Verify a second evaluator sees no records belonging to the first, including exports, and check that stopping disconnects a real socket. Run frontend build and test device denial and real capture under Electron. Verify that persisted evidence and reports match consented recordings before interpreting any metric. No automatic deployment.

## 1. Executive summary
Ajna aims to help candidates practise communication, evaluators review interviews and proctoring events, and administrators calibrate the engine. The React screens and Python evaluation pipeline exist separately. The release gate is an authenticated recording that yields traceable observations, persisted evidence and a reloadable mode-specific report.

## 2. Project overview
README defines interview, exam and multilingual communication modes. Keep the existing binary stream and HTTP paths. Treat model output as observations for human review. Candidate self-registration and staff-only review are conservative assumptions pending an assignment policy. No live media, production writes, external inference or deployment in this audit.

## 3. Technology stack
Versions below are declared ranges, not proof of installed dependencies. FastAPI serves REST and sockets, Motor accesses Mongo, Zustand holds browser state, Electron wraps Vite. See appendix for manifests.

## 4. Repository structure
- run_* scripts launch local processes. .env.example documents a subset of settings. models/README.md describes assets.
- backend/src/eval_engine/main.py wires lifespan, CORS and routers. api/routes delegates to repositories and evaluation. database owns Mongo connectivity, indexes and seed logic. models supplies Pydantic contracts.
- core contains perception, fusion, evidence, LLM and auth. events handles publication. utils contains temporal, calibration and metric helpers.
- frontend/src/App.jsx selects views. components contains cockpits, instruments and review panels. stores holds authentication and session state. public includes the audio processor.
- electron/main.js loads the development URL with context isolation and Node integration disabled. preload.js bridges desktop features.

## 5. Current system architecture
```mermaid
flowchart TD
 A[AuthPortal] --> B[authStore]
 B --> C[FastAPI auth]
 C --> D[User repository]
 D --> E[MongoDB]
 F[Review panels] --> G[Sessions API]
 G --> E
 H[Stream client] -. "missing cockpit connection" .-> I[WebSocket]
 I --> J[Perception and fusion]
 J --> K[Evidence and telemetry]
 K --> E
 E --> L[Report lookup after repair]
```
The binary header is a type byte, eight-byte timestamp and four-byte payload length in network order. StreamSession routes packets. Session state and tickets are process-local. A successful health check cannot prove persistence or inference.

## 6. Feature inventory at baseline
Feature|Frontend|Backend|Database|Integration|Tests at baseline|Status|Priority
---|---|---|---|---|---|---|---
Sign in / register|AuthPortal + authStore|auth|users|wrong signup argument order|none found|partial|P0
Refresh / profile / ticket|authStore|auth|users + memory|no automatic refresh confirmed|none found|partial|P1
Session create / list / start / stop|cockpits|sessions|sessions|no lifecycle fetch found|none found|partial|P1
Camera / microphone|useMediaCapture|websocket|transient|no cockpit stream connect found|none found|partial|P1
Face tracking / gaze / pose / expression|PerceptionSurface|vision|telemetry|live path unverified|none found|partial|P1
VAD / speaker / acoustics|AudioInstrument|audio|telemetry|live path unverified|none found|partial|P1
ASR / disfluencies / rate|ASRStream|speech|transient|model required|none found|partial|P1
Semantics / grammar / vocabulary / concepts|AnswerIntelligencePanel|nlp|transient|question wiring unverified|none found|partial|P1
Temporal smoothing / probability|FusionRadar|fusion|audit_telemetry|calibration unverified|none found|partial|P1
Events / evidence|EvidenceFeed|evidence|evidence_logs|persistence unverified|none found|partial|P1
Notes / rubric|drawer + modal|sessions|sessions|direct fetch|none found|partial|P1
Interview / proctoring / communication|ReportModal|reports + evaluation|sessions|synthetic lookup|none found|partial|P0
LLM explanations|report|llm|none confirmed|no lifespan engine confirmed|none found|partial|P2
Admin config / stats / telemetry|AdminCockpit|admin|multiple|no admin fetch found|none found|partial|P0
Desktop launch|TitleBar|electron|none|dev URL only reviewed|none found|partial|P2

## 7. Completed implementations
Source evidence only. App.jsx renders three role views. authStore.js posts credentials and caches returned tokens. main.py mounts five routers. database/collections.py declares indexes. websocket.py decodes packet headers and schedules telemetry writes. Code inspection establishes these components exist. Runtime and model performance remain unverified.

## 8. Partial implementations
Sign-in returns a user to App. Role navigation can bypass the portal at baseline. Candidate and evaluator media controls do not call the stream service in the inspected source. Notes and rubric components call REST directly and need bearer headers. Report selection dispatches by session.config.mode but baseline lookup fabricates an active session. Admin screens lack a corresponding REST client.

## 9. Missing implementations
Confirmed gaps against README include a demonstrated capture-to-report loop for all modes and comparative multilingual validation. No tracked test suite or migration history found. Staff provisioning, session assignment and retention policy require decisions. Distributed processing is optional.

## 10. Bugs and technical debt
Critical access issues are detailed below. High severity issues include wrong registration parameters, missing backend dependencies and lost report context. Memory fallbacks can diverge from Mongo. Session IDs key a single live connection, so simultaneous users may interfere. Review unbounded telemetry tasks under load. Large JSX components mix display with local state. Check keyboard focus, screen reader labels, empty results and failed writes before release.

## 11. API and integration inventory at baseline
Inventory generated from Python decorators and signatures. AuthPortal consumes login/register. authStore requests tickets. Review panels consume notes/rubric. Other consumers need integration verification. Login/register/refresh are public credential exchanges. Me and ticket require access tokens. Target staff routes require evaluator or admin, governance requires admin. WS requires a session ticket or legacy access token.

Verb and path|Handler inputs|Declared response or handler
---|---|---
GET /api/admin/config||EngineCalibrationConfig
POST /api/admin/config|config: EngineCalibrationConfig|EngineCalibrationConfig
GET /api/admin/system-stats||get_system_stats
GET /api/admin/telemetry|limit: int=100|get_recent_telemetry
GET /api/admin/evidence|limit: int=100, severity: Optional[str]=None|get_recent_evidence
GET /api/admin/sessions|limit: int=50|list_admin_sessions
POST /api/auth/login|credentials: LoginRequest|TokenResponse
POST /api/auth/register|payload: RegisterRequest|TokenResponse
POST /api/auth/refresh|payload: RefreshTokenRequest|TokenResponse
GET /api/auth/me|current_user: User=Depends(get_current_user)|UserResponse
POST /api/auth/ws-ticket|payload: WSTicketRequest, current_user: User=Depends(get_current_user)|WSTicketResponse
GET /api/sessions/{session_id}/report|session_id: str, request: Request|generate_session_report
POST /api/sessions|config: SessionConfig|Session
GET /api/sessions||list[Session]
GET /api/sessions/{session_id}|session_id: str|Session
POST /api/sessions/{session_id}/start|session_id: str|start_session
POST /api/sessions/{session_id}/stop|session_id: str|stop_session
GET /api/sessions/{session_id}/events|session_id: str|get_events
GET /api/sessions/{session_id}/evidence|session_id: str|get_evidence
GET /api/sessions/{session_id}/telemetry|session_id: str, limit: int=500|get_telemetry
POST /api/sessions/{session_id}/notes|session_id: str, payload: dict|add_session_note
GET /api/sessions/{session_id}/notes|session_id: str|get_session_notes
POST /api/sessions/{session_id}/rubric|session_id: str, payload: dict|save_session_rubric
GET /api/sessions/{session_id}/rubric|session_id: str|get_session_rubric
WEBSOCKET /ws/{session_id}|websocket: WebSocket, session_id: str, ticket: str or None=None, token: str or None=None|websocket_endpoint

## 12. Database architecture
users has unique email and id, plus role. sessions has unique id, sparse session_id, status and descending created_at. Session embeds config, evidence, observations, metadata and timestamps. Notes and rubric use direct collection updates. evidence_logs links by session_id with evidence_id, severity and compound time indexes. audit_telemetry indexes epoch_ms and session/time. No foreign key enforcement. Inspect legacy partial upserts and back up before any migration.

## 13. Security assessment
P0 baseline risks include unrestricted staff signup, automatic demo accounts, unguarded staff APIs, anonymous socket identity and credential-bearing connection logs. Revoke old signing material and review existing seeded records separately. Browser token storage, legacy query tokens, assignment authorization and data retention remain risks. No dependency vulnerability scan completed.

## 14. Environment and configuration
From backend use Python 3.11+ and python -m pip install -e ".[dev]" then python -m uvicorn eval_engine.main:app --host 127.0.0.1 --port 8000. Start Mongo first. From frontend run npm ci then npm run dev. Validate HOST and PORT against launcher arguments because example names differ. Never commit local settings.

Template names: BACKEND_HOST, BACKEND_PORT, DEBUG, GEMINI_API_KEY, LLM_MODEL, WHISPER_MODEL, VISION_FPS, AUDIO_SAMPLE_RATE
Settings: APP_NAME, DEBUG, HOST, PORT, CORS_ORIGINS, VISION_FPS, AUDIO_SAMPLE_RATE, AUDIO_CHUNK_MS, ASR_CHUNK_SECONDS, TEMPORAL_WINDOW_SECONDS, WHISPER_MODEL, LLM_MODEL, MAX_SESSION_DURATION, JWT_SECRET_KEY, JWT_ALGORITHM, JWT_ACCESS_TOKEN_EXPIRE_MINUTES, JWT_REFRESH_TOKEN_EXPIRE_DAYS, WS_TICKET_EXPIRE_SECONDS, MONGODB_URI, MONGODB_DB_NAME
## 15. Target architecture
Keep FastAPI and React. Centralize role checks at routers. Bind authenticated media to an assigned session, persist normalized observations and load the same record for review. Surface missing data and outages explicitly.
```mermaid
flowchart TD
 A[Signed in user] --> B{Authorized role and assignment}
 B -->|No| C[Reject]
 B -->|Yes| D[Session lifecycle]
 D --> E[Ticket and capture]
 E --> F[Evidence and observations]
 F --> G[Persisted session]
 G --> H[Human review and report]
```

## 16. Implementation roadmap
Phase|Objective and deliverable|Prerequisite and risk|Gate and validation
---|---|---|---
A|Repair access, contracts and packaging|Clean baseline. Existing demos lose access|Run python -B -m unittest discover -s backend/tests -p test_handlers.py and check API denials
B|Connect sessions and review|A plus provisioned staff and assignment policy. Cross-session exposure|Run python -m pytest backend/tests and exercise two identities
C|Verify media and modes|B plus models and consented fixtures. Missing signals|Compare persisted evidence to each fixture after restart
D|Desktop and deployment|C plus dependency tools. Packaging drift|npm run lint, npm run build, npm run desktop and health smoke

## 17. Detailed task backlog
Task / phase|Source and priority|Needs|Files and deliverable|Acceptance and test|Status
---|---|---|---|---|---
AJNA-001 A|auth and admin routes P0|baseline|auth, main, config, App, AuthPortal and stores. Restrict public roles and guard staff routes|Reject public staff signup, candidate staff access and anonymous sockets. Check active staff|DONE
AJNA-002 A|reports.py P0|baseline|sessions and reports. Read persisted session|Unknown returns 404, outage 503 without fallback, saved mode preserved|DONE
AJNA-003 A|import audit P0|baseline|pyproject. Declare runtime packages|Clean install and import main|BLOCKED
AJNA-004 B|session model P0|001|session model, repositories, routes. Define assignment and provision staff|Two evaluators cannot access unrelated sessions in REST or WS|IN_PROGRESS
AJNA-005 B|cockpit review P1|004|App, stores, AdminCockpit and review panels. Connect lifecycle, calibration and review|Create, start, save, reload, stop, recover failed writes|IN_PROGRESS
AJNA-006 C|README media P1|005|capture hook, websocket, fusion and repositories. Connect streams and bound queues|Reconnect with fresh ticket, preserve evidence order, release tracks|IN_PROGRESS
AJNA-007 C|README modes P1|006|evaluation, llm, ReportModal. Verify real observations and explanations|Three mode fixtures, missing audio, multiple languages and restart|TODO
AJNA-008 D|desktop P2|007|electron, launchers and CI. Validate packaged launch|Build, lint, dependency review, accessibility and rollback rehearsal|TODO

## 18. Testing strategy
Unit test role policy and report lookup. Integrate FastAPI with a disposable Mongo database. Exercise rejected, expired, inactive and repeated ticket cases. Use two browser profiles for assignment tests. Compare recorded packet timestamps and event IDs to the rendered report. Run device denial, offline and reconnect cases. Avoid live candidate data.

## 19. Deployment and production readiness
Release blocked. Bind locally until TLS, origin restrictions, credential rotation and a provisioned administrator are in place. Monitor /health separately from Mongo readiness, event backlog and inference latency. Back up and restore a disposable database before rollout. Retain a known working build and configuration. Roll back binaries in isolation without restoring insecure public access.

## 20. Risks, blockers and open questions
Original checkout outside writable roots. No npm in PATH or installed frontend modules in original. Missing Python runtime dependencies. No staff assignment or approved bootstrap policy provided. Which staff can review each candidate? Which retention interval applies to evidence? No production data changes authorized.

## 21. Progress tracker
The feature matrix records baseline coverage. Task rows are the phase tracker. DONE means source changed and VERIFIED requires passing its full gate. No release signoff.

## 22. Implementation continuation instructions
Read this file, check git status and diff against 5614cda, preserve user changes, and inspect the latest checkpoint below. Run phase A tests before selecting the first unmet dependency. Record commands and failures here. Never deploy automatically.

## Checkpoint after implementation
The sections above describe initial findings. This checkpoint supersedes the baseline where changes are listed.

|Phase|Change|Verification and remaining work|
|---|---|---|
|A / AJNA-001|Candidate-only public signup, fixed client argument order, staff route dependencies, no startup seeds, restricted origins, random signing fallback, active staff sockets, duplicate stream guard, removed connection URL logs|Isolated denial tests and static guard check passed. Run test_api.py with actual FastAPI. Audit old accounts separately.|
|A / AJNA-002|Report lookup awaits session repository, unknown IDs fail, start and stop no longer claim success on missing IDs. Session create and list require storage. Events expose evidence records pending a dedicated event model.|Lookup and transition tests passed with doubles. Exercise each evaluator with Mongo and real observations.|
|A / AJNA-003|Runtime and optional model dependencies declared|FastAPI unavailable. pip dry run found no installable distribution here. npm absent. No clean install, JSX compile, lint, CVE scan or application launch.|
|B / AJNA-004|Local staff creation command supplied|Still blocked on assignment rules. The earlier shared staff list has been replaced by owner filtering. Use isolated nonproduction data only.|
|B / AJNA-005|Admin and evaluator tab navigation restored. SessionDossiers loads records, creates modes, starts and stops records, opens saved notes and rubric, exports review JSON. Draft ratings export separately. Hardcoded rubric comparisons and false write success removed.|Review persistence tested only with doubles. Admin calibration UI, stale session handling, UI error flows and exports still need live verification.|
|C / AJNA-006 and 007|Preview warning replaces hardcoded DB and engine readiness. Existing cockpit sample signals are not evidence.|No live stream integration verified. Session Dossiers changes records only. Do not rely on preview scores, generated reports or model claims.|
|D / AJNA-008|No deployment changes|No production or model service accessed.|

### Contract changes
RegisterRequest defaults to candidate. Explicit staff requests return 403. Use a staff bearer token for sessions and reports and an admin token for governance. Ticket issuance also requires staff. Legacy WS access tokens remain supported, but use tickets to avoid URLs containing long-lived tokens. Disabled users are rejected. The ticket store is process-local. The old reconnect client needs fresh tickets on retries. Never expose the service publicly until these controls and per-session ownership are tested.

Notes accept nonblank text up to 10000 characters, timestamp in seconds and optional tags. Rubric requires numeric integrity, technical, communication and versatility in 0–100 plus one recommendation from Strong Hire, Hire, Neutral or Decline. Feedback is optional. Saved comparisons are empty until grounded in actual data. Invalid input returns 422, missing review target 404 and failed storage 503. Neither review endpoint upserts a partial session. The existing events endpoint now returns evidence under events. Confirm the intended event schema before external use.

### Reproduction and next action
1. From the repository root run python -B -m unittest discover -s backend/tests -p test_handlers.py. Seven passes in this workspace. Handler tests compile selected function bodies without decorators and supply doubles. They do not exercise real dependency injection. Python compilation and node --check for plain JS passed.
2. In backend install the project with dev extras as above. For inference add the models extra. Supply MONGODB_URI, MONGODB_DB_NAME and a private JWT_SECRET_KEY via process environment. Without a configured key tokens expire on process restart and cannot be shared by workers. Keep one worker. Existing demo records are not deleted. Review them and rotate signing material before any shared use.
3. Against a disposable database run python -m eval_engine.provision_staff evaluator or use admin as the role. This creates a new identity and indexes, so do not run against a live database. No users were provisioned during this audit. Run python -m pytest tests from backend. Start the API and frontend, verify /health and authenticate separately as candidate and staff.
4. In Session Dossiers create an interview, start it, save a note and a complete rubric, refresh, reopen, export and stop. Verify the same record in Mongo after restart. Repeat with a database outage and verify failure visibility. Repeat for communication and proctoring. Check admin access separately. Complete AJNA-004 before sharing any sessions. Then connect the actual media controls and eliminate remaining static cockpit signals. Verify with consented fixtures.

### Declared dependency inventory

Backend 0.1.0 requires Python >=3.11. fastapi>=0.115.0, uvicorn[standard]>=0.30.0, pydantic>=2.9.0, pydantic-settings>=2.5.0, python-multipart>=0.0.9, websockets>=12.0, numpy>=1.26.0, opencv-python-headless>=4.10.0, PyJWT>=2.8,<3, bcrypt>=4, motor>=3.6,<4, pymongo>=4.9,<5, scipy, scikit-learn, email-validator

models: librosa, mediapipe, faster-whisper, sentence-transformers, torch

dev: pytest>=8.0, pytest-asyncio>=0.24.0, httpx>=0.27.0

frontend 0.0.0 · @tailwindcss/vite ^4.3.5, framer-motion ^14.14.0, lucide-react ^1.75.0, react ^19.2.8, react-dom ^19.2.8, reconnecting-websocket ^4.4.0, tailwindcss ^4.3.5, zustand ^5.0.15, @types/react ^19.2.18, @types/react-dom ^19.2.7, @vitejs/plugin-react ^6.1.1, concurrently ^10.0.7, cross-env ^10.1.0, electron ^45.3.4, oxlint ^1.81.0, vite ^8.3.0, wait-on ^9.5.1

electron 1.0.0 ·
