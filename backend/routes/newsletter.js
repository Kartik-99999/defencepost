const express = require('express');
const router = express.Router();
const Subscriber = require('../models/Subscriber');
const Comment = require('../models/Comment');
const { protect, requireAdmin } = require('../middleware/auth');

// ── NEWSLETTER ──────────────────────────────────────────

// POST /api/newsletter/subscribe
router.post('/subscribe', async (req, res) => {
  try {
    const { name, email } = req.body;
    if (!name || !email) return res.status(400).json({ error: 'Name and email required' });
    const existing = await Subscriber.findOne({ email });
    if (existing) return res.status(400).json({ error: 'Already subscribed' });
    await Subscriber.create({ name, email });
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
    if (!articleId || !name || !email || !content) {
      return res.status(400).json({ error: 'All fields required' });
    }
    const comment = await Comment.create({ article: articleId, name, email, content });
    res.status(201).json({ message: 'Comment submitted. Pending approval.', comment: { _id: comment._id } });
  } catch (err) {
    res.status(500).json({ error: 'Server error' });
  }
});

// GET /api/newsletter/comments/:articleId — approved comments for article
router.get('/comments/:articleId', async (req, res) => {
  try {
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
