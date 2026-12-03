const fields = ['title','excerpt','content','category','author','coverImage','tags','status','featured','metaTitle','metaDescription','focusKeyword','keywords','coverImageAlt','keyTakeaways','faqs','seoScore','geoScore','aiSummary','sourceEvidence','aiGenerated'];
function articleInput(body) {
  return Object.fromEntries(fields.filter(k => Object.prototype.hasOwnProperty.call(body || {}, k)).map(k => [k, body[k]]));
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
