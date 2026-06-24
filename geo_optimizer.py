"""
geo_optimizer.py
Generative Engine Optimization (GEO) tooling for DefencePost articles.

GOAL: maximise the chance of being *cited* by AI answer engines — ChatGPT,
Gemini, Claude, Perplexity, Google AI Overviews. That is a different objective
from ranking blue links (classic SEO), so this module scores different signals.

Techniques distilled from the top GEO repositories / research:
  • "GEO: Generative Engine Optimization" — Aggarwal et al., KDD 2024
    (arXiv:2311.09735, repo GEO-optim/GEO). Across a large benchmark, the
    highest-impact, statistically-significant tactics were:
        1. STATISTICS ADDITION   2. CITE SOURCES   3. QUOTATION ADDITION
    each lifting visibility ~30-40%. Notably, KEYWORD STUFFING did NOT help
    (so, unlike SEO, this module deliberately does not reward keyword density).
  • krillinai/GEO guide — evidence-driven content, entity modelling, structured
    Q&A, semantic clarity, and the "Trust Density" metric (verifiable data points
    per 1,000 words; ~3.8/1k is a healthy target).
  • Yext 2025 study — ~86% of AI citations come from brand-managed, well-
    structured sources, underscoring structure + verifiable facts.

Pure-Python, no extra dependencies. Mirrors seo_optimizer's API so it can be
wired into the pipeline the same way:
  • analyze(article)               -> GEO score (0-100) + checks + metrics
  • optimize(article, topic, ...)   -> enrich (aiSummary) + attach geoScore
  • build_llms_txt(...)             -> generate an llms.txt for AI crawlers
  • report_summary(report)          -> one-line log summary
"""

from __future__ import annotations

import re
import html
import logging

log = logging.getLogger(__name__)

# ── THRESHOLDS (tuned to the GEO research) ─────────────────────────
MIN_STATISTICS = 5           # quantitative data points in the body
MIN_QUOTES = 1               # at least one quotation / attributed statement
MIN_ENTITIES = 8             # distinct named entities (entity modelling)
MIN_FAQS = 2                 # structured Q&A for prompt-style retrieval
TRUST_DENSITY_TARGET = 4.0   # verifiable data points per 1,000 words
READABILITY_MIN = 45.0       # semantic clarity floor (Flesch)
MAX_PARAGRAPH_WORDS = 120    # self-contained, extractable passages

# Domains AI engines tend to treat as authoritative (extensible per niche).
AUTHORITY_HINTS = (
    ".gov", ".mil", ".edu", ".int", ".gov.in", ".nic.in", "pib.gov", "mod.gov",
    "drdo", "isro", "reuters.com", "apnews.com", "bbc.", "janes.com", "sipri.org",
    "nato.int", "un.org", "idsa.in", "orfonline.org", "wikipedia.org",
)

_TAG_RE = re.compile(r"<[^>]+>")
_NUMBER_RE = re.compile(r"\b\d[\d,]*(?:\.\d+)?\s?%?\b")
_PROPER_RE = re.compile(r"\b[A-Z][a-zA-Z0-9.&-]+(?:\s+[A-Z][a-zA-Z0-9.&-]+)*\b")
_HREF_RE = re.compile(r"href=['\"](https?://[^'\"]+)['\"]", re.I)
_PARA_RE = re.compile(r"<p\b[^>]*>(.*?)</p>", re.I | re.S)
_VOWEL_RE = re.compile(r"[aeiouy]+", re.I)


# ════════════════════════════════════════════════════════════════════
#  TEXT HELPERS (self-contained so the module works standalone)
# ════════════════════════════════════════════════════════════════════
def strip_html(text: str) -> str:
    if not text:
        return ""
    return html.unescape(_TAG_RE.sub(" ", text)).strip()


def _words(text: str) -> list:
    return re.findall(r"[A-Za-z]+", text)


def _sentences(text: str) -> list:
    return [s for s in (p.strip() for p in re.split(r"[.!?]+", text)) if s]


def _syllables(word: str) -> int:
    groups = _VOWEL_RE.findall(word.lower())
    count = len(groups)
    if word.lower().endswith("e") and count > 1:
        count -= 1
    return max(1, count)


def flesch_reading_ease(text: str) -> float:
    words, sents = _words(text), _sentences(text)
    if not words or not sents:
        return 0.0
    syll = sum(_syllables(w) for w in words)
    score = 206.835 - 1.015 * (len(words) / len(sents)) - 84.6 * (syll / len(words))
    return round(max(0.0, min(100.0, score)), 1)


