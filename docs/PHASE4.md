# Phase 4 — Assigned live interviews

Use START.cmd from the Phase 4 checkout and open http://localhost:5173. Use separate browser profiles for the two accounts or sign out between steps.

1. As evaluator, open Assessments → New assessment. Choose Live interview, set 30–600 seconds per question, enter a registered candidate email, questions and deadline, then assign.
2. As candidate, open the invitation and start. Select Check camera and microphone. Speak until the level moves, verify framing, read the recording notice and consent. The preview is local.
3. Start recording. The server reveals the question after connecting. Speak while streaming. Stop and save, then wait for confirmation. Additional recordings remain attached to the same question. The original timer continues across reconnections. At timeout, recording stops. Select Next question or Submit interview to finalize. A closed browser does not automatically submit.
4. As evaluator, refresh Assessments and open the submission. Load each audio clip, check any available transcript against the recording, review camera counts and publish your score and feedback. The candidate can reopen the published result.

## Data and limits

This is an asynchronous recorded interview. There is no live evaluator video call. The browser sends JPEG frames and mono 16 kHz PCM audio. Frames are analyzed and discarded. Counts alone do not establish misconduct. Local Whisper transcription depends on cached models. Assessments use human scores.

Audio and metadata are stored in local MongoDB, including interrupted attempts. There is no automatic retention purge. Use consented test recordings on a trusted machine. The assigned evaluator and administrators can load submitted recordings. Audio is checkpointed about once a second. Abrupt process loss may lose the last unsaved portion. Unconfirmed runs may appear as interrupted. Use one backend worker because connection locks and single-use tickets are in memory.

## Verification

The FastAPI integration suite uses temporary MongoDB, authenticated WebSockets, generated JPEG frames and known PCM samples. It checks ticket ownership, consent, question visibility, reconnection timing, playback bytes and access restrictions. For the optional offline Whisper test set AJNA_TEST_SPEECH to a short mono 16-bit 16 kHz WAV containing “first in first out”. The test requires a cached local model. Physical devices and interactive browser permissions require a separate walkthrough.
