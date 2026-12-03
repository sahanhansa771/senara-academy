# SENARA Academy v4 — Teacher Workspace

## Teacher flow
1. **Secret entry**: tap the SENARA logo 5 times (or open `…/#teacher`). A "ගුරු" tab appears; after sign-out it hides again.
2. **Create account**: name, email, password (10+ chars) and the **teacher invite code** (`TEACHER_SECRET`). If `TEACHER_SECRET` is not set, sign-up is open.
3. **Dashboard** — *My lessons*: switch each lesson **Free / 🔒 Paid**, select several and bulk-change, preview, edit, delete. *Upload*: choose Free or Paid per lesson. *Workspace*: teacher name, workspace name, subjects, password, **unlock code**.

## How "Paid" works (no payment gateway)
Paid lessons are hidden from students (no video link, no summary). The student pays the teacher directly, the teacher shares their **unlock code**, the student enters it in *Lessons → Unlock Code*. Regenerating the code locks everyone out again. Pro (Rs. 490) is separate and does not unlock teachers' paid lessons.

## Environment variables (Render)
`ADMIN_SECRET`, `TEACHER_TOKEN_SECRET`, `TEACHER_SECRET` (invite code), `PAY_INSTRUCTIONS`, `PRO_PRICE_LKR`, plus the existing `DATABASE_URL`, `GEMINI_API_KEY`, `TELEGRAM_*`. The old hard-coded default secrets are gone: without `ADMIN_SECRET` admin/bot endpoints are disabled.

## Notes
- Direct video upload is limited to **20 MB** (Telegram only lets the site stream back ≤ 20 MB). Use YouTube *Unlisted* links for long classes. A shared unlisted link can be passed on by a student who already unlocked it.
- Migration runs automatically; existing data is kept. Old quiz "streaks" (which were quiz counters) are reset once.
- `static/index.html` is the only frontend (the stale root `index.html` was removed).
