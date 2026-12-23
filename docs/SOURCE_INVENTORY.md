# Source inventory

Static imports from the API and React entry points include conditional imports. A path indicates possible use only. Standalone scripts, runtime loading and data flow require separate review. The signals column flags code for inspection, including legitimate uses.

| Module | Import path from entry | Review signals |
|---|---|---|
| backend/src/eval_engine/__init__.py | Found | — |
| backend/src/eval_engine/api/__init__.py | Found | — |
| backend/src/eval_engine/api/routes/__init__.py | Found | — |
| backend/src/eval_engine/api/routes/account_ops.py | Found | — |
| backend/src/eval_engine/api/routes/accounts.py | Found | — |
| backend/src/eval_engine/api/routes/admin.py | Found | — |
| backend/src/eval_engine/api/routes/assignments.py | Found | — |
| backend/src/eval_engine/api/routes/auth.py | Found | — |
| backend/src/eval_engine/api/routes/reports.py | Found | — |
| backend/src/eval_engine/api/routes/sessions.py | Found | — |
| backend/src/eval_engine/api/routes/websocket.py | Found | model |
| backend/src/eval_engine/config.py | Found | — |
| backend/src/eval_engine/core/__init__.py | Found | — |
| backend/src/eval_engine/core/audio/__init__.py | Untraced | — |
| backend/src/eval_engine/core/audio/acoustic_features.py | Untraced | fallback |
| backend/src/eval_engine/core/audio/audio_engine.py | Untraced | — |
| backend/src/eval_engine/core/audio/preprocessor.py | Untraced | — |
| backend/src/eval_engine/core/audio/speaker_analyzer.py | Untraced | sample |
| backend/src/eval_engine/core/audio/vad.py | Untraced | fallback |
| backend/src/eval_engine/core/auth/__init__.py | Found | — |
| backend/src/eval_engine/core/auth/security.py | Found | — |
| backend/src/eval_engine/core/base.py | Untraced | — |
| backend/src/eval_engine/core/evidence/__init__.py | Untraced | — |
| backend/src/eval_engine/core/evidence/event_detector.py | Untraced | — |
| backend/src/eval_engine/core/evidence/evidence_engine.py | Untraced | — |
| backend/src/eval_engine/core/fusion/__init__.py | Untraced | — |
| backend/src/eval_engine/core/fusion/kalman_smoother.py | Untraced | — |
| backend/src/eval_engine/core/fusion/multimodal_fusion.py | Untraced | random, fallback |
| backend/src/eval_engine/core/fusion/probabilistic_state.py | Untraced | fixed trend |
| backend/src/eval_engine/core/fusion/temporal_fusion.py | Untraced | — |
| backend/src/eval_engine/core/llm/__init__.py | Untraced | — |
| backend/src/eval_engine/core/llm/llm_engine.py | Untraced | — |
| backend/src/eval_engine/core/llm/prompt_builder.py | Untraced | — |
| backend/src/eval_engine/core/nlp/__init__.py | Found | — |
| backend/src/eval_engine/core/nlp/answer_evaluator.py | Found | — |
| backend/src/eval_engine/core/nlp/concept_extractor.py | Found | fallback |
| backend/src/eval_engine/core/nlp/grammar_checker.py | Found | — |
| backend/src/eval_engine/core/nlp/nlp_engine.py | Found | — |
| backend/src/eval_engine/core/nlp/question_classifier.py | Found | — |
| backend/src/eval_engine/core/nlp/semantic_analyzer.py | Found | fallback, model |
| backend/src/eval_engine/core/nlp/vocabulary_analyzer.py | Found | — |
| backend/src/eval_engine/core/speech/__init__.py | Found | — |
| backend/src/eval_engine/core/speech/asr_transcriber.py | Found | fallback, model |
| backend/src/eval_engine/core/speech/disfluency_detector.py | Found | — |
| backend/src/eval_engine/core/speech/rate_analyzer.py | Found | — |
| backend/src/eval_engine/core/speech/speech_engine.py | Found | — |
| backend/src/eval_engine/core/vision/__init__.py | Untraced | — |
| backend/src/eval_engine/core/vision/adaptive_sampler.py | Untraced | — |
| backend/src/eval_engine/core/vision/expression_dynamics.py | Untraced | — |
| backend/src/eval_engine/core/vision/face_detector.py | Untraced | sample, fallback, model |
| backend/src/eval_engine/core/vision/face_tracker.py | Untraced | — |
| backend/src/eval_engine/core/vision/gaze_estimator.py | Untraced | — |
| backend/src/eval_engine/core/vision/head_pose.py | Untraced | — |
| backend/src/eval_engine/core/vision/temporal_features.py | Untraced | — |
| backend/src/eval_engine/core/vision/vision_engine.py | Untraced | fallback |
| backend/src/eval_engine/database/__init__.py | Found | — |
| backend/src/eval_engine/database/collections.py | Found | — |
| backend/src/eval_engine/database/connection.py | Found | — |
| backend/src/eval_engine/evaluation/__init__.py | Untraced | — |
| backend/src/eval_engine/evaluation/communication.py | Untraced | — |
| backend/src/eval_engine/evaluation/interview.py | Untraced | — |
| backend/src/eval_engine/evaluation/proctoring.py | Untraced | — |
| backend/src/eval_engine/events/__init__.py | Found | — |
| backend/src/eval_engine/events/event_bus.py | Found | — |
| backend/src/eval_engine/events/event_types.py | Found | — |
| backend/src/eval_engine/main.py | Found | — |
| backend/src/eval_engine/models/__init__.py | Found | — |
| backend/src/eval_engine/models/evidence.py | Found | — |
| backend/src/eval_engine/models/observation.py | Found | — |
| backend/src/eval_engine/models/report.py | Found | — |
| backend/src/eval_engine/models/session.py | Found | — |
| backend/src/eval_engine/models/user.py | Found | — |
| backend/src/eval_engine/provision_staff.py | Untraced | — |
| backend/src/eval_engine/repositories/__init__.py | Found | — |
| backend/src/eval_engine/repositories/evidence_repo.py | Found | — |
| backend/src/eval_engine/repositories/session_repo.py | Found | — |
| backend/src/eval_engine/repositories/telemetry_repo.py | Found | — |
| backend/src/eval_engine/repositories/user_repo.py | Found | — |
| backend/src/eval_engine/utils/__init__.py | Untraced | — |
| backend/src/eval_engine/utils/calibration.py | Untraced | — |
| backend/src/eval_engine/utils/metrics.py | Untraced | — |
| backend/src/eval_engine/utils/temporal.py | Untraced | — |
| frontend/src/App.css | Found | — |
| frontend/src/App.jsx | Found | — |
| frontend/src/components/Accounts.jsx | Found | — |
| frontend/src/components/AdminCockpit.jsx | Found | — |
| frontend/src/components/AjnaAmbientBackground.jsx | Untraced | — |
| frontend/src/components/AnswerIntelligencePanel.jsx | Untraced | — |
| frontend/src/components/ASRStream.jsx | Untraced | — |
| frontend/src/components/Assignments.jsx | Found | — |
| frontend/src/components/AudioInstrument.jsx | Untraced | — |
| frontend/src/components/AuthPortal.jsx | Found | — |
| frontend/src/components/CandidateCockpit.jsx | Found | — |
| frontend/src/components/CommandBar.jsx | Untraced | — |
| frontend/src/components/CommandPalette.jsx | Untraced | — |
| frontend/src/components/EngineStatusIndicator.jsx | Untraced | — |
| frontend/src/components/EvaluatorCockpit.jsx | Untraced | — |
| frontend/src/components/EvaluatorNotesDrawer.jsx | Untraced | — |
| frontend/src/components/EvaluatorRubricModal.jsx | Untraced | — |
| frontend/src/components/EvidenceFeed.jsx | Untraced | — |
| frontend/src/components/FusionRadar.jsx | Untraced | — |
| frontend/src/components/modes.js | Found | — |
| frontend/src/components/PerceptionSurface.jsx | Untraced | sample |
| frontend/src/components/ReportModal.jsx | Untraced | — |
| frontend/src/components/SessionDossiers.jsx | Found | — |
| frontend/src/components/SessionReview.jsx | Found | — |
| frontend/src/components/ShowcaseLanding.jsx | Found | — |
| frontend/src/components/StateEstimationInstrument.jsx | Untraced | — |
| frontend/src/components/TemporalTimeline.jsx | Untraced | — |
| frontend/src/components/TitleBar.jsx | Found | — |
| frontend/src/components/WorkspaceHeader.jsx | Untraced | preview |
| frontend/src/hooks/useMediaCapture.js | Untraced | sample, fallback |
| frontend/src/index.css | Found | — |
| frontend/src/main.jsx | Found | — |
| frontend/src/services/evidence.js | Found | — |
| frontend/src/services/liveCapture.js | Found | — |
| frontend/src/services/packet.js | Found | — |
| frontend/src/services/websocket.js | Untraced | — |
| frontend/src/services/workspace.js | Found | — |
| frontend/src/stores/authStore.js | Found | — |
| frontend/src/stores/sessionStore.js | Untraced | — |
