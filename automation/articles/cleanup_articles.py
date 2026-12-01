#!/usr/bin/env python3
"""
cleanup_articles.py
Find and (optionally) remove low-value articles that hurt AdSense approval.

Three categories:
  • PLACEHOLDER  — e.g. "welcome-to-defencepostin"  (auto-detected)
  • THIN         — very short / low read-time         (auto-detected)
  • SIMILAR      — articles with overlapping titles   (REVIEW ONLY — not auto-deleted,
                   because same-topic news is often legitimately distinct)

SAFETY:
  • Dry-run by default — only prints. Nothing is deleted without --confirm.
  • Placeholders delete on --confirm; thin posts additionally need --include-thin.
  • Near-duplicates are NEVER auto-deleted; review the SIMILAR report and remove
    chosen ones explicitly with --delete-slugs slug1,slug2,...
  • --max-delete caps total deletions.

Run with the SAME env as the automation (so BACKEND_URL is the live backend):
  BACKEND_URL=... ADMIN_EMAIL=... ADMIN_PASSWORD=... python cleanup_articles.py
  # review output, then e.g.:
  ... python cleanup_articles.py --confirm --include-thin --delete-slugs old-dupe-slug
"""

from __future__ import annotations

import os
import sys
import re
import time
import argparse
import logging

import requests
from publisher import get_auth_token   # reuse the publisher's JWT login

logging.basicConfig(level=logging.INFO,
                    format='%(asctime)s | %(levelname)s | %(message)s',
                    handlers=[logging.StreamHandler(sys.stdout)])
log = logging.getLogger(__name__)


def _clean_url(value, default):
    url = (value or '').strip().rstrip('/')
    return url or default.rstrip('/')


BACKEND_URL = _clean_url(os.environ.get('BACKEND_URL'),
                         'https://defencepost-backend-e9fn.onrender.com/api')
ADMIN_EMAIL = os.environ.get('ADMIN_EMAIL', 'admin@defencepost.in')
ADMIN_PASSWORD = os.environ.get('ADMIN_PASSWORD', '')

# Generic terms ignored when comparing titles (so only distinctive words count).
_STOPWORDS = {
    'the', 'a', 'an', 'of', 'for', 'and', 'to', 'in', 'on', 'as', 'at', 'by', 'with',
    'amid', 'amidst', 'india', 'indias', 'defence', 'new', 'how', 'why', 'what', 'its',
    'is', 'are', 'strategic', 'military', 'indian', 'force', 'forces', 'news', 'update',
}


def title_tokens(title: str) -> set:
    toks = re.findall(r"[a-z0-9]+", (title or "").lower())
    return {w for w in toks if w not in _STOPWORDS and len(w) > 2}


def jaccard(a: set, b: set) -> float:
    if not a or not b:
        return 0.0
    return len(a & b) / len(a | b)


def find_placeholder_and_thin(articles, thin_readtime=2, thin_excerpt=60):
    """Auto-detectable low-value posts. Pure function (easy to test)."""
    placeholders, thin, seen = [], [], set()
    for a in articles:
        slug = (a.get('slug') or '').lower()
        title = (a.get('title') or '').lower()
        if 'welcome-to-defencepost' in slug or slug.startswith('welcome') or 'welcome to defencepost' in title:
            placeholders.append(a)
            seen.add(a.get('slug'))
    for a in articles:
        if a.get('slug') in seen:
            continue
        readtime = a.get('readTime', 5) or 5
        excerpt = (a.get('excerpt') or '').strip()
        if readtime <= thin_readtime or len(excerpt) < thin_excerpt:
            thin.append(a)
    return placeholders, thin


def similar_pairs(articles, threshold=0.25, limit=25):
    """Pairs of articles with overlapping titles — for MANUAL review only."""
    pairs = []
    for i in range(len(articles)):
        ti = title_tokens(articles[i].get('title', ''))
        for j in range(i + 1, len(articles)):
            s = jaccard(ti, title_tokens(articles[j].get('title', '')))
            if s >= threshold:
                pairs.append((round(s, 2), articles[i], articles[j]))
    pairs.sort(key=lambda x: x[0], reverse=True)
    return pairs[:limit]


def fetch_admin_articles(token: str) -> list:
    headers = {'Authorization': f'Bearer {token}'}
    out, page = [], 1
    while True:
        r = requests.get(f"{BACKEND_URL}/articles/admin/all?page={page}&limit=100",
                         headers=headers, timeout=60)
        if r.status_code != 200:
            log.error(f"admin/all returned {r.status_code}: {r.text[:200]}")
            break
        data = r.json()
        batch = data.get('articles', [])
        out.extend(batch)
        if len(batch) < 100 or len(out) >= data.get('total', len(out)):
            break
        page += 1
        time.sleep(0.3)
    return out


