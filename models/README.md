# AJNA offline model setup for Windows

The Windows launcher uses offline inference. The ZIP includes the OpenCV Zoo expression model only. Other weights are installed separately.
Run these commands from the extracted Ajna folder. Package installation requires access to a Python package index.

1. Run `python -B start.py --install-models` to install speech, NLP, vision and acoustic dependencies.
2. Cache Systran/faster-whisper-tiny and sentence-transformers/all-MiniLM-L6-v2 in the current user's Hugging Face cache. The multilingual tiny model is needed for Telugu and Hindi. An English-only tiny.en cache is insufficient for those languages.
3. Obtain the MediaPipe Face Landmarker task bundle from Google's official MediaPipe model distribution. Put the file at %USERPROFILE%\AppData\Local\AjnaLocal\face_landmarker.task or set AJNA_FACE_MODEL to its absolute path. Without a usable bundle the app uses OpenCV with reduced tracking.
4. For optional speaker diarization run python -B start.py --install-speaker and set AJNA_DIARIZATION_CONFIG to an approved local pyannote pipeline configuration with all referenced weights available offline. Follow the provider's access and licensing requirements.
5. Run python -B start.py --check and python -B start.py --check-models. Restart the app after changing packages or model paths. Test with a new recording. Package availability alone does not verify speaker separation or accuracy.
