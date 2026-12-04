const { sanitizeContent } = require('./sanitize-content');
const fields = ['title','excerpt','content','category','author','coverImage','tags','status','featured','publishedAt','metaTitle','metaDescription','focusKeyword','keywords','coverImageAlt','keyTakeaways','faqs','seoScore','geoScore','aiSummary','sourceEvidence','aiGenerated'];
const bad = (msg) => { throw new Error('Invalid article data: ' + msg); };
const str = (v, max, name) => {
  if (typeof v !== 'string' || v.length > max) bad(name + ' must be a string up to ' + max + ' chars');
  return v;
};
const arr = (v, max, name) => {
  if (!Array.isArray(v) || v.length > max) bad(name + ' must be an array up to ' + max + ' items');
  return v;
};
const coverOk = (v) => v === '' || /^(https?:\/\/[^\s]+|\/[^/\s][^\s]*)$/.test(v);
function articleInput(body, opts = {}) {
  const result = Object.fromEntries(fields.filter(k => Object.prototype.hasOwnProperty.call(body || {}, k)).map(k => [k, body[k]]));
  if (Object.prototype.hasOwnProperty.call(result, 'title')) str(result.title, 200, 'title');
  if (Object.prototype.hasOwnProperty.call(result, 'excerpt')) str(result.excerpt, 500, 'excerpt');
  if (Object.prototype.hasOwnProperty.call(result, 'author')) str(result.author, 120, 'author');
  if (Object.prototype.hasOwnProperty.call(result, 'coverImage')) {
    str(result.coverImage, 2000, 'coverImage');
    if (!coverOk(result.coverImage)) bad('coverImage must be an https/http or site-relative URL');
  }
  if (Object.prototype.hasOwnProperty.call(result, 'focusKeyword')) str(result.focusKeyword, 120, 'focusKeyword');
  if (Object.prototype.hasOwnProperty.call(result, 'coverImageAlt')) str(result.coverImageAlt, 300, 'coverImageAlt');
  if (Object.prototype.hasOwnProperty.call(result, 'metaTitle')) str(result.metaTitle, 120, 'metaTitle');
  if (Object.prototype.hasOwnProperty.call(result, 'metaDescription')) str(result.metaDescription, 400, 'metaDescription');
  if (Object.prototype.hasOwnProperty.call(result, 'aiSummary')) str(result.aiSummary, 600, 'aiSummary');
  if (Object.prototype.hasOwnProperty.call(result, 'tags')) arr(result.tags, 20, 'tags').forEach(t => str(t, 60, 'tag'));
  if (Object.prototype.hasOwnProperty.call(result, 'keywords')) arr(result.keywords, 30, 'keywords').forEach(k => str(k, 120, 'keyword'));
  if (Object.prototype.hasOwnProperty.call(result, 'keyTakeaways')) arr(result.keyTakeaways, 12, 'keyTakeaways').forEach(t => str(t, 500, 'takeaway'));
  if (Object.prototype.hasOwnProperty.call(result, 'faqs')) arr(result.faqs, 12, 'faqs').forEach(f => {
    if (!f || typeof f !== 'object') bad('faq must be an object');
    str(f.question || '', 500, 'faq.question');
    str(f.answer || '', 2000, 'faq.answer');
  });
  if (Object.prototype.hasOwnProperty.call(result, 'sourceEvidence')) arr(result.sourceEvidence, 20, 'sourceEvidence').forEach(e => {
    if (!e || typeof e !== 'object') bad('sourceEvidence must be objects');
    str(e.title || '', 2000, 'evidence.title');
    str(e.source || '', 200, 'evidence.source');
    str(e.url || '', 2000, 'evidence.url');
    str(e.description || '', 4000, 'evidence.description');
    if (e.published !== undefined) str(e.published, 200, 'evidence.published');
  });
  if (Object.prototype.hasOwnProperty.call(result, 'publishedAt') && result.publishedAt !== null) {
    if (Number.isNaN(new Date(result.publishedAt).getTime())) bad('publishedAt must be a valid date');
  }
  if (Object.prototype.hasOwnProperty.call(result,'content')) result.content = sanitizeContent(result.content);
  // AI content can only enter as a draft; publication is an explicit admin PUT.
  if (opts.forceDraftForAI && result.aiGenerated === true) result.status = 'draft';
  return result;
}
function pagination(query, defaultLimit) {
  const parse = (v, fallback, max) => {
    if (v === undefined) return fallback;
    if (typeof v !== 'string' || !/^\d+$/.test(v)) return null;
    const n = Number(v);
    return Number.isSafeInteger(n) && n >= 1 && n <= max ? n : null;
  };
  const page = parse(query.page, 1, 10000), limit = parse(query.limit, defaultLimit, 100);
  return page === null || limit === null ? null : { page, limit };
}
function literalSearch(value) {
  if (typeof value !== 'string' || value.length > 200) return null;
  return value.replace(/[.*+?^$\{\}()|[\]\\]/g, '\\$&');
}
module.exports = { articleInput, pagination, literalSearch };
