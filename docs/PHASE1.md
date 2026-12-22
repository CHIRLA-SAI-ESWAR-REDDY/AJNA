# Phase 1 | Interface redesign

The phase-1-ui branch includes the Phase 0 checkpoint. The bundled web directory is built from the updated React source. Use START.cmd to serve it. The test data used for layout review is excluded.

## What changed

- Ajna home explains local capture and private practice. Sign in with the existing account. Only candidate accounts can be created from the registration screen. Account help does not issue a password reset.
- Navigation follows the authenticated role. A restored login is checked against the backend. The Guide and Account views include instructions, privacy information and a theme switch.
- Evaluators can create sessions, search the latest 50 records, filter by status and open the live capture dialog. Device buttons precede the prompt and camera preview. The elapsed display measures time in streaming state. Use the report for stored audio duration.
- Finish requires confirmation. Open Reports for completed records. Review evidence, save timestamped notes, enter a four-part rubric and export the loaded report as JSON.
- Administrators can access live collection totals, sessions and reports. Candidates can edit a question, run a timer, take temporary notes and optionally preview the local camera. Sample speech and generated practice results have been removed from the candidate workflow.
- Visual changes include an original landing illustration, common form and dialog styles, light and dark themes, visible focus states, native keyboard-accessible dialogs and narrow layouts.

## Verification and limits

The Vite production build passed, along with 11 Node tests and four React rendering tests. The core launcher diagnostic found the API schema, detector, web assets and MongoDB executable. The landing and sign-in views were opened in a browser. Phone-width role views used isolated fixtures. Capture setup opened, without activating any devices. The preview process was then stopped by automatic approval review after unexpected Visual Studio telemetry. Further checks used offline tests. Browser sign-in against live services, keyboard and assistive technology coverage, device capture, database writes and an end-to-end retest of this revision remain open.

Later phases cover recovery, profile editing, assignments, publication, real candidate interviews, exams and the advanced ML pipeline. The proctoring workspace monitors local observations only. No exam delivery or automated grades are implied.
