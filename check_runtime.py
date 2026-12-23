"""Offline diagnostics. No device access or database writes."""
import sys
import re
from pathlib import Path

root = Path(__file__).resolve().parent
sys.path.insert(0, str(root / "backend/src"))

def check():
    from eval_engine.main import app
    import cv2, uvicorn, pymongo
    if "/health" not in app.openapi()["paths"]: raise RuntimeError("Missing health endpoint")
    if cv2.CascadeClassifier(cv2.data.haarcascades + "haarcascade_frontalface_default.xml").empty():
        raise RuntimeError("OpenCV face detector unavailable")
    from eval_engine.core.vision.live import load_mesh
    mesh = load_mesh()
    if mesh is None:
        print("Vision: OpenCV only. Full pose and iris tracking need MediaPipe and face_landmarker.task.")
    else:
        mesh.close()
        print("Vision: MediaPipe Face Landmarker loaded offline.")
    import os
    from importlib.util import find_spec
    from eval_engine.core.audio.recording import intervals
    import numpy as np
    detector, _ = intervals(np.zeros(16000, dtype=np.float32))
    print("Audio activity detector:", detector)
    print("openSMILE:", "installed" if find_spec("opensmile") else "unavailable")
    config = os.environ.get("AJNA_DIARIZATION_CONFIG")
    print("Speaker model:", "configured (not tested)" if config and Path(config).is_file()
          and find_spec("pyannote") else "unavailable")
    web = root / "web"
    assets = re.findall(r'(?:href|src)="([^"]+)"', (web/"index.html").read_text(encoding="utf8"))
    if not any(path.endswith(".js") for path in assets):
        raise RuntimeError("Missing frontend entry script")
    for asset in assets + ["audio-processor.js"]:
        if not asset.startswith("data:") and not (web / asset.lstrip("./")).is_file():
            raise RuntimeError("Missing frontend file " + asset)
    print("API import, OpenCV detector and frontend assets passed.")
    if "--models" not in sys.argv:
        print("Optional speech and similarity models were not tested. Use --check-models.")
        return
    from eval_engine.core.speech.asr_transcriber import ASRTranscriber
    from eval_engine.core.nlp.semantic_analyzer import SemanticAnalyzer
    failures = []
    for name, factory in [("Whisper", ASRTranscriber), ("MiniLM", SemanticAnalyzer)]:
        try:
            if factory().model is None:
                raise RuntimeError("model unavailable")
            print(name, "loaded offline")
        except Exception as exc:
            failures.append(name)
            print(name, type(exc).__name__, file=sys.stderr)
    if failures:
        raise SystemExit("Unavailable models: " + ", ".join(failures))

if __name__ == "__main__":
    check()
