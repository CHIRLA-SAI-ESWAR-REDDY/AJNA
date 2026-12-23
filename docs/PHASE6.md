# Phase 6 — Audio review

Launch Ajna and open a submitted live interview as the assigned evaluator or an administrator. Under each recorded answer select **Analyze audio**. Select a gap to play from half a second before it. **Recalculate** replaces the cached measurements after a model or configuration change.

The API verifies assignment access before reading the cache or recording. It checks chunk sequence and sample count, then analyzes the same mono 16 kHz PCM as playback in a worker thread. MongoDB stores derived measurements in audio_reviews per recording. It does not store a second copy of the audio. Written answers and unsubmitted interviews have no audio review. Each reconnect is a separate clip. Disconnected time is not counted as silence.

## Interpretation

- Silero detects speech regions. If unavailable, the energy fallback labels sound activity only. Internal gaps of 250 ms or more count as pauses. Leading and trailing quiet are excluded from pauses. The first 100 gap links are displayed. Inactive RMS includes all inactive sound and is not an isolated noise measurement.
- RMS is reported in dBFS. Digital silence has no finite dB level. Clipping is the fraction of samples at full scale. The frequency analysis uses 50 ms windows, autocorrelation and a 26-band mel filter bank. MFCC values are the 13 mean log-mel cepstral coefficients including coefficient zero.
- Pitch and harmonics-to-noise ratio are estimates over periodic frames. Jitter and shimmer estimate local cycle-to-cycle differences in period and peak-to-peak amplitude using rising zero crossings. At least three qualifying frames are required. Music and other periodic signals can affect all four measures. These are descriptive estimates, not clinical measurements.
- Transcript rate is words per elapsed recorded minute for clips of at least three seconds. Immediate repeated words and possible English fillers are text matches. Missing transcripts do not imply zero disfluencies. Multilingual recognition validation belongs to Phase 7.
- Voice measurements do not determine grades, identity or integrity. Listen to the recording before interpreting an observation.

## Optional capabilities

Run `python -B start.py --check` for local availability. The backend acoustics extra supplies openSMILE for eGeMAPSv02 functionals. The diarization extra requires a compatible, trusted offline pyannote pipeline and local weights. Set AJNA_DIARIZATION_CONFIG to the local pipeline configuration file before startup. Both optional paths require at least one second of audio. Recalculate after enabling them. Speaker labels are local anonymous clusters. Simultaneous intervals of distinct clusters are counted once. Only the first 100 speaker turns are listed.

## Verification scope

Controlled checks cover 100, 200 and 335 Hz tones, alternating periods and amplitudes, seeded noise, clipped samples, silence, overlapping time intervals and synthetic English speech separated by a pause. MongoDB integration checks playback, analysis, cached results, recalculation and role isolation. Frontend checks render the review controls. The optional openSMILE and speaker pipelines have not run on this machine. The browser seek interaction and live microphone conditions still need a walkthrough.
