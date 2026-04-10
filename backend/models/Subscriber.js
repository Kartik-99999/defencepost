const mongoose = require('mongoose');

const subscriberSchema = new mongoose.Schema({
  name: { type: String, required: true },
  email: { type: String, required: true, unique: true, lowercase: true },
  active: { type: Boolean, default: true }
}, { timestamps: true });

module.exports = mongoose.model('Subscriber', subscriberSchema);
