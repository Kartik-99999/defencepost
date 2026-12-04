const mongoose = require('mongoose');
const slugify = require('slugify');

const articleSchema = new mongoose.Schema({
  title: {
    type: String,
    required: [true, 'Title is required'],
    trim: true,
    maxlength: [200, 'Title too long']
  },
  slug: {
    type: String,
    unique: true,
    lowercase: true
  },
  excerpt: {
    type: String,
    required: [true, 'Excerpt is required'],
    maxlength: [500, 'Excerpt too long']
  },
  content: {
    type: String,
    required: [true, 'Content is required']
  },
  category: {
    type: String,
    required: true,
    enum: ['Military', 'Cyber & Tech', 'Geopolitics', 'Policy', 'Naval', 'Intelligence', 'Press Release']
  },
  author: {
    type: String,
    required: true,
    default: 'DefencePost Desk'
  },
  coverImage: {
    type: String,
    default: ''
  },
  tags: [{ type: String, lowercase: true }],
  status: {
    type: String,
    enum: ['draft', 'published'],
    default: 'draft'
  },
  publishedAt: { type: Date, default: null },
  sourceEvidence: [{ _id: false, title: String, source: String, url: String, description: String, published: String }],
  aiGenerated: { type: Boolean, default: false },
  featured: {
    type: Boolean,
    default: false
  },
  views: {
    type: Number,
    default: 0
  },
  readTime: {
    type: Number,
    default: 5
  },

  // ── Advanced SEO fields (backward compatible; all optional) ──
  metaTitle:       { type: String, default: '', maxlength: [120, 'Meta title too long'] },
  metaDescription: { type: String, default: '', maxlength: [400, 'Meta description too long'] },
  focusKeyword:    { type: String, default: '' },
  keywords:        [{ type: String }],
  coverImageAlt:   { type: String, default: '' },
  keyTakeaways:    [{ type: String }],
  faqs: [{
    _id: false,
    question: { type: String },
    answer:   { type: String }
  }],
  seoScore:        { type: Number, default: 0, min: 0, max: 100 },
  // ── GEO (Generative Engine Optimization) fields ──
  geoScore:        { type: Number, default: 0, min: 0, max: 100 },
  aiSummary:       { type: String, default: '', maxlength: [600, 'AI summary too long'] }
}, { timestamps: true });

// Auto-generate slug from title
articleSchema.pre('save', async function(next) {
  if (this.isNew || !this.slug) {
    let base = slugify(this.title, { lower: true, strict: true }) || String(this._id);
    let slug = base;
    let count = 1;
    while (await mongoose.model('Article').findOne({ slug, _id: { $ne: this._id } })) {
      slug = `${base}-${count++}`;
    }
    this.slug = slug;
  }
  if (this.status === 'published' && !this.publishedAt) this.publishedAt = this.isNew || this.isModified('status') ? new Date() : (this.createdAt || new Date());
  // Auto-calculate read time (avg 200 words/min)
  if (this.isModified('content')) {
    const words = this.content.replace(/<[^>]+>/g, '').split(/\s+/).length;
    this.readTime = Math.max(1, Math.ceil(words / 200));
  }
  next();
});

articleSchema.index({ status: 1, createdAt: -1 });
articleSchema.index({ status: 1, category: 1, createdAt: -1 });
articleSchema.index({ status: 1, publishedAt: -1 });

module.exports = mongoose.model('Article', articleSchema);
