#!/usr/bin/env python3
"""
DefencePost.in — Google News Sitemap Generator
Creates a Google News-optimised sitemap.xml
Required for Google News Publisher Centre approval
Automatically updates sitemap with every new article
"""

import os
import sys
import json
import logging
import requests
import time
from datetime import datetime, timezone, timedelta
from xml.etree.ElementTree import Element, SubElement, tostring
from xml.dom import minidom

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s | %(levelname)s | %(message)s',
    handlers=[logging.StreamHandler(sys.stdout)]
)
log = logging.getLogger(__name__)

# ── CONFIG ─────────────────────────────────────────────────────
BACKEND_URL    = (os.environ.get('BACKEND_URL') or 'https://defencepost-api.azurewebsites.net/api').strip().rstrip('/')
SITE_URL       = (os.environ.get('SITE_URL') or 'https://www.defencepost.live').strip().rstrip('/')
NETLIFY_TOKEN  = os.environ.get('NETLIFY_TOKEN', '')
NETLIFY_SITE   = os.environ.get('NETLIFY_SITE_ID', '')  # Your Netlify site ID


def main():
    log.info("=" * 60)
    log.info("  DefencePost.in — Google News Sitemap Generator")
    log.info(f"  {datetime.now(timezone.utc).strftime('%d %B %Y — %H:%M UTC')}")
    log.info("=" * 60)

    # Step 1: Fetch all articles
    log.info("\n[STEP 1] Fetching all articles...")
    articles = fetch_all_articles()
    log.info(f"✅ Fetched {len(articles)} articles")

    # Step 2: Generate main sitemap
    log.info("\n[STEP 2] Generating main sitemap.xml...")
    main_sitemap = generate_main_sitemap(articles)

    # Step 3: Generate Google News sitemap (last 2 days only)
    log.info("\n[STEP 3] Generating Google News sitemap...")
    news_sitemap = generate_news_sitemap(articles)

    # Step 4: Save files locally
    with open('sitemap.xml', 'w', encoding='utf-8') as f:
        f.write(main_sitemap)
    log.info("✅ sitemap.xml saved")

    with open('news-sitemap.xml', 'w', encoding='utf-8') as f:
        f.write(news_sitemap)
    log.info("✅ news-sitemap.xml saved")

    # Step 5: Deploy to Netlify via API
    if NETLIFY_TOKEN and NETLIFY_SITE:
        log.info("\n[STEP 4] Deploying sitemaps to Netlify...")
        deploy_success = deploy_to_netlify(main_sitemap, news_sitemap)
        log.info(f"Netlify deploy: {'✅' if deploy_success else '❌'}")
    else:
        log.info("\n[STEP 4] Netlify credentials not set — skipping auto-deploy")
        log.info("  Upload sitemap.xml and news-sitemap.xml manually to Netlify")

    # Summary
    log.info("\n" + "=" * 60)
    log.info(f"  SITEMAP GENERATION COMPLETE")
    log.info(f"  Total URLs in main sitemap:  {len(articles) + 5}")
    log.info(f"  URLs in news sitemap:        {count_recent(articles)}")
    log.info(f"  Main sitemap:    {SITE_URL}/sitemap.xml")
    log.info(f"  News sitemap:    {SITE_URL}/news-sitemap.xml")
    log.info("=" * 60)

    # Print Google News submission instructions
    log.info("\n📋 GOOGLE NEWS SUBMISSION STEPS:")
    log.info("   1. Go to publishercenter.google.com")
    log.info("   2. Add your publication: defencepost.live")
    log.info(f"   3. Submit news sitemap: {SITE_URL}/news-sitemap.xml")
    log.info("   4. Wait for Google News approval (1-4 weeks)")


def fetch_all_articles() -> list:
    """Fetch all published articles from backend"""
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
                if page >= data.get('pages', 1):
                    break
                page += 1
                time.sleep(0.3)
            else:
                response.raise_for_status()
                raise RuntimeError('Unexpected backend response')
        except Exception as e:
            raise RuntimeError('Unable to fetch complete article list') from e

    return all_articles


def generate_main_sitemap(articles: list) -> str:
    """Generate main sitemap.xml with all pages"""
    now = datetime.now(timezone.utc).strftime('%Y-%m-%d')

    urls = []

    # Homepage
    urls.append({
        'loc': f"{SITE_URL}/",
        'lastmod': now,
        'changefreq': 'daily',
        'priority': '1.0'
    })

    # Static pages
    static = [
        ('about.html', '0.8', 'monthly'),
        ('contact.html', '0.7', 'monthly'),
        ('privacy-policy.html', '0.5', 'yearly'),
        ('disclaimer.html', '0.5', 'yearly'),
    ]
    for page, priority, freq in static:
        urls.append({
            'loc': f"{SITE_URL}/{page}",
            'lastmod': now,
            'changefreq': freq,
            'priority': priority
        })

    # Category pages
    categories = ['Military', 'Geopolitics', 'Naval', 'Cyber%20%26%20Tech', 'Intelligence', 'Policy']
    for cat in categories:
        urls.append({
            'loc': f"{SITE_URL}/category/{cat}",
            'lastmod': now,
            'changefreq': 'daily',
            'priority': '0.8'
        })

    # Article pages
    for article in articles:
        slug = article.get('slug', '')
        if not slug:
            continue
        updated = article.get('updatedAt', article.get('createdAt', now))
        if updated:
            updated = updated[:10]  # YYYY-MM-DD format
        urls.append({
            'loc': f"{SITE_URL}/article/{slug}",
            'lastmod': updated or now,
            'changefreq': 'weekly',
            'priority': '0.9'
        })

    # Build XML
    xml_lines = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">'
    ]

    for url in urls:
        xml_lines.append('  <url>')
        xml_lines.append(f"    <loc>{url['loc']}</loc>")
        xml_lines.append(f"    <lastmod>{url['lastmod']}</lastmod>")
        xml_lines.append(f"    <changefreq>{url['changefreq']}</changefreq>")
        xml_lines.append(f"    <priority>{url['priority']}</priority>")
        xml_lines.append('  </url>')

    xml_lines.append('</urlset>')

    sitemap = '\n'.join(xml_lines)
    log.info(f"  Main sitemap: {len(urls)} URLs")
    return sitemap