def delete_article(token: str, article_id: str) -> bool:
    r = requests.delete(f"{BACKEND_URL}/articles/{article_id}",
                        headers={'Authorization': f'Bearer {token}'}, timeout=60)
    return r.status_code in (200, 204)


def _fmt(a):
    return f"[{a.get('readTime','?')}min] {a.get('title','(no title)')[:75]}  ({a.get('slug','')})"


def main():
    ap = argparse.ArgumentParser(description="Clean up low-value DefencePost articles.")
    ap.add_argument('--confirm', action='store_true', help="actually delete (default: dry-run)")
    ap.add_argument('--include-thin', action='store_true', help="also delete thin posts")
    ap.add_argument('--delete-slugs', default='', help="comma-separated slugs to delete (for reviewed duplicates)")
    ap.add_argument('--thin-readtime', type=int, default=2, help="<= this read-time is 'thin' (default 2)")
    ap.add_argument('--sim-threshold', type=float, default=0.25, help="title-similarity for the review report (default 0.25)")
    ap.add_argument('--max-delete', type=int, default=20, help="safety cap on deletions (default 20)")
    args = ap.parse_args()

    if not BACKEND_URL.startswith(('http://', 'https://')):
        log.error(f"BACKEND_URL invalid: '{BACKEND_URL}'"); sys.exit(1)
    if not ADMIN_PASSWORD:
        log.error("ADMIN_PASSWORD not set."); sys.exit(1)

    log.info(f"Backend: {BACKEND_URL}")
    token = get_auth_token(BACKEND_URL, ADMIN_EMAIL, ADMIN_PASSWORD)
    if not token:
        log.error("Login failed."); sys.exit(1)

    articles = fetch_admin_articles(token)
    log.info(f"Fetched {len(articles)} articles.\n")

    placeholders, thin = find_placeholder_and_thin(articles, thin_readtime=args.thin_readtime)
    by_slug = {a.get('slug'): a for a in articles}
    requested = [s.strip() for s in args.delete_slugs.split(',') if s.strip()]

    print("PLACEHOLDER (deleted on --confirm):")
    [print("  -", _fmt(a)) for a in placeholders] or print("  (none)")
    print("\nTHIN (deleted on --confirm --include-thin):")
    [print("  -", _fmt(a)) for a in thin] or print("  (none)")
    print("\nSIMILAR TITLES — REVIEW MANUALLY (never auto-deleted; pass chosen ones to --delete-slugs):")
    pairs = similar_pairs(articles, threshold=args.sim_threshold)
    if pairs:
        for s, a, b in pairs:
            print(f"  ~{s}:  {a.get('slug')}   <->   {b.get('slug')}")
    else:
        print("  (none above threshold)")

    # Build deletion set
    to_delete = list(placeholders)
    if args.include_thin:
        to_delete += thin
    for s in requested:
        a = by_slug.get(s)
        if a:
            to_delete.append(a)
        else:
            log.warning(f"--delete-slugs: slug not found: {s}")
    # de-dup by _id
    seen, dedup = set(), []
    for a in to_delete:
        k = a.get('_id') or a.get('slug')
        if k not in seen:
            seen.add(k); dedup.append(a)
    to_delete = dedup

    print(f"\nWould delete {len(to_delete)} article(s): " +
          ", ".join(a.get('slug', '?') for a in to_delete) if to_delete else "\nWould delete 0 articles.")
    if not args.confirm:
        print("\nDRY-RUN — nothing deleted. Add --confirm (and --include-thin / --delete-slugs) to apply.")
        return
    if len(to_delete) > args.max_delete:
        log.error(f"Refusing to delete {len(to_delete)} (> --max-delete {args.max_delete})."); sys.exit(1)

    deleted = 0
    for a in to_delete:
        aid = a.get('_id')
        if not aid:
            log.warning(f"skip (no _id): {a.get('slug')}"); continue
        if delete_article(token, aid):
            log.info(f"deleted: {a.get('slug')}"); deleted += 1
        else:
            log.error(f"FAILED: {a.get('slug')}")
        time.sleep(0.3)
    log.info(f"\nDone. Deleted {deleted}/{len(to_delete)}.")


if __name__ == '__main__':
    main()
