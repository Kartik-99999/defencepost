const express = require('express');
const router = express.Router();
const mongoose = require('mongoose');
const Article = require('../models/Article');
const { protect, requireAdmin, requireArticleCreator } = require('../middleware/auth');
const upload = require('../middleware/upload');
const { sanitizeContent } = require('../utils/sanitize-content');
const { articleInput, pagination, literalSearch } = require('../utils/article-input');

// ── PUBLIC ROUTES ──────────────────────────────────────

// GET /api/articles — list published articles
router.get('/', async (req, res) => {
  try {
    const { category, search, featured } = req.query;
    const paging = pagination(req.query, 10);
    if (!paging || (category !== undefined && typeof category !== 'string') || (search !== undefined && literalSearch(search) === null)) return res.status(400).json({ error: 'Invalid query parameters' });
    const { page, limit } = paging;
    const term = search ? literalSearch(search) : '';
    const query = { status: 'published' };

    if (category) query.category = category;
    if (featured === 'true') query.featured = true;
    if (term) query.$or = [
      { title: { $regex: term, $options: 'i' } },
      { excerpt: { $regex: term, $options: 'i' } },
      { tags: { $in: [new RegExp(term, 'i')] } }
    ];

    const total = await Article.countDocuments(query);
    const articles = await Article.find(query)
      .sort({ createdAt: -1 })
      .skip((page - 1) * limit)
      .limit(Number(limit))
      .select('-content');

    res.json({ articles, total, page: Number(page), pages: Math.ceil(total / limit) });
  } catch (err) {
    res.status(500).json({ error: 'Server error' });
  }
});

// GET /api/articles/stats — site stats
router.get('/stats', async (req, res) => {
  try {
    const [total, pressReleases, totalViews] = await Promise.all([
      Article.countDocuments({ status: 'published' }),
      Article.countDocuments({ status: 'published', category: 'Press Release' }),
      Article.aggregate([{ $match: { status: 'published' } }, { $group: { _id: null, total: { $sum: '$views' } } }])
    ]);
    res.json({ articles: total, pressReleases, views: totalViews[0]?.total || 0 });
  } catch (err) {
    res.status(500).json({ error: 'Server error' });
  }
});

// GET /api/articles/:slug — single article by slug
router.get('/:slug', async (req, res) => {
  try {
    const article = await Article.findOneAndUpdate(
      { slug: req.params.slug, status: 'published' },
      { $inc: { views: 1 } },
      { new: true }
    );
    if (!article) return res.status(404).json({ error: 'Article not found' });
    const result = article.toObject();
    result.content = sanitizeContent(result.content || '');
    res.json({ article:result });
  } catch (err) {
    res.status(500).json({ error: 'Server error' });
  }
});

// ── ADMIN ROUTES (protected) ────────────────────────────

// GET /api/articles/admin/all — all articles including drafts
router.get('/admin/all', protect, requireAdmin, async (req, res) => {
  try {
    const { status, search } = req.query;
    const paging = pagination(req.query, 20);
    if (!paging || (status !== undefined && !['draft','published'].includes(status)) || (search !== undefined && literalSearch(search) === null)) return res.status(400).json({ error: 'Invalid query parameters' });
    const { page, limit } = paging;
    const query = {};
    if (status) query.status = status;
    if (search) query.title = { $regex: literalSearch(search), $options: 'i' };
    const total = await Article.countDocuments(query);
    const articles = await Article.find(query)
      .sort({ createdAt: -1 })
      .skip((page - 1) * limit)
      .limit(Number(limit))
      .select('-content');
    res.set('Cache-Control', 'no-store').json({ articles, total });
  } catch (err) {
    res.status(500).json({ error: 'Server error' });
  }
});

// Authenticated full-content export includes drafts, without changing view counts.
router.get('/admin/export', protect, requireAdmin, async (req,res,next) => {
  try {
    const paging = pagination(req.query, 20);
    if (!paging) return res.status(400).json({error:'Invalid pagination'});
    const total = await Article.countDocuments();
    const articles = await Article.find().sort({_id:1}).skip((paging.page-1)*paging.limit).limit(paging.limit).lean();
    res.set('Cache-Control','no-store').json({articles,total,pages:Math.ceil(total/paging.limit)});
  } catch(err) { next(err); }
});

// GET /api/articles/admin/:id — get single article by ID (for editing)
router.get('/admin/:id', protect, requireAdmin, async (req, res) => {
  try {
    if (!mongoose.isValidObjectId(req.params.id)) return res.status(400).json({ error: 'Invalid article ID' });
    const article = await Article.findById(req.params.id);
    if (!article) return res.status(404).json({ error: 'Not found' });
    res.set('Cache-Control', 'no-store').json({ article });
  } catch (err) {
    res.status(500).json({ error: 'Server error' });
  }
});

// POST /api/articles — create article (administrators any status; editors drafts only)
router.post('/', protect, requireArticleCreator, async (req, res) => {
  try {
    const article = await Article.create(articleInput(req.body, { forceDraftForAI: true }));
    res.status(201).json({ article });
  } catch (err) {
    res.status(err.code === 11000 ? 409 : 400).json({ error: err.code === 11000 ? 'Duplicate article' : 'Invalid article data' });
  }
});

// PUT /api/articles/:id — update article
router.put('/:id', protect, requireAdmin, async (req, res) => {
  try {
    if (!mongoose.isValidObjectId(req.params.id)) return res.status(400).json({ error: 'Invalid article ID' });
    const article = await Article.findById(req.params.id);
    if (!article) return res.status(404).json({ error: 'Not found' });
    article.set(articleInput(req.body));
    await article.save();
    res.json({ article });
  } catch (err) {
    res.status(err.code === 11000 ? 409 : 400).json({ error: err.code === 11000 ? 'Duplicate article' : 'Invalid article data' });
  }
});

// DELETE /api/articles/:id
router.delete('/:id', protect, requireAdmin, async (req, res) => {
  try {
    if (!mongoose.isValidObjectId(req.params.id)) return res.status(400).json({ error: 'Invalid article ID' });
    const deleted = await Article.findByIdAndDelete(req.params.id);
    if (!deleted) return res.status(404).json({ error: 'Not found' });
    res.json({ message: 'Article deleted' });
  } catch (err) {
    res.status(500).json({ error: 'Server error' });
  }
});

// POST /api/articles/upload-image
router.post('/upload-image', protect, requireAdmin, upload.single('image'), (req, res) => {
  if (!req.file) return res.status(400).json({ error: 'No file uploaded' });
  res.json({ url: `/uploads/${req.file.filename}` });
});

module.exports = router;
