# Phase 3 — Written assessments

Run START.cmd from this branch. Use separate browser profiles for the two roles or sign out between steps. Tabs in the same profile share one login.

1. Register a candidate and note the account email. Sign out.
2. As an evaluator, open Assessments and choose New assessment. Enter a title, one or more registered candidate email addresses, one question per line and a future deadline. Leave opening time empty for immediate access.
3. As a candidate, open Assessments and select Open, then Start assessment. Save a draft, leave and reopen it. Complete every answer and select Submit answers. Submission is final.
4. As the evaluator, refresh Assessments and open the submission. Enter a score from 0 to 100 and feedback. Save a private draft or choose Publish feedback. Publication is final.
5. As the candidate, refresh Assessments and open the result. Each candidate sees only their own answers and published review.

Invitations are in-app only. One assessment can invite up to 30 active candidates and contain up to 20 questions. Each candidate gets an independent attempt in MongoDB. Drafts save on request. The API checks ownership, version, state and submission window. Administrators can review across evaluators. Deadlines use server time and display in the browser's local time zone.

The integration suite starts an isolated temporary MongoDB process and exercises real logins through FastAPI TestClient. It covers two candidates completing one assessment, a second evaluator, an administrator, draft privacy, stale writes, invalid recipients, schedule enforcement and final publication. Frontend checks render components separately. An interactive browser walkthrough remains pending.

This phase covers typed answers and human scoring. Audio/video capture in existing evaluator sessions remains separate. Assigned live streaming belongs to Phase 4.
