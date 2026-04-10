const mongoose = require('mongoose');

const commentSchema = new mongoose.Schema({
  article: { type: mongoose.Schema.Types.ObjectId, ref: 'Article', required: true },
  name: { type: String, required: true },
  email: { type: String, required: true, lowercase: true },
  content: { type: String, required: true, maxlength: 1000 },
  approved: { type: Boolean, default: false }
}, { timestamps: true });

module.exports = mongoose.model('Comment', commentSchema);
