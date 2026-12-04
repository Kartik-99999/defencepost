const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const { sitemap, renderArticle } = require('../utils/publication');
const { validSignature } = require('../middleware/upload');
const a = {slug:'test-news',title:'A & <B>',category:'Military',author:'Desk',content:'<p>News &amp; analysis</p><script>alert(1)</script>',createdAt:'2026-12-01T00:00:00Z',publishedAt:'2026-12-03T00:00:00Z'};
test('sitemaps escape XML and use publication date',()=>{
  const xml=sitemap([a],true,Date.parse('2026-12-04T00:00:00Z'));
  assert.match(xml,/A &amp; &lt;B&gt;/);
  assert.match(xml,/2026-12-03/);
  assert.doesNotMatch(sitemap([a],true,Date.parse('2026-12-10T00:00:00Z')),/test-news/);
});
test('article HTML includes safe metadata and readable content',()=>{
  const template=fs.readFileSync(path.join(__dirname,'../../frontend/public/index.html'),'utf8');
  const html=renderArticle(template,a);
  assert.match(html,/<h1 class="article-heading" id="ap-title">A &amp; &lt;B&gt;<\/h1>/);
  assert.match(html,/News &amp; analysis/);
  assert.doesNotMatch(html,/<script>alert\(1\)<\/script>/);
  assert.match(html,/https:\/\/www.defencepost.live\/article\/test-news/);
  assert.match(html,/https:\/\/www.defencepost.live\/favicon.png/);
  const withUpload = renderArticle(template, { ...a, coverImage: '/uploads/x.jpg' });
  assert.match(withUpload,/https:\/\/defencepost-api.azurewebsites.net\/uploads\/x.jpg/);
  assert.doesNotMatch(renderArticle(template, { ...a, coverImage: 'javascript:alert(1)' }),/javascript:/);
});
test('upload signatures reject mismatched files',()=>{
  assert.equal(validSignature(Buffer.from('<html>'),'image/jpeg'),false);
  assert.equal(validSignature(Buffer.from([255,216,255]),'image/jpeg'),true);
});
