# Phase 0 | 22 December 2026

## Reconciliation

The original checkout and GitHub master both resolved to 0231c3665ed278015daf435c05cf03a59ea098ff. The working checkout contained an untracked empty npm lockfile in backend. It was left untouched. The backend is Python and now ignores this file. The checkpoint is a direct descendant of the new repository. It imports the committed release changes without copying logs, working-tree prototypes, credentials, models or the previous Git remote. The original D drive checkout is outside the writable workspace. No GitHub branch was published.

## What currently executes

- The React entry opens ShowcaseLanding and then AuthPortal. Workspace selection depends on account role. The administrator overview uses database counts. Configuration is process-local and does not establish that each model applies a setting.
- SessionDossiers uses staff-scoped session APIs, liveCapture, packet framing and the audio worklet. Local evaluator capture goes through a ticketed WebSocket. This flow cannot receive an assigned candidate response.
- The active stream uses OpenCV face counts, sample counts, optional Whisper and optional MiniLM. The report aggregates saved observations, notes and rubric values. Whole-answer similarity skips pending captures and unsupported input lengths. It does not grade correctness.
- CandidateCockpit still includes a sample speech bank. The workspace labels it as practice. No assignment, candidate submission or result publication was added during this phase. The standalone HTML and demo launcher are outside the release.
- The separate evaluation processors, advanced vision and acoustic pipelines, experimental fusion, timeline panels and LLM engine should not be claimed as integrated based on their filenames. Seeded parameters and a constant trend in fusion require replacement or validation in phase 9. The unused LLM generator previously emitted fixed conclusions and invented evidence identifiers. It now reports unavailable.
- The legacy Electron entry and preload are separate from the browser launcher and unverified. The public audio worklet is loaded by URL. The staff provisioning module is called as a command.

## Verification scope

- 24 backend tests and 7 frontend tests passed with the existing Python environment and Node. Tests include database failure, no stale session fallback, login outage, model-unavailable behavior and mocked stream controls. These do not measure ML accuracy.
- Offline npm ci installed 121 packages from cached, integrity-checked content with lifecycle scripts disabled. Electron binary installation and a fresh production rebuild remain unverified. The web directory is the previous release snapshot.
- The existing Python environment passed pip check. The core diagnostic verified API schema, detector file, web references and Mongo executable. Database availability requires an actual service launch. The old unconditional health response is gone. The API now fails startup when storage initialization fails and returns 503 for a failed health ping.
- Automatic approval review rejected clean Python setup and the optional model diagnostic after unexpected Visual Studio telemetry. No model result or clean startup is claimed. A previously blocked PyTorch DLL remains unresolved. The launcher splits the model check from core readiness and does not change Windows controls.
- tools/inventory.py indexes backend Python and frontend source JS, JSX and CSS. The generated inventory has 113 entries. 62 had a static import path and 51 did not. This is a triage aid. It cannot establish runtime execution. Check it after edits with python tools/inventory.py --check.

## Remaining gate

Apply the checkpoint to the primary checkout, validate an isolated installation on an approved host, confirm MongoDB and both HTTP services start and stop, then recheck offline weights. Keep phase 0 open until those checks pass. No new candidate, administrator or assessment was provisioned during this audit.
