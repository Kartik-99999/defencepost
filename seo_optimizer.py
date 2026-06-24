"""
seo_optimizer.py
Advanced on-page SEO tooling for DefencePost.in articles.

Pure-Python (no extra dependencies). Provides:
  - analyze(article)                      -> SEO score (0-100) + per-check report
  - build_structured_data(article, ...)   -> JSON-LD (NewsArticle + FAQPage + Breadcrumb)
  - optimize(article, topic, site_url)    -> enrich article with SEO fields + score

Goal: maximise the chance of ranking in Google Search and Google News / Top Stories
by enforcing title / meta / keyword / heading / FAQ / structured-data best practices.

The module is intentionally dependency-free so it can run anywhere the rest of the
automation runs (GitHub Actions) without touching requirements.txt.
"""

from __future__ import annotations

import re
import json
import html
import logging
from datetime import datetime, timezone

log = logging.getLogger(__name__)

# ── SITE / BRAND DEFAULTS ──────────────────────────────────────────
SITE_NAME = "DefencePost"
SITE_URL = "https://www.defencepost.live"
LOGO_URL = "https://www.defencepost.live/favicon.png"
PUBLISHER_TWITTER = "@DefencePostIN"

# ── SEO THRESHOLDS (Google-aligned heuristics) ─────────────────────
TITLE_MIN, TITLE_MAX = 40, 65          # px-safe title length (~600px)
META_MIN, META_MAX = 120, 160          # meta description sweet spot
MIN_WORDS = 900                        # min body length to compete
KW_DENSITY_MIN, KW_DENSITY_MAX = 0.4, 2.8   # focus-keyword density (%)
READABILITY_MIN = 45.0                 # Flesch reading ease floor
MIN_FAQS = 2                           # FAQs needed for FAQPage rich result
MIN_TAKEAWAYS = 3

_TAG_RE = re.compile(r"<[^>]+>")
_H2_RE = re.compile(r"<h2[^>]*>(.*?)</h2>", re.IGNORECASE | re.DOTALL)
_WORD_RE = re.compile(r"[A-Za-z]+")
_VOWEL_GROUP_RE = re.compile(r"[aeiouy]+", re.IGNORECASE)


# ════════════════════════════════════════════════════════════════════
#  TEXT HELPERS
# ════════════════════════════════════════════════════════════════════
def strip_html(text: str) -> str:
    """Remove HTML tags and unescape entities -> plain text."""
    if not text:
        return ""
    return html.unescape(_TAG_RE.sub(" ", text)).strip()


def _words(text: str) -> list:
    return _WORD_RE.findall(text)


def _sentences(text: str) -> list:
    parts = re.split(r"[.!?]+", text)
    return [p for p in (s.strip() for s in parts) if p]


def _syllables(word: str) -> int:
    """Heuristic syllable counter (good enough for readability scoring)."""
    word = word.lower()
    groups = _VOWEL_GROUP_RE.findall(word)
    count = len(groups)
    if word.endswith("e") and count > 1:   # silent trailing 'e'
        count -= 1
    return max(1, count)


def flesch_reading_ease(text: str) -> float:
    """
    Flesch Reading Ease: 0 (hard) .. 100 (easy).
    206.835 - 1.015*(words/sentences) - 84.6*(syllables/word)
    """
    words = _words(text)
    sentences = _sentences(text)
    if not words or not sentences:
        return 0.0
    syll = sum(_syllables(w) for w in words)
    score = (206.835
             - 1.015 * (len(words) / len(sentences))
             - 84.6 * (syll / len(words)))
    return round(max(0.0, min(100.0, score)), 1)


def keyword_density(text: str, keyword: str) -> float:
    """Percentage of the body that is the focus keyword phrase."""
    words = _words(text)
    if not words or not keyword:
        return 0.0
    kw = re.escape(keyword.strip().lower())
    occurrences = len(re.findall(rf"\b{kw}\b", text.lower()))
    return round((occurrences * max(1, len(keyword.split()))) / len(words) * 100, 2)


def slugify(text: str) -> str:
    text = re.sub(r"<[^>]+>", "", text or "").lower()
    text = re.sub(r"[^a-z0-9\s-]", "", text)
    text = re.sub(r"[\s-]+", "-", text).strip("-")
    return text[:75]


