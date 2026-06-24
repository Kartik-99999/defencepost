"""
article_writer.py
Writes full SEO-optimised defence articles using
Google Gemini API (completely FREE)
"""

import json
import logging
import re
import google.generativeai as genai

from gemini_utils import generate_with_retry

log = logging.getLogger(__name__)

# Updated with HTML safety rules + advanced on-page SEO rules
SYSTEM_INSTRUCTION = """You are a senior defence journalist AND an expert SEO content strategist writing for DefencePost.in — India's premier independent defence journalism platform.
Current Date: May 9, 2026.

Your writing style:
- Authoritative, analytical, deeply informed
- Written from India's strategic perspective
- Proper military terminology and technical accuracy
- Target word count: 1100-1500 words (long-form ranks better; never pad with fluff)
- SEO optimised with natural keyword integration (write for humans first, search engines second)

ADVANCED ON-PAGE SEO RULES — FOLLOW EVERY ONE:
- Place the focus keyword in the very FIRST sentence of the article.
- Use the focus keyword (or a close variant) in at least ONE <h2> subheading.
- Keep focus-keyword density natural at roughly 0.5%-2.5% — never keyword-stuff.
- Use related/LSI keywords and entities (weapon systems, agencies, places) throughout.
- Add ONE internal link to the category page: <a href='/category/CATEGORY'>CATEGORY</a>.
- Add ONE outbound link to a high-authority source (e.g. official MoD/PIB/Reuters) using <a href='https://...'>.
- Use short paragraphs (2-4 sentences) and descriptive <h2>/<h3> subheadings for scannability.

FORMATTING RULES — VERY IMPORTANT:
- Use HTML tags: <p>, <h2>, <h3>, <ul>, <li>, <strong>, <a>
- Do NOT use markdown (no # ## ### * ** -)
- Every major section needs an <h2> heading
- Bold important terms: <strong>term</strong>
- Wrap every paragraph in <p></p>
- CRITICAL: Use single quotes for ALL HTML attributes (e.g., <a href='/category/Naval'>) to avoid breaking JSON strings."""

ARTICLE_PROMPT = """Write a comprehensive, SEO-optimised defence article for DefencePost.in.

TOPIC: {title}
CATEGORY: {category}
INDIA ANGLE: {india_relevance}
ORIGINAL NEWS: {original_headline}
ARTICLE APPROACH: {article_angle}
KEYWORDS TO INCLUDE: {keywords}

Write:
1. Full article body in HTML (1100-1500 words)
2. Use <h2> for main sections, <h3> for subsections
3. Put the focus keyword in the first sentence and in at least one <h2>
4. Bold all weapons systems, technical terms, organisation names
5. Include specific facts, figures, capabilities, ranges
6. Analyse implications for India throughout
7. Add one internal link <a href='/category/{category}'>{category}</a> and one outbound authority link
8. End article with: <p><em>DefencePost.in covers Indian defence and strategic affairs. Read more in our {category} section.</em></p>

Respond ONLY in this exact JSON format:
{{
  "title": "Full compelling headline (max 100 chars)",
  "metaTitle": "SEO title with focus keyword near the front (45-60 chars)",
  "metaDescription": "Compelling meta description with the focus keyword (120-158 chars)",
  "focusKeyword": "the single primary keyword phrase to rank for",
  "secondaryKeywords": ["related keyword 1", "related keyword 2", "related keyword 3"],
  "content": "<h2>First Section</h2><p>Content here...</p>",
  "excerpt": "Short summary shown on article cards (under 160 chars)",
  "coverImageAlt": "Descriptive alt text for the cover image including the focus keyword",
  "keyTakeaways": ["takeaway 1", "takeaway 2", "takeaway 3", "takeaway 4"],
  "faqs": [
    {{"question": "A real question users search on Google?", "answer": "A concise 1-3 sentence answer."}},
    {{"question": "Second likely search question?", "answer": "A concise answer."}},
    {{"question": "Third likely search question?", "answer": "A concise answer."}}
  ],
  "author": "Kartik Bhardwaj",
  "tags": ["tag1", "tag2", "tag3", "tag4", "tag5"],
  "readTime": 7,
  "category": "{category}",
  "status": "published",
  "featured": false
}}"""


def write_article(topic: dict, gemini_api_key: str) -> dict | None:
    """
    Write full article using Gemini 1.5 Flash (free) with JSON Mode
    """
    if not gemini_api_key:
        log.error("No Gemini API key")
        return None

    if not topic.get('title'):
        log.error("No title in topic")
        return None

    # Configure Gemini
    genai.configure(api_key=gemini_api_key)
    model = genai.GenerativeModel(
        model_name='gemini-2.5-flash',
        system_instruction=SYSTEM_INSTRUCTION
    )

    prompt = ARTICLE_PROMPT.format(
        title=topic.get('title', ''),
        category=topic.get('category', 'Military'),
        india_relevance=topic.get('india_relevance', ''),
        original_headline=topic.get('original_headline', ''),
        article_angle=topic.get('article_angle', 'India strategic perspective'),
        keywords=', '.join(topic.get('keywords', []))
    )

    try:
        log.info(f"Writing article with Gemini: {topic['title'][:60]}...")

        # THE FIX: Added 'response_mime_type' for strict JSON Mode.
        # 8192 tokens gives headroom for the longer body + FAQs + takeaways.
        # generate_with_retry handles free-tier 429 rate limits with backoff.
        response = generate_with_retry(
            model,
            prompt,
            generation_config={
                'temperature': 0.7,
                'max_output_tokens': 8192,
                'response_mime_type': 'application/json',
            }
        )

        response_text = response.text.strip()

        # Clean markdown fences if Gemini still includes them despite JSON mode
        response_text = re.sub(r'^```json\s*', '', response_text)
        response_text = re.sub(r'^```\s*', '', response_text)
        response_text = re.sub(r'\s*```$', '', response_text)
        response_text = response_text.strip()

        # Parse JSON
        try:
            article = json.loads(response_text)

            # Validate required fields
            required = ['title', 'content', 'excerpt', 'category']
            missing = [f for f in required if not article.get(f)]
            if missing:
                log.error(f"Missing fields: {missing}")
                return None

            # Add defaults
            article.setdefault('author', 'Kartik Bhardwaj')
            article.setdefault('status', 'published')
            article.setdefault('featured', False)

            # SEO field defaults (seo_optimizer.optimize() fills any gaps later)
            article.setdefault('metaTitle', '')
            article.setdefault('metaDescription', '')
            article.setdefault('focusKeyword', '')
            article.setdefault('secondaryKeywords', [])
            article.setdefault('coverImageAlt', '')
            article.setdefault('keyTakeaways', [])
            article.setdefault('faqs', [])

            # Calculate read time
            word_count = len(re.sub(r'<[^>]+>', '', article.get('content', '')).split())
            article['readTime'] = article.get('readTime') or max(1, word_count // 200)

            log.info(f"✅ Article written successfully")
            return article

        except json.JSONDecodeError as e:
            log.error(f"JSON parse error: {e}")
            log.error(f"Raw response preview: {response_text[:300]}...")
            return None

    except Exception as e:
        log.error(f"Gemini article writing error: {e}")
        return None
