const test = require('node:test');
const assert = require('node:assert/strict');
const { articleInput, pagination, literalSearch } = require('../utils/article-input');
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
