const mongoose = require('mongoose');
const bcrypt = require('bcryptjs');

const userSchema = new mongoose.Schema({
  name: { type: String, required: true },
  email: { type: String, required: true, unique: true, lowercase: true },
  password: { type: String, required: true, minlength: 8 },
  tokenVersion: { type: Number, default: 0 },
  role: { type: String, enum: ['admin', 'editor'], default: 'editor' }
}, { timestamps: true });

// bcrypt silently truncates past 72 bytes; refuse instead of truncating.
function assertHashablePassword(password) {
  if (typeof password !== 'string' || password.length < 8 || Buffer.byteLength(password) > 72) {
    throw new Error('Password must be 8+ characters and at most 72 bytes');
  }
}

// Hash password before saving
userSchema.pre('save', async function(next) {
  if (!this.isModified('password')) return next();
  try {
    assertHashablePassword(this.password);
  } catch (err) { return next(err); }
  this.password = await bcrypt.hash(this.password, 12);
  next();
});

// Compare password
userSchema.methods.comparePassword = async function(candidate) {
  return bcrypt.compare(candidate, this.password);
};

const User = mongoose.model('User', userSchema);
module.exports = User;
module.exports.assertHashablePassword = assertHashablePassword;
