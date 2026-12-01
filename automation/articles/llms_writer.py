#!/usr/bin/env python3
"""
llms_writer.py
Generate an `llms.txt` for DefencePost from the live, published articles.

`llms.txt` is the emerging standard that points AI crawlers/answer engines
(ChatGPT, Gemini, Claude, Perplexity) at a site's canonical, citable content.
Host the output at https://www.defencepost.live/llms.txt

Usage:
    python llms_writer.py [output_path]      # default: ./llms.txt

Env:
    BACKEND_URL  (default https://defencepost-backend-e9fn.onrender.com/api)
    SITE_URL     (default https://www.defencepost.live)
"""

from __future__ import annotations

import os
import sys
import time
import logging

import requests

from geo_optimizer import build_llms_txt

logging.basicConfig(level=logging.INFO,
                    format='%(asctime)s | %(levelname)s | %(message)s',
                    handlers=[logging.StreamHandler(sys.stdout)])
log = logging.getLogger(__name__)


def _clean_url(value, default):
    url = (value or '').strip().rstrip('/')
    return url or default.rstrip('/')


BACKEND_URL = _clean_url(os.environ.get('BACKEND_URL'),
                         'https://defencepost-backend-e9fn.onrender.com/api')
SITE_URL = _clean_url(os.environ.get('SITE_URL'), 'https://www.defencepost.live')


def fetch_all_articles() -> list:
    """Fetch every published article (paginated, tolerant of Render sleeping)."""
    articles, page = [], 1
    while True:
        try:
            url = f"{BACKEND_URL}/articles?page={page}&limit=50&status=published"
            r = requests.get(url, timeout=60)
            if r.status_code == 503:
                log.warning("Backend sleeping; waiting 60s...")
                time.sleep(60)
                continue
            if r.status_code != 200:
                log.error(f"Backend returned {r.status_code}")
                break
            data = r.json()
            batch = data.get('articles', [])
            if not batch:
                break
            articles.extend(batch)
            log.info(f"  Page {page}: {len(batch)} articles")
            if page >= data.get('pages', 1):
                break
            page += 1
            time.sleep(0.3)
        except requests.Timeout:
            log.warning("Backend timeout; retrying...")
            time.sleep(20)
            continue
        except Exception as e:
            log.error(f"Error fetching articles: {e}")
            break
    return articles


def main():
    out_path = sys.argv[1] if len(sys.argv) > 1 else 'llms.txt'
    if not BACKEND_URL.startswith(('http://', 'https://')):
        log.error(f"BACKEND_URL invalid: '{BACKEND_URL}'")
        sys.exit(1)

    log.info(f"Backend: {BACKEND_URL} | Site: {SITE_URL}")
    articles = fetch_all_articles()
    if not articles:
        log.error("No articles fetched — aborting.")
        sys.exit(1)

    content = build_llms_txt(articles, site_name="DefencePost", site_url=SITE_URL)
    with open(out_path, 'w', encoding='utf-8') as f:
        f.write(content)
    log.info(f"✅ Wrote {out_path} ({len(articles)} articles, {len(content)} bytes)")


if __name__ == '__main__':
    main()