# ════════════════════════════════════════════════════════════════════
#  SIGNAL EXTRACTION
# ════════════════════════════════════════════════════════════════════
def count_statistics(plain: str) -> int:
    """Quantitative data points: numbers, percentages, years, quantities."""
    return len(_NUMBER_RE.findall(plain))


def count_quotations(content: str, plain: str) -> int:
    """Quoted/attributed statements (GEO 'Quotation Addition')."""
    q = len(re.findall(r"<(?:blockquote|q)\b", content, re.I))
    q += len(re.findall(r'"[^"]{15,}"', plain))            # straight quotes
    q += len(re.findall(r"[\u201c][^\u201d]{15,}[\u201d]", plain))  # curly quotes
    q += len(re.findall(r"\b(?:said|according to|stated|told|noted|"
                        r"added|remarked|asserted)\b", plain, re.I))
    return q


def authority_links(content: str):
    """Return (external_links, authoritative_links) found in the body."""
    links = _HREF_RE.findall(content)
    external = [u for u in links if "defencepost" not in u.lower()]
    auth = [u for u in external if any(h in u.lower() for h in AUTHORITY_HINTS)]
    return external, auth


def count_entities(plain: str) -> int:
    """Rough distinct named-entity count (entity modelling signal)."""
    found = {m.strip() for m in _PROPER_RE.findall(plain) if len(m.strip()) > 3}
    return len(found)


def long_paragraphs(content: str) -> int:
    """Paragraphs over MAX_PARAGRAPH_WORDS (harder to extract cleanly)."""
    longs = 0
    for p in _PARA_RE.findall(content):
        if len(_words(strip_html(p))) > MAX_PARAGRAPH_WORDS:
            longs += 1
    return longs


# ════════════════════════════════════════════════════════════════════
#  GEO ANALYSIS / SCORING
# ════════════════════════════════════════════════════════════════════
def analyze(article: dict) -> dict:
    """
    Score an article 0-100 on its likelihood of being cited by AI engines.
    Returns {score, grade, metrics, checks[], passed[], failed[], recommendations[]}.
    """
    content = article.get("content", "") or ""
    plain = strip_html(content)
    word_count = max(1, len(_words(plain)))

    stats = count_statistics(plain)
    quotes = count_quotations(content, plain)
    external, auth = authority_links(content)
    entities = count_entities(plain)
    has_lists = bool(re.search(r"<(?:ul|ol|table)\b", content, re.I))
    readability = flesch_reading_ease(plain)
    faqs = article.get("faqs") or []
    takeaways = article.get("keyTakeaways") or []
    has_answer = bool(takeaways) or bool((article.get("aiSummary") or "").strip())
    has_author = bool((article.get("author") or "").strip())
    is_fresh = bool(article.get("createdAt") or article.get("updatedAt")
                    or article.get("date"))
    longs = long_paragraphs(content)

    # Trust Density = verifiable data points (stats + citations + quotes) / 1k words
    trust_density = round((stats + len(auth) + quotes) / (word_count / 1000.0), 2)

    checks = []

    def add(cid, label, passed, weight, fix):
        checks.append({"id": cid, "label": label, "passed": bool(passed),
                       "weight": weight, "fix": None if passed else fix})

    # Weights favour the GEO paper's empirically top-3 tactics.
    add("statistics", f"Has >= {MIN_STATISTICS} statistics/data points",
        stats >= MIN_STATISTICS, 14,
        f"Only {stats} data points; add concrete numbers, dates, ranges, percentages.")
    add("cite_sources", "Cites an authoritative external source",
        len(auth) >= 1 or len(external) >= 1, 14,
        "Link out to an authoritative source (MoD/PIB/Reuters/Jane's/SIPRI).")
    add("quotations", f"Has >= {MIN_QUOTES} quotation/attributed statement",
        quotes >= MIN_QUOTES, 12,
        "Add a direct quote from an official or expert ('...,' said X).")
    add("answer_first", "Has a direct answer / key takeaways up top",
        has_answer, 12,
        "Add a TL;DR or Key Takeaways block that answers the query directly.")
    add("structured_qa", f"Has >= {MIN_FAQS} FAQ items",
        len(faqs) >= MIN_FAQS, 12,
        f"Add >= {MIN_FAQS} natural-language Q&A pairs (prompt-style).")
    add("trust_density", f"Trust density >= {TRUST_DENSITY_TARGET}/1k words",
        trust_density >= TRUST_DENSITY_TARGET, 10,
        f"Trust density {trust_density}/1k; add more verifiable facts/citations.")
    add("entities", f"Rich named entities (>= {MIN_ENTITIES})",
        entities >= MIN_ENTITIES, 6,
        "Name the specific systems, agencies, people and places involved.")
    add("scannable", "Uses lists or tables (machine-parseable)",
        has_lists, 6,
        "Use a <ul>/<ol>/<table> so engines can extract structured facts.")
    add("readability", f"Readability >= {READABILITY_MIN} (semantic clarity)",
        readability >= READABILITY_MIN, 6,
        f"Flesch {readability}; shorten sentences for clearer extraction.")
    add("extractable", "No over-long paragraphs",
        longs == 0, 4,
        f"{longs} paragraph(s) over {MAX_PARAGRAPH_WORDS} words; split for clean extraction.")
    add("freshness", "Has a publish/updated date",
        is_fresh, 2, "Expose a published/updated date for freshness signals.")
    add("authorship", "Has an attributed author",
        has_author, 2, "Attribute the article to a named author.")

    earned = sum(c["weight"] for c in checks if c["passed"])
    total = sum(c["weight"] for c in checks)
    score = round(earned / total * 100) if total else 0
    grade = ("A" if score >= 90 else "B" if score >= 75 else
             "C" if score >= 60 else "D" if score >= 40 else "F")

    return {
        "score": score,
        "grade": grade,
        "metrics": {
            "word_count": word_count,
            "statistics": stats,
            "external_links": len(external),
            "authority_links": len(auth),
            "quotations": quotes,
            "entities": entities,
            "faqs": len(faqs),
            "has_lists": has_lists,
            "readability": readability,
            "trust_density": trust_density,
        },
        "checks": checks,
        "passed": [c["label"] for c in checks if c["passed"]],
        "failed": [c["label"] for c in checks if not c["passed"]],
        "recommendations": [c["fix"] for c in checks if not c["passed"]],
    }


