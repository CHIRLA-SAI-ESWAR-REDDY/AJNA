# Phase 9 — Combined evidence timeline

Open a submitted live interview as its evaluator or an administrator. Under a recording, generate a full transcript with the Phase 7 controls. Expand **Combined evidence timeline**, select the same mode and choose **Build timeline**. Select **Checks only** to narrow the list. Select a time to play the clip. Refresh after retranscription.

## Interpretation

Each reconnect has its own timeline. Two-second windows use recorded audio samples. The last window can be shorter. New camera events are counted against the received audio cursor. Buffering, packet loss and camera encoding delays can shift alignment. There is no frame-accurate sync claim. Older recordings have no camera bins. Words are assigned by their start timestamps. Unaligned text is omitted and reported. Phrase matching cannot span a window boundary.

The scalar Kalman filter smooths RMS dBFS, with process variance 9 and measurement variance 16. Silence uses a −96 dBFS display floor. A fixed two-state hidden Markov forward filter estimates audio activity, using 0.78 state persistence and emission weights based on the active fraction. Binary entropy measures uncertainty in that state only. Energy-only mode includes background sounds. Neither measure evaluates an individual.

Checks identify clipping in at least 1% of samples, a word probability below 0.5, or fewer than half of observed frames marked clear. These provisional thresholds direct human review. Missing observations do not trigger a check. Raw camera frames are not retained. Scores and publication remain independent.

## Offline research

The attention experiment predicts whether a recording interval needs a technical quality check. It does not predict hiring suitability, emotion, integrity or performance. No experimental weights are loaded by the app.

Use a separately authorized, licensed JSON Lines dataset with one independently labeled row per interval. Each row needs a pseudonymous subject, a split (train, validation or test), license reference, binary needs_review label and three features. The timeline API returns these features in order as clipped sample fraction, fraction of observed camera frames outside clear conditions and one minus mean word confidence. Use null for missing channels. Example schema with illustrative values only:

    {"subject":"sample01","split":"train","license":"synthetic fixture","needs_review":1,"features":[0.04,0.6,null]}

Keep every participant in one split. Include both labels in each split. Verify rights independently. A license field alone cannot establish permission. From the repository root run:

    & "$env:LOCALAPPDATA\AjnaLocal\venv\Scripts\python.exe" -B tools/train_fusion.py manifest.jsonl

The script fits masked softmax attention and a logistic output on training rows, retrains without each modality, and reports held-out accuracy and Brier scores. Params are emitted to stdout. Do not tune on test results.

## Verification limits

Focused tests cover second boundaries, missing channels, synthetic attention training, participant leakage rejection, real local Whisper inference, camera uploads, MongoDB, scope checks and frontend rendering. No licensed participant dataset was present. Real-world training, calibration, held-out ablations and browser playback verification remain open.
