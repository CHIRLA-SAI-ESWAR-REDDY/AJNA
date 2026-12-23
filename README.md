# Ajna | Phase 1 interface

The current app supports local evaluator-led sessions. Candidate practice offers an editable question, private notes, a timer and optional local camera preview. Assessments supports written submissions and timed live interviews with saved audio, camera counts and optional local transcription. Admin counts come from MongoDB. See [implementation status](IMPLEMENTATION_PLAN.md) before describing any ML capability.

The authoritative remote is https://github.com/CHIRLA-SAI-ESWAR-REDDY/AJNA.git on master. This checkpoint is based on 0231c36 and incorporates selected changes from release 377d7d5 without importing the unrelated Git history. The separate offline interview, demo server, private data, environment, model weights and local logs are excluded.

## Run the local application on Windows

Install Python 3.11 x64 and MongoDB Community Server. The launcher locates mongod on PATH or under Program Files. From the repository root in Command Prompt run:

    python -B start.py --setup
    python -B start.py --check
    START.cmd

Setup needs package access. Reuse a working Ajna environment by starting with --check. START.cmd can create the environment automatically on first use. It starts MongoDB on 27027, FastAPI on 8000 and the built website on 5173, all bound to loopback. Existing accounts and database files under %USERPROFILE%\AppData\Local\AjnaLocal are retained. The first run prompts for an evaluator when none exists. Choose a new password and keep it private. Launch only one copy. The old run scripts now forward to this launcher including run_backend.ps1 and run_frontend.ps1.

Use http://localhost:5173 and http://127.0.0.1:8000/health. The health check must return database ok. After a restart, sign in again. Ctrl+C in the launcher stops services. Allow time for MongoDB to shut down. The launcher generates a fresh signing key on each start.

Sign in as evaluator. Open Sessions and select New session. Choose Interview, add a prompt and optional reference, then create the session. Start session opens the device dialog. Live capture reopens it. Start the microphone or camera with consent. Wait for streaming, speak, close capture, select Finish and reopen View report after refreshing. Session data includes transcripts. Use fictional test content.

## Optional ML packages

    python -B start.py --install-models
    python -B start.py --check-models

Package installation does not download model weights. For offline inference cache Systran/faster-whisper-tiny or tiny.en and sentence-transformers/all-MiniLM-L6-v2 in the current Windows user's Hugging Face cache using your approved model distribution process. The model diagnostic attempts local loading. It does not measure accuracy. If Windows blocks a DLL, keep the policy in place and obtain an approved distribution. Core checks do not require PyTorch. Missing models mean transcription or semantic comparisons may be unavailable.

## Development checks

From the root with Python 3.11 and Node 22.12+ or a compatible newer release:

    python -B tools/inventory.py --check
    "%LOCALAPPDATA%\AjnaLocal\venv\Scripts\python.exe" -B -m pytest backend -q
    cd frontend
    npm ci
    npm test
    npm run build

The launcher serves web, the Phase 11 production build. Source changes require a fresh frontend build and replacing web with the verified contents of frontend/dist. The packaged site does not need Node. With Ajna stopped, run `python -B start.py --create-admin` to create an administrator. See [Phase 11 interview review](docs/PHASE11.md), [Phase 10 local AI feedback](docs/PHASE10.md), [Phase 9 evidence timeline](docs/PHASE9.md), [Phase 8 content review](docs/PHASE8.md), [Phase 7 transcript review](docs/PHASE7.md), [Phase 6 audio review](docs/PHASE6.md), [Phase 5 camera review](docs/PHASE5.md), [Phase 4 live interviews](docs/PHASE4.md), [Phase 3 written assessments](docs/PHASE3.md), [Phase 2 accounts](docs/PHASE2.md), [Phase 1 changes](docs/PHASE1.md) and the [Phase 0 audit](docs/PHASE0.md) for test scope and unresolved environment checks.
