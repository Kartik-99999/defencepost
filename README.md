# DefencePost.live

Unified monorepo for **DefencePost.live** — independent Indian defence journalism platform, backend API, and daily automation pipelines.

🌐 **Live:** [www.defencepost.live](https://www.defencepost.live)

---

## Repository Structure

```text
defencepost/
├── frontend/
│   ├── README.md                  # Static frontend overview & SEO details
│   └── public/                    # Static site deployed on Vercel (Root Directory: frontend/public)
│       ├── index.html             # Reader SPA shell
│       ├── admin/index.html       # Admin publishing panel
│       ├── vercel.json            # /article/* & /category/* rewrites
│       └── ...
├── backend/                       # Express + MongoDB REST API (Azure Web App: defencepost-api)
│   ├── server.js
│   ├── models/
│   ├── routes/
│   ├── middleware/
│   └── .env.example
├── automation/
│   ├── articles/                  # Daily AI article generator & cleanup utility
│   ├── search-indexer/            # Google Search Console auto-indexer
│   └── extras/                    # Telegram/X auto-poster, Google Drive backup & News sitemap
└── .github/workflows/
    ├── main.yml                   # Deploy backend to Azure (on backend/** changes or manual)
    ├── daily-articles.yml         # 6:00 AM IST — Daily AI article generation
    ├── cleanup-articles.yml       # Manual — Low-value / duplicate article cleanup
    ├── search-indexer.yml         # 7:00 AM IST — Google Indexing API submission
    └── daily-automations.yml      # 2:00 AM / 7:00 AM / 7:30 AM IST — Backup, social, sitemap
```

*(Previously maintained across `defencepost`, `defence_post`, `defencepost-automation`, `defencepost-search_automation`, and `defencepost-extras` — all commit histories are preserved under their respective directories.)*

---

## Deployment

- **Frontend (Vercel):** Connect this repository with **Root Directory** set to `frontend/public`. See [`frontend/README.md`](./frontend/README.md).
- **Backend (Azure Web App):** `.github/workflows/main.yml` packages `./backend` and deploys to `defencepost-api` whenever `backend/**` changes on `main` (or via manual dispatch).

---

## GitHub Actions Secrets

Configure these under **Settings → Secrets and variables → Actions**:

| Secret | Used By |
|--------|---------|
| `AZURE_WEBAPP_PUBLISH_PROFILE` | `main.yml` (Azure backend deploy) |
| `BACKEND_URL` | All automation workflows (e.g. `https://defencepost-api.azurewebsites.net/api`) |
| `SITE_URL` | `search-indexer.yml`, `daily-automations.yml` (e.g. `https://www.defencepost.live`) |
| `GEMINI_API_KEY` | `daily-articles.yml` |
| `NEWSAPI_KEY` | `daily-articles.yml` (optional) |
| `ADMIN_EMAIL` | `daily-articles.yml`, `cleanup-articles.yml` |
| `ADMIN_PASSWORD` | `daily-articles.yml`, `cleanup-articles.yml` |
| `GOOGLE_SERVICE_ACCOUNT_JSON` | `search-indexer.yml`, `daily-automations.yml` (backup) |
| `GDRIVE_FOLDER_ID` | `daily-automations.yml` (backup) |
| `TELEGRAM_BOT_TOKEN`, `TELEGRAM_CHANNEL_ID` | `daily-automations.yml` (optional social poster) |
| `TWITTER_API_KEY`, `TWITTER_API_SECRET`, `TWITTER_ACCESS_TOKEN`, `TWITTER_ACCESS_TOKEN_SECRET` | `daily-automations.yml` (optional social poster) |
| `NETLIFY_TOKEN`, `NETLIFY_SITE_ID` | `daily-automations.yml` (optional sitemap upload) |

---

## Local Development

### Backend
```bash
cd backend
cp .env.example .env
npm install
npm start
```

### Frontend
```bash
cd frontend/public
npx serve .   # or: python3 -m http.server 3000
```

### Automations
See the individual READMEs inside [`automation/articles/`](./automation/articles/README.md), [`automation/search-indexer/`](./automation/search-indexer/README.md), and [`automation/extras/`](./automation/extras/README.md).

## Security and operational notes

- Rotate any previously committed credentials in the actual database, hosting and GitHub secret settings; deleting a value from a file does not remove it from Git history. Never commit real credentials.
- Provision an administrator offline: set `MONGODB_URI`, `ADMIN_EMAIL` and a strong `ADMIN_PASSWORD` in a private environment, then run `cd backend && npm run provision-admin`. The public setup route is disabled. Administrative routes require the admin role.
- AI-generated articles are saved as drafts; review the evidence, image license and content before publishing through the admin panel.
- The old Google Indexing API workflow is disabled at the script entrypoint because it does not support ordinary news URLs. Use Search Console sitemaps instead. Sitemap generation is separate from deployment; configure Vercel-compatible publication before treating a generated artifact as live.
- Run the security helper regression tests from the repository checkout: `cd backend && npm test`.

### Deployment and operations (updated)

- Public article routes and XML sitemaps are served by Azure through Vercel rewrites. The article HTML includes canonical metadata, structured data and an escaped text representation before client-side hydration. Verify the live URLs after both deployments complete.
- `npm test` runs regression tests. CI also checks JavaScript and Python syntax. Azure deployment runs tests before packaging frontend assets alongside the API.
- Administrator sessions expire after two hours; password changes revoke existing tokens. Legacy tokens are rejected, so sign in again.
- Backups export full articles, including drafts, through an authenticated endpoint. Set ADMIN_EMAIL, ADMIN_PASSWORD, GOOGLE_SERVICE_ACCOUNT_JSON and GDRIVE_FOLDER_ID; this is a content backup, not a complete MongoDB snapshot.
- AI drafts retain original source references, not independently verified claims. Images must be reviewed and licensed manually. Do not publish before fact-checking.
- Live sitemap checks replace the unsupported Indexing API. Submit sitemap URLs via Search Console; a successful check does not guarantee indexing.

- The backend and reader sanitize article HTML at separate boundaries; new article writes reject oversized or non-string content. Production dependency audit blocks moderate or higher known vulnerabilities.
