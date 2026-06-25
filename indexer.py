#!/usr/bin/env python3
"""
DefencePost.in — Google Search Console Auto-Indexer
Automatically submits every new article URL to Google for indexing
Runs after article generation OR on its own schedule
"""

from __future__ import annotations

import os
import sys
import json
import logging
import requests
import time
from datetime import datetime, timezone, timedelta

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s | %(levelname)s | %(message)s',
    handlers=[logging.StreamHandler(sys.stdout)]
)
log = logging.getLogger(__name__)

# ── CONFIG ─────────────────────────────────────────────────────
def _clean_url(value, default):
    """Return the env value if set & non-empty, else the default; strip trailing '/'.

    IMPORTANT: os.environ.get('X', default) returns '' (not the default) when a
    GitHub Actions secret is referenced but not set in the repo. That empty
    string shadows the default and breaks URL building, so fall back explicitly
    on empty values with `or`.
    """
    url = (value or '').strip().rstrip('/')
    return url or default.rstrip('/')

BACKEND_URL      = _clean_url(os.environ.get('BACKEND_URL'), 'https://defencepost-backend-e9fn.onrender.com/api')
SITE_URL         = _clean_url(os.environ.get('SITE_URL'), 'https://defencepost.live')
GOOGLE_API_KEY   = os.environ.get('GOOGLE_INDEXING_API_KEY', '')
GOOGLE_KEY_JSON  = os.environ.get('GOOGLE_SERVICE_ACCOUNT_JSON', '')

# Only submit articles published/updated within this many days (conserves the
# Indexing API daily quota by not re-submitting unchanged old articles every run).
# Set INDEX_ALL=true for a one-off full backfill of every URL.
INDEX_RECENT_DAYS = int(os.environ.get('INDEX_RECENT_DAYS', '3') or '3')
INDEX_ALL         = os.environ.get('INDEX_ALL', '').strip().lower() in ('1', 'true', 'yes')

# Google Indexing API endpoint
INDEXING_API_URL = "https://indexing.googleapis.com/v3/urlNotifications:publish"

def main():
    log.info("=" * 60)
    log.info("  DefencePost.in — Google Search Console Auto-Indexer")
    log.info(f"  {datetime.now().strftime('%d %B %Y — %H:%M UTC')}")
    log.info("=" * 60)

    # Validate config
    if not GOOGLE_KEY_JSON:
        log.error("GOOGLE_SERVICE_ACCOUNT_JSON not set. Exiting.")
        log.error("See README for how to get Google Service Account credentials")
        sys.exit(1)

    if not BACKEND_URL.startswith(('http://', 'https://')):
        log.error(f"BACKEND_URL is invalid or empty: '{BACKEND_URL}'")
        log.error("Set the BACKEND_URL secret: repo Settings → Secrets and variables → Actions")
        sys.exit(1)

    log.info(f"Backend: {BACKEND_URL}")
    log.info(f"Site:    {SITE_URL}")

    # Step 1: Get all published article slugs from backend
    log.info("\n[STEP 1] Fetching published articles from DefencePost backend...")
    articles = fetch_all_articles()

    if not articles:
        log.warning("No articles found. Exiting.")
        sys.exit(0)

    log.info(f"Found {len(articles)} published articles")

    # Step 2: Build full URLs
    recent = 0 if INDEX_ALL else INDEX_RECENT_DAYS
    if INDEX_ALL:
        log.info("INDEX_ALL set — submitting every URL (full backfill).")
    else:
        log.info(f"Submitting articles updated in the last {recent} day(s) + evergreen pages.")
    urls = build_urls(articles, recent_days=recent, include_evergreen=True)
    log.info(f"Built {len(urls)} URLs to index")

    # Step 3: Get Google OAuth token
    log.info("\n[STEP 2] Authenticating with Google Indexing API...")
    token = get_google_token(GOOGLE_KEY_JSON)
    if not token:
        log.error("Failed to get Google auth token. Exiting.")
        sys.exit(1)
    log.info("Google authentication successful")

    # Step 4: Submit URLs to Google for indexing
    log.info(f"\n[STEP 3] Submitting {len(urls)} URLs to Google Search Console...")
    results = submit_urls(urls, token)

    # Summary
    success = sum(1 for r in results if r['success'])
    failed  = len(results) - success

    log.info("\n" + "=" * 60)
    log.info(f"  INDEXING COMPLETE")
    log.info(f"  ✅ Successfully submitted: {success}/{len(urls)}")
    log.info(f"  ❌ Failed:                 {failed}/{len(urls)}")
    log.info("=" * 60)

    # Log results
    for r in results:
        status = "✅" if r['success'] else "❌"
        log.info(f"  {status} {r['url']}")
        if not r['success']:
            log.info(f"     Error: {r.get('error', 'Unknown')}")


