require('dotenv').config();
const mongoose = require('mongoose');
const User = require('../models/User');
function validateProvisionInput(env) {
  const email = (env.ADMIN_EMAIL || '').trim().toLowerCase();
  const password = env.ADMIN_PASSWORD || '';
  if (!env.MONGODB_URI || !email || password.length < 16)
    return 'Set MONGODB_URI, ADMIN_EMAIL and an ADMIN_PASSWORD of at least 16 characters.';
  if (Buffer.byteLength(password) > 72)
    return 'ADMIN_PASSWORD must be at most 72 bytes (bcrypt limit).';
  if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email))
    return 'ADMIN_EMAIL is not a valid email address.';
  return null;
}
async function main() {
  const invalid = validateProvisionInput(process.env);
  if (invalid) throw new Error(invalid);
  const email = process.env.ADMIN_EMAIL.trim().toLowerCase();
  await mongoose.connect(process.env.MONGODB_URI);
  if (await User.exists({ email })) throw new Error('Account already exists; refusing to overwrite it.');
  await User.create({ email, password: process.env.ADMIN_PASSWORD, name: 'DefencePost Admin', role: 'admin' });
  console.log('Administrator created.');
}
if (require.main === module) {
  main().catch(err => { console.error(err.message); process.exitCode = 1; }).finally(() => mongoose.disconnect());
}
module.exports = { validateProvisionInput };
