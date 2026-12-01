# DefencePost.in — Extra Automations

Three powerful automations for DefencePost.live:

## 1. Social Media Auto-Poster
Posts every new article automatically to Telegram and Twitter/X

## 2. Article Backup to Google Drive
Daily backup of ALL articles — never lose your content

## 3. Google News Sitemap Generator
Generates Google News-optimised sitemap for Publisher Centre approval

---

## Daily Schedule

| Time (IST) | Task |
|------------|------|
| 6:00 AM    | Article Generator (separate repo) |
| 7:00 AM    | Social Media Auto-Poster |
| 7:30 AM    | Google News Sitemap Generator |
| 2:00 AM    | Article Backup to Google Drive |

---

## Setup

### Telegram Setup (5 minutes — FREE)

1. Open Telegram → search `@BotFather`
2. Send `/newbot`
3. Name: `DefencePost Bot`
4. Username: `DefencePostBot`
5. Copy the **Bot Token** (looks like `123456:ABCdef...`)
6. Create a Telegram Channel named `DefencePost`
7. Add your bot as **Administrator** to the channel
8. Get Channel ID:
   - Go to `web.telegram.org`
   - Open your channel
   - The URL shows the ID: `t.me/DefencePostIN` → use `@DefencePostIN`

### Twitter/X Setup (optional — costs $100/month for API)
Skip this if you don't have a paid X Developer account.
Telegram alone is sufficient for traffic!

### Google Drive Backup Setup

Same service account as Google Search Console indexer!
Just add a new secret:
- `GDRIVE_FOLDER_ID` — Create a folder in Google Drive, copy the ID from URL

### Netlify Setup for Sitemap Auto-Deploy

1. Go to **app.netlify.com** → User Settings → Applications
2. Click **New access token**
3. Name: `DefencePost Automation`
4. Copy the token

---

## GitHub Secrets Needed

| Secret | Required For | Value |
|--------|-------------|-------|
| `BACKEND_URL` | All | `https://defencepost-backend-4attn.onrender.com/api` |
| `SITE_URL` | All | `https://defencepost.live` |
| `TELEGRAM_BOT_TOKEN` | Social Poster | From @BotFather |
| `TELEGRAM_CHANNEL_ID` | Social Poster | `@YourChannelName` |
| `TWITTER_API_KEY` | Social Poster | X Developer (paid) |
| `TWITTER_API_SECRET` | Social Poster | X Developer (paid) |
| `TWITTER_ACCESS_TOKEN` | Social Poster | X Developer (paid) |
| `TWITTER_ACCESS_TOKEN_SECRET` | Social Poster | X Developer (paid) |
| `GOOGLE_SERVICE_ACCOUNT_JSON` | Backup | From Google Cloud |
| `GDRIVE_FOLDER_ID` | Backup | From Google Drive URL |
| `NETLIFY_TOKEN` | Sitemap | From Netlify settings |
| `NETLIFY_SITE_ID` | Sitemap | From Netlify site settings |

---

## Files

```
defencepost-extras/
├── social_poster.py             ← Posts to Telegram + Twitter
├── backup.py                    ← Backs up to Google Drive
├── google_news.py               ← Generates Google News sitemap
├── requirements.txt             ← Dependencies
└── .github/
    └── workflows/
        └── automations.yml     ← GitHub Actions schedule
```