def fetch_all_articles() -> list:
    """
    Fetch all published articles from DefencePost backend
    Returns list of article dicts with slug and updatedAt
    """
    all_articles = []
    page = 1

    while True:
        try:
            url = f"{BACKEND_URL}/articles?page={page}&limit=50&status=published"
            response = requests.get(url, timeout=60)

            if response.status_code == 200:
                data = response.json()
                articles = data.get('articles', [])

                if not articles:
                    break

                all_articles.extend(articles)
                log.info(f"  Page {page}: {len(articles)} articles")

                # Check if more pages
                if page >= data.get('pages', 1):
                    break

                page += 1
                time.sleep(0.5)  # Rate limiting

            elif response.status_code == 503:
                log.warning("Backend sleeping. Waiting 60 seconds...")
                time.sleep(60)
                continue

            else:
                log.error(f"Backend returned {response.status_code}")
                break

        except requests.Timeout:
            log.warning("Backend timeout — may be sleeping. Retrying...")
            time.sleep(30)
            continue

        except Exception as e:
            log.error(f"Error fetching articles: {e}")
            break

    return all_articles


def _is_recent(iso_str: str, days: int) -> bool:
    """True if the ISO timestamp is within the last `days` days."""
    if not iso_str:
        return False
    try:
        dt = datetime.fromisoformat(str(iso_str).replace('Z', '+00:00'))
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return (datetime.now(timezone.utc) - dt) <= timedelta(days=days)
    except Exception:
        return True  # if a date can't be parsed, don't silently drop the article


def build_urls(articles: list, recent_days: int = 0, include_evergreen: bool = True) -> list:
    """
    Build full URLs to submit. If recent_days > 0, only include articles published
    or updated within that window (so unchanged old articles aren't re-submitted
    every run, conserving the Indexing API daily quota). Evergreen pages (home,
    static, categories) are included when include_evergreen is True.
    """
    urls = []
    skipped = 0

    # Article URLs
    for article in articles:
        slug = article.get('slug', '')
        if not slug:
            continue
        updated = article.get('updatedAt', article.get('createdAt', ''))
        if recent_days > 0 and not _is_recent(updated, recent_days):
            skipped += 1
            continue
        urls.append({
            'url': f"{SITE_URL}/article/{slug}",
            'type': 'URL_UPDATED',
            'slug': slug,
            'updated': updated
        })

    if recent_days > 0 and skipped:
        log.info(f"  Skipped {skipped} article(s) older than {recent_days} day(s) to conserve quota "
                 f"(set INDEX_ALL=true for a full backfill).")

    if not include_evergreen:
        return urls

    # Static pages
    static_pages = [
        f"{SITE_URL}/",
        f"{SITE_URL}/about.html",
        f"{SITE_URL}/contact.html",
        f"{SITE_URL}/privacy-policy.html",
        f"{SITE_URL}/disclaimer.html",
    ]

    for page in static_pages:
        urls.append({
            'url': page,
            'type': 'URL_UPDATED',
            'slug': '',
            'updated': ''
        })

    # Category pages
    categories = ['Military', 'Geopolitics', 'Naval', 'Cyber%20%26%20Tech', 'Intelligence', 'Policy']
    for cat in categories:
        urls.append({
            'url': f"{SITE_URL}/category/{cat}",
            'type': 'URL_UPDATED',
            'slug': '',
            'updated': ''
        })

    return urls


