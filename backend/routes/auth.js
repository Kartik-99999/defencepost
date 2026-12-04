const express = require('express');
const router = express.Router();
const jwt = require('jsonwebtoken');
const bcrypt = require('bcryptjs');
const User = require('../models/User');
const { protect } = require('../middleware/auth');

const signToken = (user) => jwt.sign({ id: user._id, ver: user.tokenVersion || 0 }, process.env.JWT_SECRET, { expiresIn: '2h', algorithm: 'HS256' });
// Constant dummy hash so unknown-email logins cost one bcrypt compare, like real ones.
const DUMMY_HASH = '$2a$12$SMKBoNzzP/j37WAni7KtrO4DWUY2eA.llTKSg.ql/5Eyh8eT191Oe';

// POST /api/auth/login
router.post('/login', async (req, res) => {
  try {
    const { email, password } = req.body;
    if (typeof email !== 'string' || email.length > 254 || typeof password !== 'string' || !password || password.length > 1024) return res.status(400).json({ error: 'Email and password required' });

    const user = await User.findOne({ email: email.trim().toLowerCase() });
    const ok = user ? await user.comparePassword(password) : await bcrypt.compare(password, DUMMY_HASH).then(() => false);
    if (!ok) {
      return res.status(401).json({ error: 'Invalid credentials' });
    }

    res.set('Cache-Control', 'no-store').json({
      token: signToken(user),
      user: { id: user._id, name: user.name, email: user.email, role: user.role }
    });
  } catch (err) {
    res.status(500).json({ error: 'Server error' });
  }
});

// POST /api/auth/logout — revoke every session for this account, including this one.
router.post('/logout', protect, async (req, res) => {
  try {
    const user = await User.findById(req.user._id);
    if (!user) return res.status(401).json({ error: 'User not found' });
    user.tokenVersion = (user.tokenVersion || 0) + 1;
    await user.save();
    res.set('Cache-Control', 'no-store').json({ message: 'Logged out on all sessions' });
  } catch (err) {
    res.status(500).json({ error: 'Server error' });
  }
});

// Initial administrator provisioning is offline only.
router.post('/setup', (req, res) => res.status(410).json({ error: 'Use the administrator provisioning CLI' }));

// GET /api/auth/me
router.get('/me', protect, (req, res) => {
  res.set('Cache-Control', 'no-store').json({ user: req.user });
});

// POST /api/auth/change-password
router.post('/change-password', protect, async (req, res) => {
  try {
    const { currentPassword, newPassword } = req.body;
    if (typeof currentPassword !== 'string' || currentPassword.length > 1024 || typeof newPassword !== 'string' || newPassword.length < 12 || Buffer.byteLength(newPassword) > 72) return res.status(400).json({error:'New password must be at least 12 characters and at most 72 bytes'});
    const user = await User.findById(req.user._id);
    if (!(await user.comparePassword(currentPassword))) {
      return res.status(400).json({ error: 'Current password incorrect' });
    }
    user.password = newPassword;
    user.tokenVersion = (user.tokenVersion || 0) + 1;
    await user.save();
    res.set('Cache-Control', 'no-store').json({ message: 'Password updated' });
  } catch (err) {
    res.status(500).json({ error: 'Server error' });
  }
});

module.exports = router;
