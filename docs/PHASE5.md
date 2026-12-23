# Phase 5 — Camera review

Use Assessments → Live interview. In the preview, consent to camera processing and recording. A separate checkbox enables an optional appearance comparison. Open the submitted interview and expand Camera timeline for each recording. Existing recordings without camera summaries still work.

## Offline setup

Run `python -B start.py --check` to see the available detector. The default OpenCV path detects frontal faces, estimates eye centers and tilt when a suitable pair is visible, and monitors lighting, low detail and changes in the number and position of face detections.

For additional landmarks, install the backend vision extra into Ajna's Python environment if MediaPipe is missing. Obtain the [Face Landmarker bundle from Google's model page](https://ai.google.dev/edge/mediapipe/solutions/vision/face_landmarker#models). Save it as `%LOCALAPPDATA%\AjnaLocal\face_landmarker.task` or set AJNA_FACE_MODEL to its full path. Restart Ajna after checking the model loads. No models are downloaded during capture.

## Interpretation

Signals are estimates. A single frontal detection and a usable model are required for full pose. Horizontal iris position is a fraction across the eye, not a calibrated point of gaze. Closed eyes, small eyes and disagreement between eyes suppress that measurement. Lighting, background and camera framing affect the results. Only one observation is shown at a time, with image quality taking priority. Intervals must last one second and are capped at 100 per recording. Track counts describe detection intervals, never unique people.

The appearance option compares eye-aligned texture to the first usable frame in the same recording. The reference stays in memory and resets on reconnect. No image, template or matching score is stored. This cannot verify identity. There is no automatic penalty or misconduct decision. Audio storage follows Phase 4.

## Acceptance evidence

Tests use a local sample photograph, repeated and side-by-side images, generated lighting patterns, mesh geometry fixtures and authenticated WebSocket uploads against isolated MongoDB. Physical webcam conditions and real MediaPipe model inference remain unverified.
