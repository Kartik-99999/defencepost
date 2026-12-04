#!/usr/bin/env python3
"""
DefencePost.in — Article Backup System
Daily backup of ALL articles to Google Drive as JSON + HTML files
Never lose your content!
"""

from __future__ import annotations

import os
import sys
import json
from html import escape
import logging
import requests
import time
from datetime import datetime, timezone

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s | %(levelname)s | %(message)s',
    handlers=[logging.StreamHandler(sys.stdout)]
)
log = logging.getLogger(__name__)

# ── CONFIG ─────────────────────────────────────────────────────
BACKEND_URL   = (os.environ.get('BACKEND_URL') or 'https://defencepost-api.azurewebsites.net/api').strip().rstrip('/')
GDRIVE_FOLDER = os.environ.get('GDRIVE_FOLDER_ID', '')  # Google Drive folder ID
SERVICE_JSON  = os.environ.get('GOOGLE_SERVICE_ACCOUNT_JSON', '')
ADMIN_EMAIL = os.environ.get('ADMIN_EMAIL', '')
ADMIN_PASSWORD = os.environ.get('ADMIN_PASSWORD', '')


def main():
    log.info("=" * 60)
    log.info("  DefencePost.in — Article Backup System")
    log.info(f"  {datetime.now(timezone.utc).strftime('%d %B %Y — %H:%M UTC')}")
    log.info("=" * 60)

    if not ADMIN_EMAIL or not ADMIN_PASSWORD or not GDRIVE_FOLDER:
        log.error('ADMIN_EMAIL, ADMIN_PASSWORD and GDRIVE_FOLDER_ID are required')
        sys.exit(1)
    if not SERVICE_JSON:
        log.error("GOOGLE_SERVICE_ACCOUNT_JSON not set. Exiting.")
        sys.exit(1)

    # Step 1: Fetch all articles from backend
    log.info("\n[STEP 1] Fetching all articles from backend...")
    articles = fetch_all_articles()
    if not articles:
        log.error("No articles fetched. Exiting.")
        sys.exit(1)
    log.info(f"✅ Fetched {len(articles)} articles")

    # Step 2: Create backup files
    log.info("\n[STEP 2] Creating backup files...")
    backup_json, backup_html = create_backup_files(articles)
    log.info(f"✅ Backup files created")

    # Step 3: Upload to Google Drive
    log.info("\n[STEP 3] Uploading to Google Drive...")
    token = get_google_token(SERVICE_JSON)
    if not token:
        log.error("Google auth failed. Exiting.")
        sys.exit(1)

    date_str = datetime.now(timezone.utc).strftime('%Y-%m-%d')

    # Upload JSON backup
    json_success = upload_to_drive(
        token=token,
        filename=f"defencepost-backup-{date_str}.json",
        content=backup_json,
        mime_type='application/json',
        folder_id=GDRIVE_FOLDER
    )

    # Upload HTML backup
    html_success = upload_to_drive(
        token=token,
        filename=f"defencepost-backup-{date_str}.html",
        content=backup_html,
        mime_type='text/html',
        folder_id=GDRIVE_FOLDER
    )

    # Summary
    log.info("\n" + "=" * 60)
    log.info(f"  BACKUP COMPLETE")
    log.info(f"  Articles backed up: {len(articles)}")
    log.info(f"  JSON backup: {'✅' if json_success else '❌'}")
    log.info(f"  HTML backup: {'✅' if html_success else '❌'}")
    if not (json_success and html_success):
        raise RuntimeError("One or more Drive uploads failed")
    log.info(f"  Date: {date_str}")
    log.info("=" * 60)


