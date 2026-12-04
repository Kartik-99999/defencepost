#!/usr/bin/env python3
"""
DefencePost.in — Social Media Auto-Poster
Automatically posts new articles to:
- Telegram Channel (free, no API key issues)
- Twitter/X (requires API key)
- WhatsApp Channel (via link)
"""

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
BACKEND_URL       = (os.environ.get('BACKEND_URL') or 'https://defencepost-api.azurewebsites.net/api').strip().rstrip('/')
SITE_URL          = (os.environ.get('SITE_URL') or 'https://www.defencepost.live').strip().rstrip('/')
TELEGRAM_BOT_TOKEN = os.environ.get('TELEGRAM_BOT_TOKEN', '')
TELEGRAM_CHANNEL  = os.environ.get('TELEGRAM_CHANNEL_ID', '')  # e.g. @DefencePostIN
TWITTER_API_KEY   = os.environ.get('TWITTER_API_KEY', '')
TWITTER_SECRET    = os.environ.get('TWITTER_API_SECRET', '')
TWITTER_TOKEN     = os.environ.get('TWITTER_ACCESS_TOKEN', '')
TWITTER_TOKEN_SECRET = os.environ.get('TWITTER_ACCESS_TOKEN_SECRET', '')

# How many hours back to look for new articles
HOURS_BACK = 25  # Slightly more than 24 to avoid missing articles
# Durable per-article/per-platform sent-state; persisted across runs via the
# workflow cache (see daily-automations.yml) so reruns never double-post.
STATE_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'posted.json')
STATE_TTL_DAYS = 7


def load_posted(path: str = STATE_PATH) -> dict:
    try:
        with open(path, encoding='utf-8') as fh:
            state = json.load(fh)
        if not isinstance(state, dict):
            return {}
        cutoff = (datetime.now(timezone.utc) - timedelta(days=STATE_TTL_DAYS)).isoformat()
        return {k: v for k, v in state.items()
                if isinstance(v, dict) and v.get('at', '') >= cutoff}
    except (OSError, ValueError):
        return {}


def save_posted(state: dict, path: str = STATE_PATH) -> None:
    tmp = path + '.tmp'
    with open(tmp, 'w', encoding='utf-8') as fh:
        json.dump(state, fh)
    os.replace(tmp, path)


def already_posted(state: dict, article_id: str, platform: str) -> bool:
    return bool(article_id and state.get(article_id, {}).get(platform))


def mark_posted(state: dict, article_id: str, platform: str) -> dict:
    state.setdefault(article_id, {})[platform] = True
    state[article_id]['at'] = datetime.now(timezone.utc).isoformat()
    return state


def main():
    log.info("=" * 60)
    log.info("  DefencePost.in — Social Media Auto-Poster")
    log.info(f"  {datetime.now(timezone.utc).strftime('%d %B %Y — %H:%M UTC')}")
    log.info("=" * 60)

    telegram_configured = bool(TELEGRAM_BOT_TOKEN and TELEGRAM_CHANNEL)
    twitter_configured = bool(TWITTER_API_KEY and TWITTER_SECRET and TWITTER_TOKEN and TWITTER_TOKEN_SECRET)
    if not (telegram_configured or twitter_configured):
        log.info('No social destinations configured; nothing sent')
        return
    sent = failed = 0
    # Step 1: Fetch articles published in last 24 hours
    log.info("\n[STEP 1] Fetching recently published articles...")
    new_articles = fetch_new_articles(HOURS_BACK)

    if not new_articles:
        log.info("No new articles in last 24 hours. Nothing to post.")
        sys.exit(0)

    log.info(f"Found {len(new_articles)} new articles to post")
    posted = load_posted()

    # Step 2: Post to each platform
    for i, article in enumerate(new_articles, 1):
        log.info(f"\n[ARTICLE {i}] {article.get('title', '')[:60]}")
        aid = article.get('_id', '')

        # ── POST TO TELEGRAM ──────────────────────────────────
        if telegram_configured:
            if already_posted(posted, aid, 'telegram'):
                log.info("  Telegram: already posted — skipping")
            else:
                log.info("  Posting to Telegram...")
                telegram_success = post_to_telegram(article)
                sent += int(telegram_success)
                failed += int(not telegram_success)
                log.info(f"  Telegram: {'✅' if telegram_success else '❌'}")
                if telegram_success and aid:
                    save_posted(mark_posted(posted, aid, 'telegram'))
                time.sleep(2)  # Rate limiting
        else:
            log.warning("  Telegram not configured — skipping")

        # ── POST TO TWITTER/X ─────────────────────────────────
        if twitter_configured:
            if already_posted(posted, aid, 'twitter'):
                log.info("  Twitter: already posted — skipping")
            else:
                log.info("  Posting to Twitter/X...")
                twitter_success = post_to_twitter(article)
                sent += int(twitter_success)
                failed += int(not twitter_success)
                log.info(f"  Twitter: {'✅' if twitter_success else '❌'}")
                if twitter_success and aid:
                    save_posted(mark_posted(posted, aid, 'twitter'))
                time.sleep(3)
        else:
            log.warning("  Twitter not configured — skipping")

    log.info("\n" + "=" * 60)
    log.info(f"  SOCIAL POSTING COMPLETE")
    log.info(f"  Successful platform posts: {sent}; failed: {failed}")
    if failed:
        raise RuntimeError("One or more social posts failed")
    log.info("=" * 60)


