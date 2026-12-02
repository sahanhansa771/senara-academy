# SENARA Academy – Teacher Workspace update

## What's included
- Teacher account signup and login (email + password).
- Passwords stored as salted PBKDF2-HMAC-SHA256 hashes; passwords are never stored in browser local storage.
- Signed 30-day teacher sessions using bearer tokens.
- Private teacher workspace with editable teacher name, workspace name and subject list.
- Teacher-only lesson listing, lesson deletion and Free/Paid access controls.
- Paid lessons are shown as locked to students; the API refuses video streaming for locked lessons and hides their source URL from the public lesson listing.
- Responsive teacher dashboard and improved mobile form/focus styles.
- Existing student study features and existing lessons are retained. Existing lessons default to Free during migration.

## Required production environment variables
Set these in the API host (for example, Render):

- `TEACHER_TOKEN_SECRET`: a long random secret (at least 32 random bytes, preferably 64 hex characters). Keep it stable across deployments or teacher sessions will be invalidated after a restart/deploy.
- `ADMIN_SECRET`: a separate long random secret for the existing admin/bot endpoints. The old hard-coded default has been removed; admin actions are disabled until this is configured.
- `TEACHER_SECRET`: optional legacy teacher passcode for the old verification/delete endpoints. New teacher uploads and dashboard actions use teacher accounts instead.
- Existing `DATABASE_URL`, `GEMINI_API_KEY`, `TELEGRAM_BOT_TOKEN`, `TELEGRAM_STORAGE_CHANNEL_ID` settings remain as before.

## Paid access note
The Paid/Locked option currently implements access restriction inside SENARA Academy. It does **not** collect payments, verify bank transfers, or integrate a payment gateway yet. A teacher must arrange payment/access separately. Also, an external unlisted video URL can be shared by someone who already knows it; for stronger paid-content protection, store videos privately and deliver them only through authenticated streaming after payment verification.

## Deployment
1. Deploy the updated API and static frontend together.
2. Configure the environment variables above.
3. The database migration runs automatically on API startup. Existing lesson records are preserved and marked Free.
4. Open the Teacher tab, create an account, sign in, personalize the workspace, and publish a test Free lesson before enabling Paid lessons.

## Validation performed
- Python syntax compilation for `app.py` and `db.py`.
- Frontend JavaScript syntax check with Node.js.
- Local SQLite migration and teacher signup/login smoke tests.
- Lesson ownership, Free/Paid update and teacher-scoped deletion smoke tests.
