require('dotenv').config();
const express = require('express');
const mongoose = require('mongoose');
const cors = require('cors');
const path = require('path');
const fs = require('node:fs');
const rateLimit = require('express-rate-limit');

const app = express();
app.disable('x-powered-by');
app.use((req, res, next) => {
  res.setHeader('X-Content-Type-Options', 'nosniff');
  res.setHeader('X-Frame-Options', 'DENY');
  res.setHeader('Referrer-Policy', 'strict-origin-when-cross-origin');
  res.setHeader('Permissions-Policy', 'camera=(), microphone=(), geolocation=()');
  next();
});

// 1. Tell Express to trust the proxy (Render) so rate limiting works correctly
app.set('trust proxy', 1);

// ── RATE LIMITING ──────────────────────────────────────
app.use('/api/auth/login', rateLimit({ windowMs: 15 * 60 * 1000, max: 10, message: { error: 'Too many login attempts' } }));
app.use('/api/', rateLimit({ windowMs: 15 * 60 * 1000, max: 300 }));

// ── MIDDLEWARE ─────────────────────────────────────────

// 2. Explicitly allow your live domains and localhost
const allowedOrigins = [
  'http://localhost:5000',
  'http://localhost:3000',
  'https://defencepost.live',
  'https://www.defencepost.live',
  'https://project-fb4uk.vercel.app', // <-- Your new Vercel URL
  process.env.FRONTEND_URL 
];

app.use(cors({
  origin: function (origin, callback) {
    // Allow requests with no origin (like mobile apps or curl requests)
    if (!origin) return callback(null, true);
    
    if (allowedOrigins.indexOf(origin) !== -1) {
      callback(null, true);
    } else {
      callback(new Error('CORS policy violation'));
    }
  },
  credentials: true
}));

app.use(express.json({ limit: '10mb' }));
app.use(express.urlencoded({ extended: true }));

// ── STATIC FILES ───────────────────────────────────────
app.use('/uploads', express.static(path.join(__dirname, 'uploads')));
const publicDir = fs.existsSync(path.join(__dirname, 'public')) ? path.join(__dirname, 'public') : path.join(__dirname, '../frontend/public');
app.use(express.static(publicDir, {index:false}));

// ── API ROUTES ─────────────────────────────────────────
app.use('/api/auth', require('./routes/auth'));
app.use('/api/articles', require('./routes/articles'));
app.use('/api/newsletter', require('./routes/newsletter'));
app.use('/api', require('./routes/publication'));

// ── HEALTH CHECK ───────────────────────────────────────
app.get('/api/health', (req, res) => {
  const ready = mongoose.connection.readyState === 1;
  res.status(ready ? 200 : 503).json({ status: ready ? 'ok' : 'unavailable', database: ready ? 'connected' : 'unavailable', site: 'DefencePost.live' });
});
app.use('/api', (req,res) => res.status(404).json({error:'Not found'}));

// ── SERVE FRONTEND ─────────────────────────────────────
app.get('/admin/*', (req, res) => {
  res.sendFile(path.join(publicDir, 'admin/index.html'));
});
app.get('*', (req, res) => {
  res.sendFile(path.join(publicDir, 'index.html'));
});

// ── ERROR HANDLER ──────────────────────────────────────
app.use((err, req, res, next) => {
  console.error(err.stack);
  res.status(err.status || 500).json({ error: (err.status && err.status < 500) ? err.message : 'Server error' });
});

// ── DATABASE & START ───────────────────────────────────
if (require.main === module) {
const { configError } = require('./utils/config-check');
const badConfig = configError(process.env);
if (badConfig) {
  console.error('Invalid server configuration:', badConfig); process.exit(1);
}
mongoose.connect(process.env.MONGODB_URI)
  .then(() => {
    console.log('✅ MongoDB connected');
    const PORT = process.env.PORT || 5000;
    app.listen(PORT, () => console.log(`🚀 DefencePost server running on port ${PORT}`));
  })
  .catch(err => {
    console.error('❌ MongoDB connection failed:', err.message);
    process.exit(1);
  });

}
module.exports = app;
