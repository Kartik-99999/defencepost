const express = require('express');
const router = express.Router();
const Subscriber = require('../models/Subscriber');
const Article = require('../models/Article');
const mongoose = require('mongoose');
const validEmail = v => typeof v === 'string' && v.length <= 254 && /^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(v.trim());
const validText = (v,max) => typeof v === 'string' && v.trim().length > 0 && v.length <= max;
const Comment = require('../models/Comment');
const { protect, requireAdmin } = require('../middleware/auth');

// ── NEWSLETTER ──────────────────────────────────────────

// POST /api/newsletter/subscribe
router.post('/subscribe', async (req, res) => {
  try {
    const { name, email } = req.body;
    if (!validText(name,100) || !validEmail(email)) return res.status(400).json({ error: 'Name and email required' });
    const existing = await Subscriber.findOne({ email:email.trim().toLowerCase() });
    if (existing) return res.status(400).json({ error: 'Already subscribed' });
    await Subscriber.create({ name:name.trim(), email:email.trim().toLowerCase() });
    res.status(201).json({ message: 'Subscribed successfully! Welcome to DefencePost.' });
  } catch (err) {
    res.status(500).json({ error: 'Server error' });
  }
});

// GET /api/newsletter/subscribers — admin only
router.get('/subscribers', protect, requireAdmin, async (req, res) => {
  try {
    const subscribers = await Subscriber.find({ active: true }).sort({ createdAt: -1 });
    res.json({ subscribers, total: subscribers.length });
  } catch (err) {
    res.status(500).json({ error: 'Server error' });
  }
});

// ── COMMENTS ────────────────────────────────────────────

// POST /api/newsletter/comment
router.post('/comment', async (req, res) => {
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
    res.json({ comments });
  } catch (err) {
    res.status(500).json({ error: 'Server error' });
  }
});

// PUT /api/newsletter/comments/:id/approve — admin approve comment
router.put('/comments/:id/approve', protect, requireAdmin, async (req, res) => {
  try {
    const comment = await Comment.findByIdAndUpdate(req.params.id, { approved: true }, { new: true });
    res.json({ comment });
  } catch (err) {
    res.status(500).json({ error: 'Server error' });
  }
});

// DELETE /api/newsletter/comments/:id
router.delete('/comments/:id', protect, requireAdmin, async (req, res) => {
  try {
    await Comment.findByIdAndDelete(req.params.id);
    res.json({ message: 'Comment deleted' });
  } catch (err) {
    res.status(500).json({ error: 'Server error' });
  }
});

module.exports = router;
