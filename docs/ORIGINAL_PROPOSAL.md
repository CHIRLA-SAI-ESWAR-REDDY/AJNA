# Historical proposal · requirements only

These are the original targets. Follow the root README for setup and the tracker for verification.

# Multimodal Human Evaluation Engine

A real-time, probabilistic, temporal, multimodal, evidence-linked human evaluation engine combining Computer Vision, Advanced Audio Processing, Speech Processing, NLP, Temporal Modeling, Probabilistic Fusion, a Dedicated LLM Layer, and a Professional Interface.

## Capabilities

### 1. AI-Assisted Interview Evaluation
Evaluate observable interview performance using computer vision, audio analysis, speech processing, NLP, technical-answer analysis, temporal analysis, multimodal fusion, and LLM-based explanation.

### 2. Online Examination Proctoring
Real-time observable-event monitoring including face presence, multiple faces, identity consistency, head orientation, gaze indicators, frame departure, audio anomalies, and suspicious-event timelines.

### 3. General Human Communication Evaluation
Evaluate observable communication characteristics across native language, English, and other supported languages with comparative analysis.

## Architecture

```
                ┌───────────────────────────────┐
                │     PROFESSIONAL INTERFACE     │
                └───────────────┬───────────────┘
                                │
      ┌─────────────────────────┼─────────────────────────┐
      │                         │                         │
      ▼                         ▼                         ▼
 COMPUTER VISION           AUDIO ENGINE              SPEECH/NLP
      │                         │                         │
      └─────────────────────────┼─────────────────────────┘
                                ▼
                     TEMPORAL FUSION ENGINE
                                │
                                ▼
                  PROBABILISTIC STATE ENGINE
                                │
                                ▼
                   MULTIMODAL FUSION ENGINE
                                │
                                ▼
                    EVIDENCE / EVENT ENGINE
                                │
                                ▼
                     DEDICATED PROJECT LLM
                                │
         ┌──────────────────────┼──────────────────────┐
         ▼                      ▼                      ▼
    INTERVIEW              PROCTORING            HUMAN
    EVALUATION              ANALYSIS            EVALUATION
```

## Tech Stack

| Layer | Technology |
|-------|-----------|
| **Backend** | Python, FastAPI, WebSocket |
| **Computer Vision** | MediaPipe Tasks API (478 landmarks, 52 blendshapes) |
| **Audio Processing** | openSMILE (eGeMAPSv02), Silero VAD, pyannote-audio |
| **ASR** | faster-whisper (large-v3-turbo) |
| **NLP** | BAAI/bge-base-en-v1.5, spaCy, Transformers |
| **Fusion** | HMM (hmmlearn), Kalman (filterpy), PyTorch cross-modal attention |
| **LLM** | Google Gemini API (structured evidence-based reasoning) |
| **Frontend** | React, Vite, Vanilla CSS (glassmorphism), Zustand |