# ════════════════════════════════════════════════════════════════════
#  OPTIMIZE — light enrichment + score
# ════════════════════════════════════════════════════════════════════
def _derive_ai_summary(article: dict) -> str:
    """A concise, directly-quotable answer engines can lift verbatim."""
    faqs = article.get("faqs") or []
    if faqs and isinstance(faqs[0], dict) and faqs[0].get("answer"):
        base = strip_html(str(faqs[0]["answer"]))
    else:
        base = strip_html(article.get("metaDescription")
                          or article.get("excerpt")
                          or article.get("content", ""))
    base = " ".join(base.split())
    return base[:300].rsplit(" ", 1)[0] if len(base) > 300 else base


def optimize(article: dict, topic: dict | None = None,
             site_url: str = "https://www.defencepost.live") -> dict:
    """
    Enrich an article for AI citability, then attach a GEO score report.
    Safe on both AI-generated and manually-written articles.
    """
    article = dict(article)

    # A direct, self-contained answer is the single most "liftable" unit for LLMs.
    if not (article.get("aiSummary") or "").strip():
        article["aiSummary"] = _derive_ai_summary(article)

    report = analyze(article)
    article["geoScore"] = report["score"]
    article["_geoReport"] = report
    return article


# ════════════════════════════════════════════════════════════════════
#  llms.txt — guide AI crawlers to your best, most citable content
# ════════════════════════════════════════════════════════════════════
def build_llms_txt(articles: list, site_name: str = "DefencePost",
                   site_url: str = "https://www.defencepost.live",
                   description: str = ("Independent Indian defence journalism — "
                                       "military, strategy, technology and geopolitics.")) -> str:
    """
    Generate an `llms.txt` (the emerging standard for AI crawlers) listing the
    site and its key articles so engines can find and cite the canonical source.
    Host it at /llms.txt.
    """
    site_url = site_url.rstrip("/")
    lines = [f"# {site_name}", "", f"> {description}", "",
             "## Articles"]
    for a in articles:
        slug = a.get("slug", "")
        title = " ".join(str(a.get("metaTitle") or a.get("title") or "").split())
        if not slug or not title:
            continue
        summary = " ".join(strip_html(a.get("metaDescription")
                                       or a.get("excerpt") or "").split())[:160]
        url = f"{site_url}/article/{slug}"
        lines.append(f"- [{title}]({url}): {summary}" if summary
                     else f"- [{title}]({url})")
    return "\n".join(lines) + "\n"


def report_summary(report: dict) -> str:
    """One-line human-readable summary for logs."""
    m = report["metrics"]
    return (f"GEO score {report['score']}/100 (grade {report['grade']}) | "
            f"{len(report['passed'])} passed, {len(report['failed'])} to improve | "
            f"stats {m['statistics']}, quotes {m['quotations']}, "
            f"citations {m['external_links']} (auth {m['authority_links']}), "
            f"FAQs {m['faqs']} | trust density {m['trust_density']}/1k")
