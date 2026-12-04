"""Deterministic pipeline tests. No network, no model calls, no backend."""
import json
import os
import sys
import tempfile
import unittest
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', 'articles'))
sys.path.insert(0, os.path.join(HERE, '..', 'extras'))

from article_writer import (  # noqa: E402
    _parse_article_json, validate_article)
from india_filter import attach_evidence, get_trending_context  # noqa: E402
from gemini_utils import is_rate_limit_error, parse_retry_delay  # noqa: E402
from cleanup_articles import (  # noqa: E402
    find_placeholder_and_thin, jaccard, similar_pairs, title_tokens)
from publisher import title_matches  # noqa: E402
from social_poster import (  # noqa: E402
    already_posted, load_posted, mark_posted, save_posted,
    format_telegram_message, format_twitter_message)
from backup import create_backup_files  # noqa: E402


def _valid_article(**over):
    base = {'title': 'T', 'content': '<p>' + 'x' * 600 + '</p>',
            'excerpt': 'E', 'category': 'Military'}
    base.update(over)
    return base


class WriterTests(unittest.TestCase):
    def test_parse_strips_fences(self):
        self.assertEqual(_parse_article_json('```json\n{"a":1}\n```'), {'a': 1})
        with self.assertRaises(json.JSONDecodeError):
            _parse_article_json('{bad')

    def test_validate_accepts_good_output(self):
        self.assertEqual(validate_article(_valid_article()), [])

    def test_validate_rejects_bad_shapes(self):
        self.assertTrue(validate_article(_valid_article(category='Nope')))
        self.assertTrue(validate_article(_valid_article(title='x' * 201)))
        self.assertTrue(validate_article(_valid_article(content='  ')))
        self.assertTrue(validate_article(_valid_article(tags=['x'] * 21)))
        self.assertTrue(validate_article(_valid_article(faqs=[{'question': 'q'}])))
        self.assertTrue(validate_article(_valid_article(seoScore=101)))
        self.assertTrue(validate_article('nope'))


class IndiaFilterTests(unittest.TestCase):
    def test_attach_keeps_traceable_evidence_only(self):
        articles = [
            {'title': 'A', 'source': 'S', 'url': 'https://x/1',
             'description': 'D', 'published': '2026-01-01'},
            {'title': 'B', 'source': 'S', 'url': 'http://plain/2',
             'description': 'D', 'published': ''},
        ]
        topics = [{'original_headline': 'a'}, {'original_headline': 'b'},
                  {'original_headline': 'missing'}, 'junk']
        out = attach_evidence(topics, articles)
        self.assertEqual(len(out), 1)
        ev = out[0]['sourceEvidence'][0]
        self.assertEqual(
            sorted(ev), ['description', 'published', 'source', 'title', 'url'])

    def test_trending_context_counts_words(self):
        arts = [{'title': 'Tejas fighter jet deal'},
                {'title': 'Tejas squadron update'}]
        self.assertIn('tejas', get_trending_context(arts))


class GeminiUtilsTests(unittest.TestCase):
    def test_retry_delay_parsing(self):
        self.assertEqual(
            parse_retry_delay('retry_delay { seconds: 34 }'), 34)
        self.assertEqual(parse_retry_delay('retry in 12.5s'), 12)
        self.assertIsNone(parse_retry_delay('boom'))

    def test_rate_limit_detection(self):
        self.assertTrue(is_rate_limit_error(Exception('429 quota exceeded')))
        self.assertFalse(is_rate_limit_error(Exception('400 bad request')))


