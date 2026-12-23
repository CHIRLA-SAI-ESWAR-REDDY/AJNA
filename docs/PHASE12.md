# Phase 12 timed exams

1. As evaluator, open Assessments, New assessment, Timed exam. Add a descriptive prompt with blank choices and a multiple-choice prompt with 2 to 8 distinct choices and a key. Select both questions. Each invitation snapshots the selected questions from your private bank.
2. Invite two registered candidate emails. Choose one minute and a deadline at least five minutes away.
3. As the first candidate, start, answer both questions and submit early. As the second, save one answer, wait for Saved, switch tabs and return, then close the browser. Reopen after expiry.
4. As evaluator, check both submissions, the saved partial answer, choice count and timeline. Dismiss a visibility event with a reason, reload and confirm it persists. Set the human score and publish. Verify each candidate sees only their own result.

## Behavior and limits

The earlier of the scheduled deadline and attempt duration wins. The server checks expiry every five seconds and when opening or listing assignments. Only started exams auto-submit. Disconnected or unsaved edits cannot be recovered. Save conflicts require reopening the attempt.

Visibility events are best effort, capped at 200 per attempt and private to staff. They do not prove misconduct. Camera, gaze, identity and audio monitoring are not connected to this exam flow.

Automated coverage includes FastAPI with temporary MongoDB, simulated deadline expiry, answer key isolation, dismissal and publication, plus React rendering and invitation serialization. The two-account browser walkthrough above remains manual.