def fetch_all_articles() -> list:
    login = requests.post(f"{BACKEND_URL}/auth/login", json={'email': ADMIN_EMAIL, 'password': ADMIN_PASSWORD}, timeout=60)
    login.raise_for_status()
    token = login.json()['token']
    articles = []
    page = 1
    expected = None
    while True:
        response = requests.get(f"{BACKEND_URL}/articles/admin/export?page={page}&limit=20", headers={'Authorization': f'Bearer {token}'}, timeout=60)
        response.raise_for_status()
        data = response.json()
        if expected is None:
            expected = data['total']
        if data['total'] != expected:
            raise RuntimeError('Article count changed during backup; retry')
        batch = data['articles']
        if any('content' not in article for article in batch):
            raise RuntimeError('Export omitted article content')
        articles.extend(batch)
        if page >= data['pages']:
            break
        if not batch:
            raise RuntimeError('Incomplete export')
        page += 1
    if len(articles) != expected or len({a['_id'] for a in articles}) != expected:
        raise RuntimeError('Backup article count mismatch')
    return articles


def create_backup_files(articles: list) -> tuple:
    """
    Create JSON and HTML backup files
    Returns (json_string, html_string)
    """
    date_str = datetime.now(timezone.utc).strftime('%d %B %Y')

    # ── JSON BACKUP ────────────────────────────────────────────
    backup_data = {
        'backup_date':    date_str,
        'total_articles': len(articles),
        'site':           'DefencePost.live',
        'articles':       articles
    }
    json_backup = json.dumps(backup_data, indent=2, ensure_ascii=False)

    # ── HTML BACKUP ────────────────────────────────────────────
    articles_html = ""
    for i, article in enumerate(articles, 1):
        articles_html += f"""
        <div class="article">
            <div class="article-header">
                <span class="num">#{i}</span>
                <h2>{escape(str(article.get('title', 'Untitled')))}</h2>
                <div class="meta">
                    <span class="category">{escape(str(article.get('category', '')))}</span>
                    <span>By {escape(str(article.get('author', '')))}</span>
                    <span>{escape(str(article.get('createdAt', ''))[:10])}</span>
                    <span>{escape(str(article.get('readTime', '')))} min read</span>
                </div>
            </div>
            <div class="tags">
                {''.join(f'<span class="tag">{escape(str(t))}</span>' for t in (article.get('tags') or []))}
            </div>
            <div class="excerpt">{escape(str(article.get('excerpt', '')))}</div>
            <div class="content">{escape(str(article.get('content', '')))}</div>
            <hr>
        </div>"""

    html_backup = f"""<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8"/>
    <meta name="viewport" content="width=device-width,initial-scale=1.0"/>
    <title>DefencePost.live — Article Backup {date_str}</title>
    <style>
        body{{font-family:Georgia,serif;max-width:900px;margin:0 auto;padding:30px;color:#1a1a2e;background:#f5f5f0}}
        h1{{color:#0a1628;border-bottom:3px solid #c9a84c;padding-bottom:15px}}
        .meta-bar{{background:#0a1628;color:#c9a84c;padding:15px 20px;margin-bottom:30px;font-family:monospace}}
        .article{{background:#fff;margin-bottom:40px;padding:30px;border-left:4px solid #c9a84c;box-shadow:0 2px 8px rgba(0,0,0,.08)}}
        .article-header{{margin-bottom:12px}}
        .num{{font-size:12px;color:#c0392b;font-weight:bold;font-family:sans-serif}}
        h2{{font-size:22px;color:#0a1628;margin:6px 0}}
        .meta{{font-size:12px;color:#666;font-family:sans-serif;margin-top:6px;display:flex;gap:16px;flex-wrap:wrap}}
        .category{{background:#c0392b;color:#fff;padding:2px 8px;border-radius:3px}}
        .tags{{margin:10px 0;display:flex;flex-wrap:wrap;gap:6px}}
        .tag{{font-size:10px;background:#e8e8e8;padding:3px 8px;font-family:sans-serif;border-radius:3px}}
        .excerpt{{font-size:14px;color:#444;font-style:italic;border-left:3px solid #ddd;padding:8px 14px;margin:12px 0;background:#f9f9f9}}
        .content{{font-size:15px;line-height:1.8;color:#333;margin-top:16px}}
        .content h2{{font-size:18px;color:#0a1628;margin:20px 0 10px}}
        .content h3{{font-size:16px;color:#333;margin:16px 0 8px}}
        hr{{border:none;border-top:1px solid #e0e0e0;margin:10px 0 0}}
        .restore-note{{background:#fff3cd;border:1px solid #ffc107;padding:16px;margin-bottom:24px;font-family:sans-serif;font-size:13px}}
    </style>
</head>
<body>
    <h1>DefencePost.live — Article Backup</h1>
    <div class="meta-bar">
        Backup Date: {date_str} | Total Articles: {len(articles)} | Site: defencepost.live
    </div>
    <div class="restore-note">
        <strong>How to restore:</strong> Copy the article content from below and paste it into your Admin Panel at defencepost.live/admin/index.html
    </div>
    {articles_html}
</body>
</html>"""

    return json_backup, html_backup