def _truncate(text: str, limit: int) -> str:
    """Truncate on a word boundary without cutting mid-word."""
    text = " ".join((text or "").split())
    if len(text) <= limit:
        return text
    cut = text[:limit].rsplit(" ", 1)[0].rstrip(",.;:- ")
    return cut


# ════════════════════════════════════════════════════════════════════
#  SEO ANALYSIS / SCORING
# ════════════════════════════════════════════════════════════════════
def analyze(article: dict) -> dict:
    """
    Score an article 0-100 against on-page SEO best practices.
    Returns {score, grade, checks[], passed[], failed[], recommendations[]}.
    """
    content = article.get("content", "") or ""
    plain = strip_html(content)
    plain_lower = plain.lower()
    words = _words(plain)
    word_count = len(words)

    seo_title = (article.get("metaTitle") or article.get("title") or "")
    meta_desc = (article.get("metaDescription") or article.get("excerpt") or "")
    focus = (article.get("focusKeyword") or "").strip().lower()
    h2s = [strip_html(h).lower() for h in _H2_RE.findall(content)]
    first_100 = " ".join(words[:100]).lower()
    density = keyword_density(plain, focus) if focus else 0.0
    readability = flesch_reading_ease(plain)
    faqs = article.get("faqs") or []
    takeaways = article.get("keyTakeaways") or []
    # Distilled from python-seo-analyzer: heading hierarchy + image alt coverage
    inline_imgs = re.findall(r"<img\b[^>]*>", content, re.I)
    imgs_missing_alt = [t for t in inline_imgs if not re.search(r"\balt\s*=", t, re.I)]
    has_body_h1 = bool(re.search(r"<h1\b", content, re.I))

    checks = []

    def add(cid, label, passed, weight, fix):
        checks.append({
            "id": cid, "label": label, "passed": bool(passed),
            "weight": weight, "fix": None if passed else fix,
        })

    add("focus_keyword", "Focus keyword is set",
        bool(focus), 5, "Set a focusKeyword for the article.")
    add("kw_in_title", "Focus keyword in SEO title",
        focus and focus in seo_title.lower(), 10,
        "Include the focus keyword in the SEO title, ideally near the front.")
    add("title_length", f"SEO title length {TITLE_MIN}-{TITLE_MAX} chars",
        TITLE_MIN <= len(seo_title) <= TITLE_MAX, 8,
        f"Title is {len(seo_title)} chars; aim for {TITLE_MIN}-{TITLE_MAX}.")
    add("meta_present", f"Meta description {META_MIN}-{META_MAX} chars",
        META_MIN <= len(meta_desc) <= META_MAX, 10,
        f"Meta description is {len(meta_desc)} chars; aim for {META_MIN}-{META_MAX}.")
    add("kw_in_meta", "Focus keyword in meta description",
        focus and focus in meta_desc.lower(), 6,
        "Include the focus keyword in the meta description.")
    add("kw_in_intro", "Focus keyword in first 100 words",
        focus and focus in first_100, 10,
        "Mention the focus keyword within the first paragraph.")
    add("kw_in_h2", "Focus keyword in an H2 subheading",
        focus and any(focus in h for h in h2s), 8,
        "Use the focus keyword in at least one <h2> subheading.")
    add("kw_density", f"Keyword density {KW_DENSITY_MIN}-{KW_DENSITY_MAX}%",
        KW_DENSITY_MIN <= density <= KW_DENSITY_MAX, 8,
        f"Keyword density is {density}%; aim for {KW_DENSITY_MIN}-{KW_DENSITY_MAX}%.")
    add("length", f"Body length >= {MIN_WORDS} words",
        word_count >= MIN_WORDS, 10,
        f"Article is {word_count} words; expand to {MIN_WORDS}+ for competitiveness.")
    add("headings", "At least 2 H2 subheadings",
        len(h2s) >= 2, 5, "Break the article into 2+ <h2> sections.")
    add("internal_link", "Has an internal link",
        ("defencepost" in content.lower() or "/category/" in content or "/article/" in content),
        6, "Add an internal link (e.g. to the category page).")
    add("external_link", "Has an outbound authority link",
        bool(re.search(r"href=['\"]https?://(?!www\.defencepost|defencepost)", content, re.I)),
        4, "Cite an authoritative external source with a link.")
    add("image_alt", "Cover image has alt text",
        bool((article.get("coverImageAlt") or "").strip()), 4,
        "Provide descriptive alt text for the cover image.")
    add("inline_img_alt", "Inline images have alt text",
        not imgs_missing_alt, 3,
        f"{len(imgs_missing_alt)} inline <img> tag(s) missing alt text.")
    add("single_h1", "No stray <h1> in body (headline is the H1)",
        not has_body_h1, 3,
        "Remove <h1> from the body; the article headline is already the page H1.")
    add("faqs", f"Has >= {MIN_FAQS} FAQs (rich results)",
        len(faqs) >= MIN_FAQS, 8,
        f"Add >= {MIN_FAQS} FAQ items to qualify for FAQ rich results.")
    add("takeaways", f"Has >= {MIN_TAKEAWAYS} key takeaways",
        len(takeaways) >= MIN_TAKEAWAYS, 4,
        f"Add >= {MIN_TAKEAWAYS} key takeaways (featured-snippet bait).")
    add("readability", f"Readability >= {READABILITY_MIN}",
        readability >= READABILITY_MIN, 4,
        f"Flesch score {readability}; simplify sentences to improve readability.")

    earned = sum(c["weight"] for c in checks if c["passed"])
    total = sum(c["weight"] for c in checks)
    score = round(earned / total * 100) if total else 0

    grade = ("A" if score >= 90 else "B" if score >= 75 else
             "C" if score >= 60 else "D" if score >= 40 else "F")

    return {
        "score": score,
        "grade": grade,
        "word_count": word_count,
        "readability": readability,
        "keyword_density": density,
        "checks": checks,
        "passed": [c["label"] for c in checks if c["passed"]],
        "failed": [c["label"] for c in checks if not c["passed"]],
        "recommendations": [c["fix"] for c in checks if not c["passed"]],
    }


