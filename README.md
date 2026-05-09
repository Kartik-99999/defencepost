# DefencePost.in — Google Search Console Auto-Indexer

Automatically submits every article URL to Google for indexing.
No more waiting weeks for Google to discover your articles!

## What It Does

Every day at 7 AM IST it:
1. Fetches all published articles from DefencePost backend
2. Builds full URLs: `defencepost.live/article/article-slug`
3. Submits each URL to Google Indexing API
4. Google crawls and indexes them within hours!

## Setup Guide (15 minutes)

### Step 1: Enable Google Indexing API

1. Go to **console.cloud.google.com**
2. Select your `defencepost-ai` project
3. Go to **APIs & Services → Library**
4. Search **"Web Search Indexing API"**
5. Click **Enable**

### Step 2: Create Service Account

1. Go to **APIs & Services → Credentials**
2. Click **"Create Credentials" → "Service Account"**
3. Name: `defencepost-indexer`
4. Click **Create and Continue**
5. Role: **"Owner"** (or "Editor")
6. Click **Done**

### Step 3: Download Service Account JSON Key

1. Click on the service account you just created
2. Go to **"Keys"** tab
3. Click **"Add Key" → "Create new key"**
4. Select **JSON** format
5. Click **Create** — a JSON file downloads automatically
6. Open this JSON file in a text editor
7. Copy ALL the contents

### Step 4: Add Service Account to Google Search Console

1. Go to **search.google.com/search-console**
2. Select your `defencepost.live` property
3. Go to **Settings → Users and permissions**
4. Click **"Add User"**
5. Email: paste the `client_email` from your JSON file
   (looks like: `defencepost-indexer@defencepost-ai.iam.gserviceaccount.com`)
6. Permission: **Owner**
7. Click **Add**

### Step 5: Add GitHub Secrets

Go to your repo → **Settings → Secrets → Actions → New secret**

| Secret | Value |
|--------|-------|
| `GOOGLE_SERVICE_ACCOUNT_JSON` | Paste the ENTIRE contents of the downloaded JSON file |
| `BACKEND_URL` | `https://defencepost-backend-e9fn.onrender.com/api` |
| `SITE_URL` | `https://defencepost.live` |

### Step 6: Upload files to GitHub

Upload these files to your `defencepost-automation` repo
(same repo as the article generator):
- `indexer.py`
- `.github/workflows/indexer.yml`
- Update `requirements.txt` to include google-auth

### Step 7: Test it!

Go to **Actions → DefencePost Google Search Console Auto-Indexer → Run workflow**

## Schedule

- Article generator: **6:00 AM IST**
- Indexer runs: **7:00 AM IST** (1 hour later)

So articles get written at 6 AM and indexed by Google at 7 AM!

## Limits

Google Indexing API allows **200 URL submissions per day** on free tier.
That is more than enough for DefencePost.in.

## Files

```
defencepost-indexer/
├── indexer.py                   ← Main indexing script
├── requirements.txt             ← pip dependencies
└── .github/
    └── workflows/
        └── indexer.yml          ← GitHub Actions schedule
```
