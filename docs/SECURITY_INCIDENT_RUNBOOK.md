# DefencePost security incident runbook (credential exposure)

Redacted: this file names paths, commits, and secret *types* only. It never
contains secret values. Treat every previously exposed value as compromised;
never try exposed credentials.

## Known exposures

1. `backend/.env.example` at commit `05eb276` (initial commit) contained a
   MongoDB Atlas connection URI with embedded credentials, a static JWT
   secret string, and an administrator password. Commit `f0414bf` replaced
   these with a localhost URI, placeholder, and empty values, but the values
   persist in git history.
2. `automation/articles/README.md` line 48 contained the administrator
   password in plaintext at HEAD through 4 December 2026. The value has been
   replaced with a placeholder; the value persists in git history.

Verified clean (4 December 2026): gitleaks scan of all 83 commits reported no
leaks; filename-only history scan found no `mongodb+srv://`, Google API key,
private-key, `ghp_`, Slack, Anthropic, or AWS-key patterns; no `.env` file was
ever tracked. Gitleaks did not flag the README password (low-entropy pattern),
which is why manual history review remains required.

## Rotation sequence (owner actions, in order)

1. **Database**: create a new MongoDB Atlas user/password (or rotate the
   affected user), restrict network access to the hosting provider, and
   revoke the old credentials. Scan Atlas access logs for unknown IPs.
2. **JWT**: generate a new random secret of at least 32 characters and set it
   as `JWT_SECRET` in Azure App Settings. All existing sessions invalidate
   immediately (fail-closed boot check refuses the old placeholder).
3. **Administrator**: change the admin password via the API change-password
   route (this revokes all tokens via `tokenVersion`), or provision a fresh
   administrator and remove the old account.
4. **GitHub Actions secrets**: update `ADMIN_PASSWORD` (and any re-used
   values) in repository Settings → Secrets. Secret *names* required by the
   workflows: `GEMINI_API_KEY`, `ADMIN_EMAIL`, `ADMIN_PASSWORD`,
   `BACKEND_URL`, `SITE_URL`, `GOOGLE_SERVICE_ACCOUNT_JSON`,
   `GDRIVE_FOLDER_ID`, `AZURE_WEBAPP_PUBLISH_PROFILE`, plus optional
   `NEWSAPI_KEY` and social credentials. Set only what is needed.
5. **Azure**: confirm App Settings hold the new `MONGODB_URI` and
   `JWT_SECRET`; restart and verify `/api/health` returns 200 with database
   connected.
6. **Access audit**: review MongoDB, Azure, and GitHub audit logs for access
   between initial exposure and rotation.
7. **History remediation** (coordinate before acting): rewriting published
   history requires owner approval, invalidates forks/clones, and needs a
   coordinated force-push window. Prefer rotation (steps 1–4) as the primary
   containment; treat history rewrite as optional hardening afterward.

## Guardrails added

- `SECURITY.md` reporting channel (no invented contact).
- `.gitignore` now also ignores `.env.production` and `.env.staging`.
- CI runs a gitleaks diff gate on every push/PR (see `.github/workflows/ci.yml`;
  landing in this milestone).
- `backend/server.js` refuses to boot with the placeholder JWT secret; a
  minimum secret length lands in this milestone.
