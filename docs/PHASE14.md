# Phase 14 assessment reports

Open Assessments and choose Reports. The newest publications appear first in groups of ten. The average covers the visible page only. Candidates see their results, evaluators see their own assignments and administrators can review all publications.

Select a title to open a report. Download CSV or JSON, or choose Print / Save as PDF and select Save as PDF in the browser. Every action fetches the current authorized result. Exports include candidate email, evaluator name, question prompts, scores and published feedback. Keep downloads private. CSV repeats the overall score per question, so group by assignment before aggregating.

Staff can open Correct published score, enter a different integer from 0 to 100 and record a private reason. Confirmation publishes immediately. The original publication date and feedback stay fixed. Each correction records the previous and new scores, reviewer, time and reason. Candidates see the updated score and correction time. Reopen the result if another reviewer changed it.

## Verification

The temporary MongoDB test covers draft exclusion, role isolation, corrections, version conflicts and private fields. Frontend tests cover chart rendering, CSV escaping, print text and staff controls. Manual check pending: print a multilingual report, inspect page breaks and open the CSV and JSON downloads in a browser session.
