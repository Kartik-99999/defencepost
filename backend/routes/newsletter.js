const express = require('express');
const router = express.Router();
const rateLimit = require('express-rate-limit');
const Subscriber = require('../models/Subscriber');
const Article = require('../models/Article');
const mongoose = require('mongoose');
const validEmail = v => typeof v === 'string' && v.length <= 254 && /^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(v.trim());
const validText = (v,max) => typeof v === 'string' && v.trim().length > 0 && v.length <= max;
const Comment = require('../models/Comment');
const { protect, requireAdmin } = require('../middleware/auth');
const { pagination } = require('../utils/article-input');

const writeLimit = (max) => rateLimit({ windowMs: 15 * 60 * 1000, max, message: { error: 'Too many requests' } });

// ── NEWSLETTER ──────────────────────────────────────────

// POST /api/newsletter/subscribe — same success response whether new or
// already subscribed, so the endpoint does not disclose membership.
router.post('/subscribe', writeLimit(30), async (req, res) => {
  try {
    const { name, email } = req.body;
    if (!validText(name,100) || !validEmail(email)) return res.status(400).json({ error: 'Name and email required' });
    const subscribed = { message: 'Subscribed successfully! Welcome to DefencePost.' };
    try {
      await Subscriber.create({ name:name.trim(), email:email.trim().toLowerCase() });
    } catch (err) {
      if (err.code !== 11000) throw err;
    }
    res.status(201).json(subscribed);
  } catch (err) {
    res.status(500).json({ error: 'Server error' });
  }
});

// GET /api/newsletter/subscribers — admin only
router.get('/subscribers', protect, requireAdmin, async (req, res) => {
  try {
    const paging = pagination(req.query, 50);
    if (!paging) return res.status(400).json({ error: 'Invalid pagination' });
    const total = await Subscriber.countDocuments({ active: true });
    const subscribers = await Subscriber.find({ active: true }).sort({ createdAt: -1 }).skip((paging.page - 1) * paging.limit).limit(paging.limit);
    res.set('Cache-Control', 'no-store').json({ subscribers, total, page: paging.page, pages: Math.ceil(total / paging.limit) });
  } catch (err) {
    res.status(500).json({ error: 'Server error' });
  }
});

// ── COMMENTS ────────────────────────────────────────────

// POST /api/newsletter/comment
router.post('/comment', writeLimit(30), async (req, res) => {
  try {
    const { articleId, name, email, content } = req.body;
    if (typeof articleId !== 'string' || !mongoose.isValidObjectId(articleId) || !validText(name,100) || !validEmail(email) || !validText(content,1000)) {
      return res.status(400).json({ error: 'All fields required' });
    }
    if (!await Article.exists({_id:articleId,status:'published'})) return res.status(404).json({error:'Article not found'});
    const comment = await Comment.create({ article:articleId, name:name.trim(), email:email.trim().toLowerCase(), content:content.trim() });
    res.status(201).json({ message: 'Comment submitted. Pending approval.', comment: { _id: comment._id } });
  } catch (err) {
    res.status(500).json({ error: 'Server error' });
  }
});

// GET /api/newsletter/comments/:articleId — approved comments for article
router.get('/comments/:articleId', async (req, res) => {
  try {
    if (!mongoose.isValidObjectId(req.params.articleId)) return res.status(400).json({error:'Invalid article ID'});
    const comments = await Comment.find({ article: req.params.articleId, approved: true }).select('_id name content createdAt').sort({ createdAt: -1 });
    res.json({ comments });
  } catch (err) {
    res.status(500).json({ error: 'Server error' });
  }
});

// GET /api/newsletter/comments — admin: all pending comments
router.get('/comments', protect, requireAdmin, async (req, res) => {
  try {
    const comments = await Comment.find({ approved: false }).populate('article', 'title slug').sort({ createdAt: -1 });
    res.set('Cache-Control', 'no-store').json({ comments });
  } catch (err) {
    res.status(500).json({ error: 'Server error' });
  }
});

// PUT /api/newsletter/comments/:id/approve — admin approve comment
router.put('/comments/:id/approve', protect, requireAdmin, async (req, res) => {
  try {
    if (!mongoose.isValidObjectId(req.params.id)) return res.status(400).json({ error: 'Invalid comment ID' });
    const comment = await Comment.findByIdAndUpdate(req.params.id, { approved: true }, { new: true });
    if (!comment) return res.status(404).json({ error: 'Not found' });
    res.json({ comment });
  } catch (err) {
    res.status(500).json({ error: 'Server error' });
  }
});

// DELETE /api/newsletter/comments/:id
router.delete('/comments/:id', protect, requireAdmin, async (req, res) => {
  try {
    if (!mongoose.isValidObjectId(req.params.id)) return res.status(400).json({ error: 'Invalid comment ID' });
    const deleted = await Comment.findByIdAndDelete(req.params.id);
    if (!deleted) return res.status(404).json({ error: 'Not found' });
    res.json({ message: 'Comment deleted' });
  } catch (err) {
    res.status(500).json({ error: 'Server error' });
  }
});

module.exports = router;
