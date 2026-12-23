# Phase 15 administration

## Account and model controls

Use Accounts to create candidates and evaluators, change their roles, deactivate or reactivate them and issue recovery codes. Access changes revoke current sessions. Activity shows the latest 100 recorded events including optional coaching consent changes and policy revisions. Event logging for API actions is best effort.

Use System overview to select a locally installed Ollama model with its tag, disable coaching or set a retention period of 1 to 3650 days. Blank disables retention. Saving changes persists them in MongoDB and checks the policy revision. Initial defaults use AJNA_LLM_MODEL or qwen2.5:3b. The config endpoint replaces the old in-memory calibration fields. Whisper, vision and fusion settings remain outside this control. Model availability is checked at request time. Coaching requires candidate permission. Manual review remains available.

## Offline maintenance

Stop Ajna writers and leave MongoDB running. Run from the repository root with the backend virtual environment and the same MONGODB_URI and MONGODB_DB_NAME as the app. Only trusted local operators with database access should run these commands. The CLI uses database credentials independently of browser login.

Backups contain password hashes, personal data and recordings. They are compressed, unencrypted BSON archives. Use an access-restricted encrypted volume outside the repository, keep backups private and retire them according to your retention policy. Use a new file for each backup. The example assumes the destination folder already exists.

~~~powershell
python tools/maintenance.py backup "D:\ProtectedBackups\ajna-01.zip"
python tools/maintenance.py restore "D:\ProtectedBackups\ajna-01.zip" ajna_restore_check01
python tools/maintenance.py preview
~~~

Restore only trusted archives. Restore checks archive integrity and document counts, requires a new database and strips login and recovery state. The app recreates its standard indexes at startup. Custom indexes, server users, model files and environment configuration are outside the backup. Inspect the restored data before changing MONGODB_DB_NAME. Test login and a known report after restarting. To roll back, stop Ajna and restore the previous database setting. An interrupted restore can leave a partial database. Use a fresh target for a retry.

## Deletion scope

Preview lists eligible assignment IDs and publication times. Eligibility starts after the configured period since publication or the latest score correction, whichever is later. No scheduled deletion runs. To permanently remove one reviewed ID, run the following only after verifying the database, record and retention obligations.

~~~powershell
python tools/maintenance.py purge ASSIGNMENT_ID --confirm DATABASE_NAME/ASSIGNMENT_ID
~~~

This removes one assignment, its linked audio chunks, transcript and audio reviews and question analyses. Account identities, independent evaluator sessions, question banks, audit records and backup files remain. The operation is sequential, not transactional. If interrupted, check the audit log and rerun for the same ID while writers remain stopped. Do not restore previously deleted records without reviewing retention obligations.

Tests use temporary MongoDB and synthetic data. A live operator recovery rehearsal and interactive browser verification remain pending.