def _load_service_account_json(raw):
    """Parse the service-account secret into a dict, tolerating common paste issues.

    Handles: surrounding whitespace, a single pair of wrapping quotes, and a
    base64-encoded blob (a robust way to store the JSON without newline/quoting
    problems). Returns a dict, or None with an actionable, non-secret-leaking log.
    """
    text = (raw or '').strip()
    if not text:
        log.error("GOOGLE_SERVICE_ACCOUNT_JSON is empty")
        return None

    # Strip one pair of wrapping quotes if the whole value is quoted
    if len(text) >= 2 and text[0] == text[-1] and text[0] in ("'", '"'):
        text = text[1:-1].strip()

    # If it doesn't look like JSON, it may be base64-encoded
    if not text.startswith('{'):
        try:
            import base64
            decoded = base64.b64decode(text).decode('utf-8').strip()
            if decoded.startswith('{'):
                text = decoded
        except Exception:
            pass

    try:
        return json.loads(text)
    except json.JSONDecodeError as e:
        # Position/length only — never logs the key material itself
        log.error(f"GOOGLE_SERVICE_ACCOUNT_JSON is not valid JSON: {e}")
        log.error(f"  received {len(text)} chars; starts with {text[:1]!r}, ends with {text[-1:]!r}")
        log.error("  Fix: paste the ENTIRE service-account .json contents as the secret value")
        log.error("       (no surrounding quotes, no truncation) — or store it base64-encoded.")
        return None


def get_google_token(service_account_json: str) -> str | None:
    """
    Get OAuth2 access token from Google Service Account
    Uses JWT to authenticate with Google APIs
    """
    try:
        import json
        import base64
        import hashlib
        import hmac
        from urllib.parse import urlencode

        # Parse service account JSON (tolerant of quoting / base64)
        creds = _load_service_account_json(service_account_json)
        if creds is None:
            return None

        # Required fields
        required = ['client_email', 'private_key', 'token_uri']
        for field in required:
            if field not in creds:
                log.error(f"Missing field in service account: {field}")
                return None

        client_email = creds['client_email']
        private_key  = creds['private_key']
        token_uri    = creds.get('token_uri', 'https://oauth2.googleapis.com/token')

        # Build JWT
        now = int(datetime.now(timezone.utc).timestamp())
        
        header = {
            "alg": "RS256",
            "typ": "JWT"
        }
        
        payload = {
            "iss":   client_email,
            "scope": "https://www.googleapis.com/auth/indexing",
            "aud":   token_uri,
            "iat":   now,
            "exp":   now + 3600
        }

        # Use google-auth library for proper JWT signing
        from google.oauth2 import service_account
        import google.auth.transport.requests

        # Parse credentials from dict
        sa_credentials = service_account.Credentials.from_service_account_info(
            creds,
            scopes=['https://www.googleapis.com/auth/indexing']
        )

        # Refresh to get access token
        request = google.auth.transport.requests.Request()
        sa_credentials.refresh(request)

        log.info(f"  Authenticated as: {client_email}")
        return sa_credentials.token

    except ImportError:
        log.error("google-auth not installed. Run: pip install google-auth")
        return None
    except Exception as e:
        log.error(f"Auth error: {e}")
        return None


