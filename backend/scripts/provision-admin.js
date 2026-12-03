require('dotenv').config();
const mongoose = require('mongoose');
const User = require('../models/User');
async function main() {
  const email = (process.env.ADMIN_EMAIL || '').trim().toLowerCase();
  const password = process.env.ADMIN_PASSWORD || '';
  if (!process.env.MONGODB_URI || !email || password.length < 16)
    throw new Error('Set MONGODB_URI, ADMIN_EMAIL and an ADMIN_PASSWORD of at least 16 characters.');
  await mongoose.connect(process.env.MONGODB_URI);
  if (await User.exists({ email })) throw new Error('Account already exists; refusing to overwrite it.');
  await User.create({ email, password, name: 'DefencePost Admin', role: 'admin' });
  console.log('Administrator created.');
}
main().catch(err => { console.error(err.message); process.exitCode = 1; }).finally(() => mongoose.disconnect());