def fetch_new_articles(hours_back: int = 25) -> list:
    """Fetch articles published in the last N hours"""
    try:
        cutoff = datetime.now(timezone.utc) - timedelta(hours=hours_back)

        response = requests.get(
            f"{BACKEND_URL}/articles?page=1&limit=20",
            timeout=60
        )

        if response.status_code != 200:
            log.error(f"Backend error: {response.status_code}")
            response.raise_for_status()
            raise RuntimeError('Unexpected backend response')

        data = response.json()
        articles = data.get('articles', [])

        # Filter to only recent articles
        new_articles = []
        for article in articles:
            created_at = article.get('publishedAt') or article.get('createdAt', '')
            if created_at:
                try:
                    # Parse ISO date
                    article_date = datetime.fromisoformat(
                        created_at.replace('Z', '+00:00')
                    )
                    if article_date >= cutoff:
                        new_articles.append(article)
                except Exception:
                    pass

        log.info(f"  Articles in last {hours_back}h: {len(new_articles)}")
        return new_articles

    except Exception as e:
        raise RuntimeError('Unable to fetch articles') from e


def format_telegram_message(article: dict) -> str:
    """Format article for Telegram post"""
    title    = article.get('title', '')
    excerpt  = article.get('excerpt', '')
    category = article.get('category', '')
    author   = article.get('author', 'DefencePost Desk')
    slug     = article.get('slug', '')
    read_time = article.get('readTime', 5)
    tags     = article.get('tags', [])

    url = f"{SITE_URL}/article/{slug}"

    # Category emoji map
    emoji_map = {
        'Military':    '🪖',
        'Naval':       '⚓',
        'Geopolitics': '🌏',
        'Cyber & Tech': '💻',
        'Intelligence': '🔍',
        'Policy':      '📋',
    }
    emoji = emoji_map.get(category, '📰')

    # Build tag line
    tag_line = ''
    if tags:
        tag_line = ' '.join([f"#{t.replace(' ', '').replace('-', '')}" for t in tags[:5]])

    message = f"""{emoji} *{title}*

{excerpt}

📂 Category: {category}
✍️ Author: {author}
⏱️ {read_time} min read

🔗 [Read Full Article]({url})

{tag_line}

🛡️ *DefencePost.live* — India's Independent Defence Journalism"""

    return message


def post_to_telegram(article: dict) -> bool:
    """Post article to Telegram channel"""
    try:
        message = format_telegram_message(article)
        cover_image = article.get('coverImage', '')

        if cover_image:
            # Post with photo
            url = f"https://api.telegram.org/bot{TELEGRAM_BOT_TOKEN}/sendPhoto"
            payload = {
                'chat_id':    TELEGRAM_CHANNEL,
                'photo':      cover_image,
                'caption':    message,
                'parse_mode': 'Markdown',
            }
        else:
            # Post text only
            url = f"https://api.telegram.org/bot{TELEGRAM_BOT_TOKEN}/sendMessage"
            payload = {
                'chat_id':    TELEGRAM_CHANNEL,
                'text':       message,
                'parse_mode': 'Markdown',
                'disable_web_page_preview': False,
            }

        response = requests.post(url, json=payload, timeout=30)

        if response.status_code == 200:
            log.info(f"    Telegram post successful!")
            return True
        else:
            log.error(f"    Telegram error: {response.status_code} — {response.text[:200]}")
            return False

    except Exception as e:
        log.error(f"    Telegram exception: {e}")
        return False