# ════════════════════════════════════════════════════════════════════
#  STRUCTURED DATA (JSON-LD)
# ════════════════════════════════════════════════════════════════════
def build_structured_data(article: dict, site_url: str = SITE_URL,
                          slug: str | None = None) -> list:
    """
    Build Schema.org JSON-LD: NewsArticle + BreadcrumbList (+ FAQPage if FAQs).
    Returns a list of dicts (a JSON-LD graph). URLs are best-effort at generation
    time; the frontend rebuilds these with the final slug + real timestamps.
    """
    site_url = site_url.rstrip("/")
    slug = slug or slugify(article.get("title", ""))
    article_url = f"{site_url}/article/{slug}"
    category = article.get("category", "Military")
    now_iso = datetime.now(timezone.utc).isoformat()
    keywords = article.get("keywords") or article.get("tags") or []

    news = {
        "@context": "https://schema.org",
        "@type": "NewsArticle",
        "headline": _truncate(article.get("metaTitle") or article.get("title", ""), 110),
        "description": article.get("metaDescription") or article.get("excerpt", ""),
        "articleSection": category,
        "keywords": ", ".join(keywords),
        "wordCount": len(_words(strip_html(article.get("content", "")))),
        "inLanguage": "en-IN",
        "datePublished": article.get("createdAt") or now_iso,
        "dateModified": article.get("updatedAt") or now_iso,
        "mainEntityOfPage": {"@type": "WebPage", "@id": article_url},
        "author": {"@type": "Person", "name": article.get("author", "DefencePost Desk")},
        "publisher": {
            "@type": "Organization",
            "name": SITE_NAME,
            "logo": {"@type": "ImageObject", "url": LOGO_URL},
        },
    }
    if article.get("coverImage"):
        news["image"] = [article["coverImage"]]

    breadcrumb = {
        "@context": "https://schema.org",
        "@type": "BreadcrumbList",
        "itemListElement": [
            {"@type": "ListItem", "position": 1, "name": "Home", "item": site_url},
            {"@type": "ListItem", "position": 2, "name": category,
             "item": f"{site_url}/category/{category.replace(' ', '%20')}"},
            {"@type": "ListItem", "position": 3,
             "name": _truncate(article.get("title", ""), 90), "item": article_url},
        ],
    }

    graph = [news, breadcrumb]

    faqs = article.get("faqs") or []
    if len(faqs) >= 1:
        graph.append({
            "@context": "https://schema.org",
            "@type": "FAQPage",
            "mainEntity": [
                {
                    "@type": "Question",
                    "name": f.get("question", ""),
                    "acceptedAnswer": {"@type": "Answer", "text": f.get("answer", "")},
                }
                for f in faqs if f.get("question") and f.get("answer")
            ],
        })

    return graph


