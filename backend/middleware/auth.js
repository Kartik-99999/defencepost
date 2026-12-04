const jwt = require('jsonwebtoken');
const User = require('../models/User');

const protect = async (req, res, next) => {
  try {
    let token;
    if (req.headers.authorization && req.headers.authorization.startsWith('Bearer ')) {
      token = req.headers.authorization.split(' ')[1];
    }
    if (!token) return res.status(401).json({ error: 'Not authenticated' });

    const decoded = jwt.verify(token, process.env.JWT_SECRET, { algorithms: ['HS256'] });
    req.user = await User.findById(decoded.id).select('-password');
    if (!req.user) return res.status(401).json({ error: 'User not found' });
    if (decoded.ver !== (req.user.tokenVersion || 0)) return res.status(401).json({ error: 'Session expired' });
    next();
  } catch (err) {
    res.status(401).json({ error: 'Invalid token' });
  }
};

const requireAdmin = (req, res, next) => {
  if (req.user?.role !== 'admin') return res.status(403).json({ error: 'Administrator access required' });
  next();
};

// Article creation: administrators may set any status; editors (including the
// automation identity) may only create unfeatured drafts. Publication, update,
// and deletion stay administrator-only in their own routes.
const requireArticleCreator = (req, res, next) => {
  if (req.user?.role === 'admin') return next();
  if (req.user?.role === 'editor') {
    req.body = req.body || {};
    req.body.status = 'draft';
    req.body.featured = false;
    return next();
  }
  return res.status(403).json({ error: 'Administrator access required' });
};

module.exports = { protect, requireAdmin, requireArticleCreator };
