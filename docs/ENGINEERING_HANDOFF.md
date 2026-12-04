# Engineering handoff — DefencePost security milestone (4 Dec 2026)

## State

- Starting HEAD: `9cb2cc3fec0d871560bef2bb057b181e8a4f48f1`
- This milestone (oldest → newest, all on `main`):
  - `477ea55` secret redaction + `SECURITY.md` + incident runbook
  - `f999f9a` auth hardening (JWT length, bcrypt caps, logout, headers)
  - `be29e3c` API hardening (editor drafts, bounds, privacy) — pushed,
    CI quality checks green
    ([run](https://github.com/Kartik-99999/defencepost/actions/runs/47333847569))
  - `6ee3fc0` supply-chain (pins, SHA-pinned actions, CI gates, deploy bundle)
  - `04e597a` AI pipelines (validation, idempotency, Python suite, SSR covers)
  - This handoff commit (see `git log -1`): docs only on top of `04e597a`
- Mission spec: `DEFENCEPOST_MUSE_MISSION.md` (owner-held copy).

## Verified this session (local evidence)

- Node: **23/23 pass** (`cd backend && npm test`), was 10/10.
- Python: **15/15 pass** (`python -m unittest discover -s automation/tests`),
  was 0 tests.
- `npm audit`: **0 vulnerabilities**, prod and full (`omit=dev` gate + dev).
- `pip-audit` on pinned reqs: only 6 findings whose fixes are **unreleased on
  PyPI** (requests 2.33.0, urllib3 2.7.0/2.8.0 do not exist); CI ignores those
  exact IDs and still fails on anything new.
- `gitleaks detect` over full history: **no leaks** (83+ commits).
- `node scripts/check-inline-js.js`, `compileall`, YAML parse, `git diff
  --check`: all pass.
- Independent review: 6 parallel specialist agents + synthesis (all findings
  triaged; ledger in session log), plus full inline re-read by this agent.

## What changed (paths)

- Auth: `backend/utils/config-check.js` (new, JWT ≥32), `models/User.js`
  (editor default, 72B guard), `routes/auth.js` (dummy-hash login, logout,
  no-store, currentPassword bound), `scripts/provision-admin.js` (16..72B,
  email check), `server.js` (fail-closed boot, DENY/referrer/permissions).
- API: `middleware/auth.js` (`requireArticleCreator`: editors → unfeatured
  drafts only), `routes/articles.js` (ObjectId 400s, 404s, no-store,
  AI→draft on POST, published-only stats), `routes/newsletter.js`
  (non-disclosing subscribe, paginated subscribers, no-store, 30/15min write
  limits, 400/404 IDs), `utils/article-input.js` (nested bounds, coverImage
  scheme, publishedAt dates), `utils/publication.js` (escaped canonical,
  upload-cover og:image), `models/Article.js` (evidence `published` key).
- Frontend: 4 raw `img.src` assigns routed through `SafeRender.safeUrl`.
- Supply chain: pinned Python reqs (dropped unused dateutil/httplib2, added
  missing toolbelt), removed unused `@vercel/*`, minimatch override 11.0.10,
  all actions SHA-pinned, cleanup perms, concurrency everywhere, extras jobs
  install from req files, Dependabot, Azure bundle excludes (logs/backups/
  uploads/frontend metadata), CI gitleaks + pip-audit gates.
- AI: `validate_article()` (mirrors backend), untrusted-data prompt
  delimiters, evidence timestamp retention, publisher title-dedup
  (admin→public fallback), poster `posted.json` + cache idempotency.
- Docs: `SECURITY.md`, `docs/SECURITY_INCIDENT_RUNBOOK.md` (redacted).

## Known-live / externally blocked (owner actions)

1. **Azure App Service is Disabled** (platform `403 Site Disabled` HTML, not
   app JSON; deploy build+push steps pass, readiness fails). Owner: start the
   app / resolve quota in Azure Portal, then re-run deploy. Evidence: run
   `47333847863`.
2. **Rotate historic credentials** per `docs/SECURITY_INCIDENT_RUNBOOK.md`
   (Atlas URI, JWT secret, admin password in history; README password removed
   from HEAD in `477ea55` but persists in history).
3. **GitHub Actions secrets by name**: `GEMINI_API_KEY`, `ADMIN_EMAIL`,
   `ADMIN_PASSWORD`, `BACKEND_URL`, `SITE_URL`, `GOOGLE_SERVICE_ACCOUNT_JSON`,
   `GDRIVE_FOLDER_ID`, `AZURE_WEBAPP_PUBLISH_PROFILE` (+ optional NewsAPI/
   social). Scheduled AI/backup runs fail without them (pre-existing).
4. **Cloudinary unsigned preset** (`admin/index.html` upload identifiers):
   confirm preset is signed/locked or restrict it; agent could not inspect.
5. **Vercel root must be `frontend/public`** or rewrites/headers silently miss;
   confirm in dashboard. Live sitemap/indexing unverified (needs Search Console).
6. **google-generativeai is end-of-support** (emits FutureWarning); migrate to
   `google-genai` only with live-API tests + key (blocked, documented).
7. Automation still uses admin creds: provision an **editor** account and
   switch secrets to it (backend now constrains editors to drafts).

## Deliberately not done (accepted, with rationale)

- No strict CSP (pervasive inline handlers; mission forbids breaking CSP).
- No login >72B cap (would lock out legacy truncated-password users).
- No HSTS from Express (platform-terminated TLS; owner can set in Azure).
- Backup stays articles-only (no PII export to Drive); DB disaster recovery
  is provider-native (see runbook). No soft-404 rework, no view-dedup.

## Next-agent prompt

```text
DefencePost mission continues from <handoff-commit-SHA> on main (after
04e597a; mission spec DEFENCEPOST_MUSE_MISSION.md). Verified green: 23/23
node, 15/15 python, npm audit 0, gitleaks clean, CI quality green on be29e3c.
Next highest value: (1) confirm owner restarted Azure (platform 403 Site
Disabled, run 47333847863), push empty commit to retrigger deploy, verify
/api/health 200 + DB connected; (2) verify new CI gates (gitleaks, pip-audit,
python tests) green on the pushed SHA; (3) confirm secret rotation per
docs/SECURITY_INCIDENT_RUNBOOK.md; (4) migrate automation to editor creds and
run one manual daily-articles dispatch to prove draft-only end-to-end (needs
GEMINI_API_KEY); (5) attempt google-genai migration only with live tests.
Rules: small increments (test→fix→review→commit), never fabricate results,
no force-push/history rewrite, no production attacks, checkpoint + handoff
update each milestone. Blockers: Azure disabled, secrets, Cloudinary preset,
Vercel root, genai migration (see handoff doc).
```