def get_google_token(service_account_json: str) -> str | None:
    """Get Google OAuth token from service account"""
    try:
        from google.oauth2 import service_account
        import google.auth.transport.requests

        creds_dict = json.loads(service_account_json)
        credentials = service_account.Credentials.from_service_account_info(
            creds_dict,
            scopes=['https://www.googleapis.com/auth/drive.file']
        )
        request = google.auth.transport.requests.Request()
        credentials.refresh(request)
        log.info(f"  Authenticated as: {creds_dict.get('client_email', '')}")
        return credentials.token

    except Exception as e:
        log.error(f"Google auth error: {e}")
        return None


def upload_to_drive(
    token: str,
    filename: str,
    content: str,
    mime_type: str,
    folder_id: str = ''
) -> bool:
    """Upload a file to Google Drive"""
    try:
        # File metadata
        metadata = {'name': filename}
        if folder_id:
            metadata['parents'] = [folder_id]

        # Multipart upload
        import io
        from requests_toolbelt.multipart.encoder import MultipartEncoder

        files = {
            'metadata': ('metadata', json.dumps(metadata), 'application/json'),
            'file':     ('file', content.encode('utf-8'), mime_type)
        }

        response = requests.post(
            'https://www.googleapis.com/upload/drive/v3/files?uploadType=multipart',
            headers={'Authorization': f'Bearer {token}'},
            files=files,
            timeout=60
        )

        if response.status_code in [200, 201]:
            file_id = response.json().get('id', '')
            log.info(f"  ✅ Uploaded: {filename} (ID: {file_id})")
            return True
        else:
            log.error(f"  ❌ Upload failed: {response.status_code} — {response.text[:200]}")
            return False

    except ImportError:
        # Fallback without requests-toolbelt
        return upload_to_drive_simple(token, filename, content, mime_type, folder_id)
    except Exception as e:
        log.error(f"Upload error: {e}")
        return False


def upload_to_drive_simple(
    token: str,
    filename: str,
    content: str,
    mime_type: str,
    folder_id: str = ''
) -> bool:
    """Simple Drive upload without multipart library"""
    try:
        # Step 1: Create file metadata
        metadata = {'name': filename, 'mimeType': mime_type}
        if folder_id:
            metadata['parents'] = [folder_id]

        headers = {
            'Authorization': f'Bearer {token}',
            'Content-Type': 'application/json'
        }

        # Create empty file first
        r1 = requests.post(
            'https://www.googleapis.com/drive/v3/files',
            headers=headers,
            json=metadata,
            timeout=30
        )

        if r1.status_code not in [200, 201]:
            log.error(f"Create file failed: {r1.status_code}")
            return False

        file_id = r1.json().get('id', '')

        # Step 2: Upload content
        r2 = requests.patch(
            f'https://www.googleapis.com/upload/drive/v3/files/{file_id}?uploadType=media',
            headers={
                'Authorization': f'Bearer {token}',
                'Content-Type': mime_type
            },
            data=content.encode('utf-8'),
            timeout=60
        )

        if r2.status_code == 200:
            log.info(f"  ✅ Uploaded: {filename} (ID: {file_id})")
            return True
        else:
            log.error(f"  ❌ Content upload failed: {r2.status_code}")
            return False

    except Exception as e:
        log.error(f"Simple upload error: {e}")
        return False


if __name__ == '__main__':
    main()
