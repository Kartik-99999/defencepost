const test = require('node:test');
const assert = require('node:assert/strict');
const { sanitizeContent } = require('../utils/sanitize-content');
const { articleInput } = require('../utils/article-input');
test('server sanitizes incoming and legacy HTML while preserving editorial markup',()=>{
  const html=sanitizeContent('<h2>Title</h2><p onclick="bad()">Hello <strong>world</strong></p><script>alert(1)</script><a href="javascript:alert(1)">link</a><img src="https://example.com/x.png" onerror="bad()">');
  assert.match(html,/<h2>Title<\/h2>/);
  assert.match(html,/<strong>world<\/strong>/);
  assert.doesNotMatch(html,/onclick|onerror|javascript:|<script|alert\(1\)/);
  assert.match(html,/https:\/\/example.com\/x.png/);
  assert.equal(articleInput({content:'<p>ok</p><script>bad()</script>'}).content,'<p>ok</p>');
  assert.throws(()=>sanitizeContent({}));
});
