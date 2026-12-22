# Phase 2 — Accounts and sessions

Stop Ajna and run `python -B start.py --create-admin` from the repository root. Enter a new staff email and password privately. Restart using START.cmd. The launcher generates a fresh signing key at startup, so sign in again after restarting.

* Candidates can register. All three roles can edit their name and change their password under Account.
* Administrators use Users to provision evaluators or candidates, change roles, disable accounts and restore access. Administrators cannot modify other administrators through these controls.
* Verify the person independently before issuing a recovery code. Share it privately. The recipient uses Forgot password with their email, code and a new password. Codes expire after 15 minutes and can only be used once. Issuing a new code replaces the previous one. There is no email delivery or administrator reset endpoint.
* Activity shows up to 100 recent account events. Recording is best effort. It excludes passwords, tokens and codes.
* Each account has one active login. Sign-in replaces an earlier session. Refresh tokens rotate. Sign-out, password changes and access changes invalidate the session. Streams require a one-time ticket and recheck the session during incoming traffic. Browser tokens remain in local storage. Use this build on a trusted local machine.

## Verification

27 Python tests passed, including FastAPI requests with real signed tokens and bcrypt against in-memory collection doubles. 13 Node tests and 5 server-rendered UI tests passed. Production assets were rebuilt and the launcher import and asset check passed.

Before closing the live acceptance gate, use separate browser profiles for an administrator, evaluator and candidate against MongoDB. Verify login replacement, denial of access to another evaluator's session, deactivation during capture, and recovery followed by reuse rejection. Confirm the events persist after restarting. Assigned interviews and feedback publication belong to Phase 3.