def generate_news_sitemap(articles: list) -> str:
    """
    Generate Google News sitemap (only last 2 days)
    Required for Google News Publisher Centre
    """
    # Google News only indexes articles from last 2 days
    cutoff = datetime.now(timezone.utc) - timedelta(days=2)

    recent_articles = []
    for article in articles:
        created = article.get('createdAt', '')
        if created:
            try:
                article_date = datetime.fromisoformat(created.replace('Z', '+00:00'))
                if article_date >= cutoff:
                    recent_articles.append(article)
            except Exception:
                recent_articles.append(article)  # Include if can't parse date

    xml_lines = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9"',
        '        xmlns:news="http://www.google.com/schemas/sitemap-news/0.9"',
        '        xmlns:image="http://www.google.com/schemas/sitemap-image/1.1">'
    ]

    for article in recent_articles:
        slug     = article.get('slug', '')
        title    = article.get('title', '')
        created  = article.get('createdAt', '')
        category = article.get('category', 'Defence')
        image    = article.get('coverImage', '')
        tags     = article.get('tags', [])

        if not slug or not title:
            continue

        # Format date for Google News (must be within 2 days)
        pub_date = created[:10] if created else datetime.now(timezone.utc).strftime('%Y-%m-%d')

        # Keywords from tags
        keywords = ', '.join(tags[:8]) if tags else 'India, Defence, Military'

        xml_lines.append('  <url>')
        xml_lines.append(f"    <loc>{SITE_URL}/article/{slug}</loc>")
        xml_lines.append('    <news:news>')
        xml_lines.append('      <news:publication>')
        xml_lines.append('        <news:name>DefencePost</news:name>')
        xml_lines.append('        <news:language>en</news:language>')
        xml_lines.append('      </news:publication>')
        xml_lines.append(f"      <news:publication_date>{pub_date}</news:publication_date>")
        xml_lines.append(f"      <news:title>{title}</news:title>")
        xml_lines.append(f"      <news:keywords>{keywords}</news:keywords>")
        xml_lines.append('    </news:news>')

        # Add image if available
        if image:
            xml_lines.append('    <image:image>')
            xml_lines.append(f"      <image:loc>{image}</image:loc>")
            xml_lines.append(f"      <image:title>{title}</image:title>")
            xml_lines.append('    </image:image>')

        xml_lines.append('  </url>')

    xml_lines.append('</urlset>')

    news_sitemap = '\n'.join(xml_lines)
    log.info(f"  News sitemap: {len(recent_articles)} recent articles")
    return news_sitemap


def count_recent(articles: list) -> int:
    """Count articles from last 2 days"""
    cutoff = datetime.now(timezone.utc) - timedelta(days=2)
    count = 0
    for article in articles:
        created = article.get('createdAt', '')
        if created:
            try:
                article_date = datetime.fromisoformat(created.replace('Z', '+00:00'))
                if article_date >= cutoff:
                    count += 1
            except Exception:
                count += 1
    return count


def deploy_to_netlify(main_sitemap: str, news_sitemap: str) -> bool:
    """
    Deploy updated sitemaps to Netlify
    Uses Netlify API to update files without full redeploy
    """
    try:
        headers = {
            'Authorization': f'Bearer {NETLIFY_TOKEN}',
            'Content-Type': 'application/octet-stream'
        }

        # Deploy main sitemap
        r1 = requests.put(
            f"https://api.netlify.com/api/v1/sites/{NETLIFY_SITE}/files/sitemap.xml",
            headers=headers,
            data=main_sitemap.encode('utf-8'),
            timeout=30
        )

        # Deploy news sitemap
        r2 = requests.put(
            f"https://api.netlify.com/api/v1/sites/{NETLIFY_SITE}/files/news-sitemap.xml",
            headers=headers,
            data=news_sitemap.encode('utf-8'),
            timeout=30
        )

        if r1.status_code in [200, 201] and r2.status_code in [200, 201]:
            log.info("  ✅ Both sitemaps deployed to Netlify!")
            return True
        else:
            log.error(f"  Netlify deploy: sitemap={r1.status_code}, news={r2.status_code}")
            return False

    except Exception as e:
        log.error(f"Netlify deploy error: {e}")
        return False


if __name__ == '__main__':
    main()
