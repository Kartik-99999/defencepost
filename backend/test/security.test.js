const test = require('node:test');
const assert = require('node:assert/strict');
const { articleInput, pagination, literalSearch } = require('../utils/article-input');
const { requireArticleCreator } = require('../middleware/auth');
const { configError } = require('../utils/config-check');
const { assertHashablePassword } = require('../models/User');
const { validateProvisionInput } = require('../scripts/provision-admin');
const { escapeHtml, safeSlug, safeUrl } = require('../../frontend/public/safe-render');
test('article input rejects system-managed fields', () => {
  assert.deepEqual(articleInput({ title: 'News', views: 100, slug: 'bad', _id: 'x' }), { title: 'News' });
});
test('pagination is bounded', () => {
  assert.deepEqual(pagination({page:'2',limit:'100'},10), {page:2,limit:100});
  for (const limit of ['0','101','-1','1e2',{},'NaN']) assert.equal(pagination({limit},10),null);
});
test('search treats regex characters literally', () => {
  assert.equal(literalSearch('a.*[b]'), 'a\\.\\*\\[b\\]');
  assert.equal(literalSearch({}), null);
});
test('safe rendering escapes untrusted text and rejects unsafe URLs/slugs', () => {
  assert.equal(escapeHtml('<img "x" onerror=\'x\'>'), '&lt;img &quot;x&quot; onerror=&#39;x&#39;&gt;');
  assert.equal(safeSlug("bad'"), '');
  assert.equal(safeSlug('valid-article'), 'valid-article');
  assert.equal(safeUrl('javascript:alert(1)'), '');
  assert.equal(safeUrl('//example.com'), '');
  assert.equal(safeUrl('/article/one'), '/article/one');
});
test('startup config check rejects missing, placeholder, or short secrets', () => {
  assert.equal(configError({ MONGODB_URI: 'x', JWT_SECRET: 's'.repeat(32) }), null);
  assert.match(configError({ JWT_SECRET: 's'.repeat(32) }), /MONGODB_URI/);
  assert.match(configError({ MONGODB_URI: 'x' }), /JWT_SECRET/);
  assert.match(configError({ MONGODB_URI: 'x', JWT_SECRET: 'REPLACE_WITH_A_RANDOM_SECRET' }), /placeholder/);
  assert.match(configError({ MONGODB_URI: 'x', JWT_SECRET: 'short' }), /32/);
});
test('password hashing guard enforces the 72-byte bcrypt limit', () => {
  assert.doesNotThrow(() => assertHashablePassword('long-enough-password'));
  assert.throws(() => assertHashablePassword('short'), /8\+/);
  assert.throws(() => assertHashablePassword('x'.repeat(73)), /72 bytes/);
  assert.throws(() => assertHashablePassword('é'.repeat(37)), /72 bytes/);
});
test('article input bounds nested fields, URLs, and dates', () => {
  const valid = articleInput({ title: 'T', author: 'A', coverImage: '/uploads/x.jpg', tags: ['a'], faqs: [{ question: 'Q', answer: 'A' }], sourceEvidence: [{ title: 'T', source: 'S', url: 'https://x', description: 'D' }], publishedAt: '2026-01-01T00:00:00Z' });
  assert.equal(valid.coverImage, '/uploads/x.jpg');
  assert.deepEqual(articleInput({ publishedAt: null }).publishedAt, null);
  assert.equal(articleInput({ coverImage: 'https://example.com/x.png' }).coverImage, 'https://example.com/x.png');
  for (const body of [
    { author: 'x'.repeat(121) }, { tags: new Array(21).fill('t') }, { tags: ['x'.repeat(61)] },
    { keywords: new Array(31).fill('k') }, { keyTakeaways: ['x'.repeat(501)] },
    { faqs: ['nope'] }, { faqs: [{ question: 'Q', answer: 7 }] },
    { faqs: new Array(13).fill({ question: 'Q', answer: 'A' }) },
    { sourceEvidence: [{ title: 'T', source: 'S', url: 'u', description: 'x'.repeat(4001) }] },
    { sourceEvidence: 'nope' }, { coverImage: 'javascript:alert(1)' },
    { coverImage: '//evil.example.com/x.png' }, { coverImage: 'data:image/png;base64,x' },
    { publishedAt: 'not-a-date' }, { title: 42 },
  ]) assert.throws(() => articleInput(body), /Invalid article data/);
});
test('AI content is forced to draft on creation only', () => {
  assert.equal(articleInput({ aiGenerated: true, status: 'published' }, { forceDraftForAI: true }).status, 'draft');
  assert.equal(articleInput({ aiGenerated: true, status: 'published' }).status, 'published');
  assert.equal(articleInput({ status: 'published' }, { forceDraftForAI: true }).status, 'published');
});
test('article creator middleware constrains editors to unfeatured drafts', () => {
  const run = (role, body) => {
    const req = { user: role ? { role } : undefined, body };
    let status = 0; const res = { status: (s) => { status = s; return res; }, json: () => res };
    let nexted = false;
    requireArticleCreator(req, res, () => { nexted = true; });
    return { status, nexted, body: req.body };
  };
  assert.deepEqual(run('admin', { status: 'published', featured: true }).body, { status: 'published', featured: true });
  const ed = run('editor', { status: 'published', featured: true });
  assert.equal(ed.nexted, true);
  assert.deepEqual(ed.body, { status: 'draft', featured: false });
  assert.equal(run(undefined, {}).status, 403);
  assert.equal(run('reader', {}).status, 403);
});
test('provisioning validation requires valid email and 16..72-byte password', () => {
  const good = { MONGODB_URI: 'x', ADMIN_EMAIL: 'admin@example.com', ADMIN_PASSWORD: 'sixteen-chars-ok' };
  assert.equal(validateProvisionInput(good), null);
  assert.match(validateProvisionInput({ ...good, ADMIN_PASSWORD: 'short' }), /16/);
  assert.match(validateProvisionInput({ ...good, ADMIN_PASSWORD: 'x'.repeat(73) }), /72 bytes/);
  assert.match(validateProvisionInput({ ...good, ADMIN_EMAIL: 'not-an-email' }), /email/i);
  assert.match(validateProvisionInput({ ...good, MONGODB_URI: '' }), /MONGODB_URI/);
});
