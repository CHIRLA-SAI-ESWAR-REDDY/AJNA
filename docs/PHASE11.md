# Phase 11 — Interview completion and human review

Use separate browser profiles for the candidate and evaluator. Start Ajna with START.cmd.

1. As evaluator, assign a live interview with at least two questions.
2. As candidate, check devices, consent, start recording and stop to save. Use the progress bar to track completed questions. Each question can include several clips. Advancing is final. The last confirmation submits the interview. After time expires, use the finalization control to submit available evidence.
3. As evaluator, open the submission. The overview groups clips by question, including interrupted recordings. Select a question to inspect its evidence. Run audio analysis, full transcription and private answer review as needed, then refresh the overview. Coverage counts reflect saved results. The overview does not start optional models or generate a score.
4. Enter candidate-visible ratings and comments under each question. If no closed clip includes audio activity, camera frames and saved audio, only Insufficient evidence is available. This indicates a capture limitation. It does not grade the answer automatically.
5. Add the overall score and feedback. Save a draft to return later. Publication requires a rating and comment for every question. The evaluator chooses the overall score independently. Publishing locks the result.
6. As candidate, reopen the assessment. Review the overall and per-question feedback and download the JSON report. Earlier publications without item ratings still display overall results. The report excludes clips, private notes, reference answers and model outputs.

The overview and report use the existing assignment identity and access rules. Tests exercise a two-question interview with reconnects, incomplete draft, publication, role isolation and report retrieval using temporary MongoDB and generated audio/video packets. Browser permissions, physical devices and the file download interaction still need manual verification.