# ════════════════════════════════════════════════════════════════════
#  OPTIMIZE — fill gaps, normalise, score
# ════════════════════════════════════════════════════════════════════
def _ensure_internal_link(article: dict) -> None:
    """Append an internal category link if the body has no internal link."""
    content = article.get("content", "") or ""
    if "/category/" in content or "/article/" in content:
        return
    category = article.get("category", "Military")
    link = (f"<p><em>DefencePost covers Indian defence and strategic affairs. "
            f"Read more in our <a href='/category/{category}'>{category}</a> section.</em></p>")
    # Avoid duplicating the existing closing line if present.
    article["content"] = re.sub(
        r"<p><em>DefencePost\.in covers.*?</em></p>\s*$", "", content, flags=re.I | re.S
    ).rstrip() + link


def optimize(article: dict, topic: dict | None = None,
             site_url: str = SITE_URL) -> dict:
    """
    Enrich an article with advanced SEO fields, then attach an SEO score report.
    Safe to call on both AI-generated and manually-written articles.
    """
    topic = topic or {}
    article = dict(article)  # shallow copy

    title = article.get("title", "")
    excerpt = article.get("excerpt", "")
    tags = article.get("tags") or []

    # 1) Focus keyword: explicit -> topic keyword -> first tag -> title head
    focus = (article.get("focusKeyword")
             or (topic.get("keywords") or [None])[0]
             or (tags[0] if tags else None)
             or " ".join(title.split()[:4]))
    article["focusKeyword"] = (focus or "").strip()

    # 2) Secondary / merged keyword set (focus + secondary + tags + topic kw)
    secondary = article.get("secondaryKeywords") or []
    merged, seen = [], set()
    for kw in [article["focusKeyword"], *secondary, *tags, *(topic.get("keywords") or [])]:
        k = (kw or "").strip()
        if k and k.lower() not in seen:
            seen.add(k.lower())
            merged.append(k)
    article["keywords"] = merged

    # 3) SEO title (<= TITLE_MAX). Prefer model value, else derive from title.
    seo_title = (article.get("metaTitle") or "").strip()
    if not (TITLE_MIN <= len(seo_title) <= TITLE_MAX):
        base = _truncate(title, TITLE_MAX - len(" | " + SITE_NAME))
        candidate = f"{base} | {SITE_NAME}"
        seo_title = candidate if len(candidate) <= TITLE_MAX else _truncate(title, TITLE_MAX)
    article["metaTitle"] = seo_title

    # 4) Meta description (<= META_MAX) with keyword if possible.
    meta_desc = (article.get("metaDescription") or "").strip()
    if not meta_desc:
        meta_desc = excerpt or strip_html(article.get("content", ""))
    if len(meta_desc) > META_MAX:
        meta_desc = _truncate(meta_desc, META_MAX)
    article["metaDescription"] = meta_desc

    # 5) Cover image alt text
    if not (article.get("coverImageAlt") or "").strip():
        kw = article["focusKeyword"] or title
        article["coverImageAlt"] = _truncate(f"{kw} — {SITE_NAME}", 120)

    # 6) Normalise FAQs / takeaways shape
    faqs = []
    for f in (article.get("faqs") or []):
        if isinstance(f, dict) and f.get("question") and f.get("answer"):
            faqs.append({"question": str(f["question"]).strip(),
                         "answer": strip_html(str(f["answer"])).strip()})
    article["faqs"] = faqs
    article["keyTakeaways"] = [strip_html(str(t)).strip()
                               for t in (article.get("keyTakeaways") or []) if str(t).strip()]

    # 7) Ensure an internal link exists in the body
    _ensure_internal_link(article)

    # 8) Score + structured data (for logging / validation)
    report = analyze(article)
    article["seoScore"] = report["score"]
    article["_seoReport"] = report
    article["_structuredData"] = build_structured_data(article, site_url=site_url)

    return article


def report_summary(report: dict) -> str:
    """One-line human-readable summary for logs."""
    return (f"SEO score {report['score']}/100 (grade {report['grade']}) | "
            f"{len(report['passed'])} passed, {len(report['failed'])} to improve | "
            f"{report['word_count']} words | readability {report['readability']} | "
            f"kw density {report['keyword_density']}%")
