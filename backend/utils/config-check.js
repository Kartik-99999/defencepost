// Fail-closed startup configuration check (pure, unit-tested).
function configError(env) {
  if (!env.MONGODB_URI) return 'MONGODB_URI is required';
  const secret = env.JWT_SECRET;
  if (!secret) return 'JWT_SECRET is required';
  if (secret === 'REPLACE_WITH_A_RANDOM_SECRET') return 'JWT_SECRET still holds the placeholder value';
  if (secret.length < 32) return 'JWT_SECRET must be at least 32 characters';
  return null;
}
module.exports = { configError };