def submit_urls(urls: list, token: str) -> list:
    """
    Submit URLs to Google Indexing API
    Rate limited to 200 URLs per day on free tier
    """
    results = []
    shown_403_detail = False
    headers = {
        'Authorization': f'Bearer {token}',
        'Content-Type': 'application/json'
    }

    # Google allows max 200 URL submissions per day
    # Process in batches with delays
    daily_limit = 200
    urls_to_process = urls[:daily_limit]

    if len(urls) > daily_limit:
        log.warning(f"⚠️  Only processing first {daily_limit} URLs (daily limit)")

    for i, item in enumerate(urls_to_process, 1):
        url = item['url']
        url_type = item.get('type', 'URL_UPDATED')

        try:
            payload = {
                'url':  url,
                'type': url_type
            }

            response = requests.post(
                INDEXING_API_URL,
                headers=headers,
                json=payload,
                timeout=15
            )

            if response.status_code == 200:
                log.info(f"  [{i}/{len(urls_to_process)}] ✅ {url}")
                results.append({
                    'url':     url,
                    'success': True,
                    'status':  200
                })

            elif response.status_code == 429:
                log.warning(f"  [{i}/{len(urls_to_process)}] ⚠️  Rate limited. Waiting 60s and retrying once...")
                time.sleep(60)
                response2 = requests.post(
                    INDEXING_API_URL,
                    headers=headers,
                    json=payload,
                    timeout=15
                )
                if response2.status_code == 200:
                    log.info(f"  [{i}/{len(urls_to_process)}] ✅ {url} (after retry)")
                    results.append({'url': url, 'success': True, 'status': 200})
                else:
                    # Still limited after a 60s wait → the daily quota is almost
                    # certainly exhausted. Stop now instead of waiting 60s on EVERY
                    # remaining URL (which previously ran past the 15-min workflow
                    # timeout and got the job cancelled).
                    submitted = sum(1 for r in results if r['success'])
                    remaining = len(urls_to_process) - i + 1
                    log.error(f"  [{i}/{len(urls_to_process)}] ⚠️  Still rate-limited after retry "
                              f"(HTTP {response2.status_code}).")
                    log.error("Google Indexing API daily quota looks exhausted (~200 URLs/day, resets at "
                              "midnight US-Pacific). Stopping early to avoid a timeout.")
                    log.error(f"Submitted {submitted} URL(s) this run; {remaining} remaining were skipped "
                              f"and will be retried on the next run.")
                    results.append({'url': url, 'success': False, 'status': response2.status_code,
                                    'error': 'Rate limited — daily quota likely exhausted'})
                    break

            elif response.status_code == 403:
                detail = ' '.join(response.text.split())[:300]
                if not shown_403_detail:
                    log.error(f"  [{i}/{len(urls_to_process)}] ❌ 403 for {url}")
                    log.error(f"     Google says: {detail}")
                    log.error("     → Fix (pick what matches the message above):")
                    log.error("       1) Enable 'Web Search Indexing API' in the SERVICE ACCOUNT's")
                    log.error("          own project (the one in its client_email), not just defencepost-ai.")
                    log.error("       2) Add the service-account email as a VERIFIED OWNER of the")
                    log.error("          Search Console property that matches SITE_URL (use a Domain")
                    log.error("          property to cover www + non-www).")
                    shown_403_detail = True
                else:
                    log.error(f"  [{i}/{len(urls_to_process)}] ❌ 403 Permission denied: {url}")
                results.append({
                    'url':     url,
                    'success': False,
                    'error':   f'403: {detail}' if detail else 'Permission denied — verify site in Search Console'
                })

            else:
                error_msg = response.text[:200]
                log.error(f"  [{i}/{len(urls_to_process)}] ❌ {response.status_code}: {url}")
                results.append({
                    'url':     url,
                    'success': False,
                    'error':   f"HTTP {response.status_code}: {error_msg}"
                })

            # Rate limiting — Google allows ~600 requests per minute
            # But be conservative: 1 request per second
            time.sleep(1)

        except Exception as e:
            log.error(f"  [{i}/{len(urls_to_process)}] ❌ Exception: {url} — {e}")
            results.append({
                'url':     url,
                'success': False,
                'error':   str(e)
            })

    return results


if __name__ == '__main__':
    main()