def format_twitter_message(article: dict) -> str:
    """Format article for Twitter/X (280 chars max)"""
    title    = article.get('title', '')
    category = article.get('category', '')
    slug     = article.get('slug', '')
    tags     = article.get('tags', [])

    url = f"{SITE_URL}/article/{slug}"

    emoji_map = {
        'Military':    '🪖',
        'Naval':       '⚓',
        'Geopolitics': '🌏',
        'Cyber & Tech': '💻',
        'Intelligence': '🔍',
        'Policy':      '📋',
    }
    emoji = emoji_map.get(category, '📰')

    # Build hashtags
    hashtags = '#IndianDefence #India'
    if tags:
        extra = ' '.join([f"#{t.replace(' ', '').replace('-', '')}" for t in tags[:2]])
        hashtags = f"{extra} #IndianDefence"

    # Truncate title if needed
    max_title = 200 - len(url) - len(hashtags) - 10
    if len(title) > max_title:
        title = title[:max_title-3] + '...'

    tweet = f"{emoji} {title}\n\n{url}\n\n{hashtags}"
    return tweet[:280]


def post_to_twitter(article: dict) -> bool:
    """Post article to Twitter/X using OAuth 1.0a"""
    try:
        import hmac
        import hashlib
        import base64
        import urllib.parse
        import uuid
        import time as time_module

        tweet_text = format_twitter_message(article)

        # Twitter API v2 endpoint
        url = "https://api.twitter.com/2/tweets"

        # OAuth 1.0a parameters
        oauth_timestamp = str(int(time_module.time()))
        oauth_nonce = base64.b64encode(uuid.uuid4().bytes).decode('utf-8').rstrip('=')

        oauth_params = {
            'oauth_consumer_key':     TWITTER_API_KEY,
            'oauth_nonce':            oauth_nonce,
            'oauth_signature_method': 'HMAC-SHA1',
            'oauth_timestamp':        oauth_timestamp,
            'oauth_token':            TWITTER_TOKEN,
            'oauth_version':          '1.0',
        }

        # Build signature base string
        param_string = '&'.join([
            f"{urllib.parse.quote(k, safe='')}={urllib.parse.quote(v, safe='')}"
            for k, v in sorted(oauth_params.items())
        ])

        base_string = '&'.join([
            'POST',
            urllib.parse.quote(url, safe=''),
            urllib.parse.quote(param_string, safe='')
        ])

        # Build signing key
        signing_key = f"{urllib.parse.quote(TWITTER_SECRET, safe='')}&{urllib.parse.quote(TWITTER_TOKEN_SECRET, safe='')}"

        # Generate signature
        signature = base64.b64encode(
            hmac.new(
                signing_key.encode('utf-8'),
                base_string.encode('utf-8'),
                hashlib.sha1
            ).digest()
        ).decode('utf-8')

        oauth_params['oauth_signature'] = signature

        # Build Authorization header
        auth_header = 'OAuth ' + ', '.join([
            f'{urllib.parse.quote(k, safe="")}="{urllib.parse.quote(v, safe="")}"'
            for k, v in sorted(oauth_params.items())
        ])

        headers = {
            'Authorization': auth_header,
            'Content-Type':  'application/json',
        }

        payload = {'text': tweet_text}

        response = requests.post(url, headers=headers, json=payload, timeout=30)

        if response.status_code in [200, 201]:
            tweet_id = response.json().get('data', {}).get('id', '')
            log.info(f"    Tweet posted! ID: {tweet_id}")
            log.info(f"    URL: https://x.com/DefencePostIN/status/{tweet_id}")
            return True
        else:
            log.error(f"    Twitter error: {response.status_code} — {response.text[:300]}")
            return False

    except Exception as e:
        log.error(f"    Twitter exception: {e}")
        return False


if __name__ == '__main__':
    main()