class CleanupTests(unittest.TestCase):
    def test_tokens_and_jaccard(self):
        self.assertIn('tejas', title_tokens('Tejas deal of India'))
        self.assertEqual(jaccard(set(), {'a'}), 0.0)
        self.assertGreater(jaccard({'a', 'b'}, {'a', 'b', 'c'}), 0.4)

    def test_placeholder_and_thin(self):
        arts = [{'slug': 'welcome-to-defencepostin', 'title': 'x'},
                {'slug': 'ok', 'title': 'y', 'readTime': 1, 'excerpt': 'short'},
                {'slug': 'fine', 'title': 'z', 'readTime': 9,
                 'excerpt': 'x' * 100}]
        placeholders, thin = find_placeholder_and_thin(arts)
        self.assertEqual([a['slug'] for a in placeholders],
                         ['welcome-to-defencepostin'])
        self.assertEqual([a['slug'] for a in thin], ['ok'])

    def test_similar_pairs_ranks_overlap(self):
        arts = [{'slug': 'a', 'title': 'Tejas fighter squadron deal'},
                {'slug': 'b', 'title': 'Tejas fighter squadron update'},
                {'slug': 'c', 'title': 'Navy submarine refit schedule'}]
        pairs = similar_pairs(arts, threshold=0.2)
        self.assertEqual({pairs[0][1]['slug'], pairs[0][2]['slug']},
                         {'a', 'b'})


class PublisherTests(unittest.TestCase):
    def test_title_matches_exact_casefold(self):
        self.assertTrue(title_matches([{'title': '  Tejas Deal '}],
                                      'tejas deal'))
        self.assertFalse(title_matches([{'title': 'Tejas Deal X'}],
                                       'tejas deal'))
        self.assertFalse(title_matches([], 'tejas deal'))


class PosterStateTests(unittest.TestCase):
    def test_mark_skip_and_prune(self):
        state = mark_posted({}, 'id1', 'telegram')
        self.assertTrue(already_posted(state, 'id1', 'telegram'))
        self.assertFalse(already_posted(state, 'id1', 'twitter'))
        self.assertFalse(already_posted(state, '', 'telegram'))
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, 'posted.json')
            save_posted(state, path)
            self.assertTrue(already_posted(
                load_posted(path), 'id1', 'telegram'))
            stale = {'old': {'telegram': True, 'at': '2000-01-01T00:00:00'}}
            save_posted(stale, path)
            self.assertEqual(load_posted(path), {})
        self.assertEqual(load_posted('/nonexistent/posted.json'), {})

    def test_message_bounds(self):
        article = {'title': 'T' * 300, 'excerpt': 'E', 'category': 'Naval',
                   'author': 'A', 'slug': 's', 'readTime': 9,
                   'tags': ['a b', 'c-d']}
        self.assertIn('/article/s', format_telegram_message(article))
        self.assertLessEqual(len(format_twitter_message(article)), 280)


class BackupTests(unittest.TestCase):
    def test_html_backup_escapes_content(self):
        articles = [{'title': '<script>x</script>', 'category': 'C',
                     'author': 'A', 'createdAt': '2026-01-01', 'readTime': 3,
                     'tags': ['<b>'], 'excerpt': '<i>E</i>',
                     'content': '<img src=x onerror=alert(1)>'}]
        backed_json, backed_html = create_backup_files(articles)
        self.assertIn('<script>x</script>', backed_json)  # raw data kept
        self.assertNotIn('<script>', backed_html)
        self.assertNotIn('<img src=x', backed_html)
        self.assertIn('&lt;script&gt;', backed_html)
        self.assertIn('&lt;img', backed_html)

    def test_fetch_all_articles_rejects_partial_export(self):
        import backup as backup_mod
        seen = {'n': 0}

        def fake_get(url, headers=None, timeout=None):
            seen['n'] += 1
            pages = {
                1: {'total': 2, 'pages': 2,
                    'articles': [{'_id': 'a', 'content': 'x'}]},
                2: {'total': 2, 'pages': 2,
                    'articles': [{'_id': 'a'}]},  # dup id, no content
            }
            resp = mock.Mock()
            resp.json.return_value = pages[seen['n']]
            return resp

        with mock.patch.object(backup_mod.requests, 'post') as mock_post, \
                mock.patch.object(backup_mod.requests, 'get',
                                  side_effect=fake_get):
            mock_post.return_value.json.return_value = {'token': 't'}
            with self.assertRaises(RuntimeError):
                backup_mod.fetch_all_articles()


if __name__ == '__main__':
    unittest.main()
