/* Shared rendering helpers. Untrusted article HTML is reconstructed from an allowlist. */
(function(root) {
  function escapeHtml(value) {
    return String(value ?? '').replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
  }
  function safeSlug(value) {
    return /^[a-z0-9-]+$/.test(String(value)) ? String(value) : '';
  }
  function safeUrl(value) {
    const text = String(value ?? '').trim();
    if (!text || /[\u0000-\u001f\u007f\\]/.test(text)) return '';
    if (text.startsWith('/') && !text.startsWith('//')) return text;
    try { const url = new URL(text); return ['https:', 'http:'].includes(url.protocol) ? url.href : ''; }
    catch { return ''; }
  }
  function sanitizeArticle(html) {
    const template = document.createElement('template');
    template.innerHTML = String(html ?? '');
    const output = document.createElement('div');
    const allowed = new Set('P BR H1 H2 H3 H4 H5 H6 UL OL LI BLOCKQUOTE STRONG B EM I U S HR A IMG FIGURE FIGCAPTION TABLE THEAD TBODY TR TH TD PRE CODE DIV SPAN'.split(' '));
    const discard = new Set(['SCRIPT','STYLE','IFRAME','OBJECT','EMBED','SVG','MATH','TEMPLATE','NOSCRIPT']);
    function copy(node, parent) {
      if (node.nodeType === 3) { parent.appendChild(document.createTextNode(node.textContent)); return; }
      if (node.nodeType !== 1 || discard.has(node.tagName.toUpperCase())) return;
      if (node.namespaceURI !== 'http://www.w3.org/1999/xhtml') return;
      if (!allowed.has(node.tagName)) { for (const child of node.childNodes) copy(child, parent); return; }
      const el = document.createElement(node.tagName.toLowerCase());
      if (node.tagName === 'A') {
        const href = safeUrl(node.getAttribute('href'));
        if (href) el.setAttribute('href', href);
        el.setAttribute('rel', 'noopener noreferrer');
      }
      if (node.tagName === 'IMG') {
        const src = safeUrl(node.getAttribute('src'));
        if (!src) return;
        el.setAttribute('src', src);
        el.setAttribute('alt', node.getAttribute('alt') || '');
        el.setAttribute('loading', 'lazy');
      }
      for (const child of node.childNodes) copy(child, el);
      parent.appendChild(el);
    }
    for (const node of template.content.childNodes) copy(node, output);
    return output.innerHTML;
  }
  const api = { escapeHtml, safeSlug, safeUrl, sanitizeArticle };
  if (typeof module !== 'undefined' && module.exports) module.exports = api;
  else root.SafeRender = api;
})(typeof globalThis !== 'undefined' ? globalThis : this);
