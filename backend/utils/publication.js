const SITE = 'https://www.defencepost.live';
const API_ORIGIN = 'https://defencepost-api.azurewebsites.net';
function esc(v) { return String(v ?? '').replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c])); }
function date(v) { const d = new Date(v); return v && Number.isFinite(d.getTime()) ? d.toISOString() : ''; }
function validSlug(v) { return typeof v === 'string' && /^[a-z0-9-]+$/.test(v); }
function articleUrl(a) { return SITE + '/article/' + a.slug; }
function sitemap(articles, news = false, now = Date.now()) {
  const rows = news ? [] : ['/','/about.html','/contact.html','/privacy-policy.html','/disclaimer.html'].map(p => '<url><loc>'+SITE+p+'</loc></url>');
  for (const a of articles) {
    if (!validSlug(a.slug)) continue;
    const published = date(a.publishedAt || a.createdAt);
    if (news && (!published || Date.parse(published) < now - 2*86400000 || Date.parse(published) > now)) continue;
    const modified = date(a.updatedAt || a.publishedAt || a.createdAt);
    rows.push('<url><loc>'+articleUrl(a)+'</loc>'+(news ? '<news:news><news:publication><news:name>DefencePost.live</news:name><news:language>en</news:language></news:publication><news:publication_date>'+published+'</news:publication_date><news:title>'+esc(a.title)+'</news:title></news:news>' : (modified ? '<lastmod>'+modified+'</lastmod>' : ''))+'</url>');
  }
  return '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9"'+(news?' xmlns:news="http://www.google.com/schemas/sitemap-news/0.9"':'')+'>'+rows.join('\n')+'</urlset>';
}
function plainText(html) {
  return String(html ?? '').replace(/<(script|style)\b[^>]*>[\s\S]*?<\/\1\s*>/gi,'').replace(/<\/(?:p|h[1-6]|li|blockquote|div)>|<br\s*\/?>/gi,'\n').replace(/<[^>]*>/g,'').replace(/&(?:amp|lt|gt|quot|apos|nbsp|#39);/g,x=>({'&amp;':'&','&lt;':'<','&gt;':'>','&quot;':'"','&apos;':"'",'&#39;':"'",'&nbsp;':' '}[x]));
}
function renderArticle(template, a) {
  const url = articleUrl(a), title = a.metaTitle || a.title, desc = a.metaDescription || a.excerpt || '';
  const rawCover = typeof a.coverImage === 'string' ? a.coverImage : '';
  const image = /^https:\/\/[^\s]+$/.test(rawCover) ? rawCover : (/^\/[^/\s][^\s]*$/.test(rawCover) ? API_ORIGIN + rawCover : SITE + '/favicon.png');
  const data = {'@context':'https://schema.org','@type':'NewsArticle',headline:a.title,description:desc,url,mainEntityOfPage:url,datePublished:date(a.publishedAt||a.createdAt),dateModified:date(a.updatedAt||a.createdAt),author:{'@type':'Person',name:a.author||'DefencePost Desk'},publisher:{'@type':'Organization',name:'DefencePost.live'},image};
  const replace = (s, re, value) => s.replace(re, () => value);
  let html = replace(template, /<title>[\s\S]*?<\/title>/, '<title>'+esc(title)+' - DefencePost.live</title>');
  for (const [key,value] of [['description',desc],['og:type','article'],['og:title',title],['og:description',desc],['og:url',url],['og:image',image]]) {
    const attr = key === 'description' ? 'name' : 'property';
    html = replace(html,new RegExp('<meta '+attr+'="'+key+'" content="[^"]*"\\s*\\/?>'),'<meta '+attr+'="'+key+'" content="'+esc(value)+'"/>');
  }
  html = replace(html,/<link rel="canonical" href="[^"]*"\s*\/?>/,'<link rel="canonical" href="'+esc(url)+'"/>');
  html = replace(html,/<\/head>/,'<script type="application/ld+json" id="ld-article">'+JSON.stringify(data).replace(/</g,'\\u003c')+'</script></head>');
  html = replace(html,/<div id="home-page">/,'<div id="home-page" style="display:none">');
  html = replace(html,/<div id="article-page">/,'<div id="article-page" style="display:block">');
  html = replace(html,/<div class="article-category" id="ap-category"><\/div>/,'<div class="article-category" id="ap-category">'+esc(a.category)+'</div>');
  html = replace(html,/<h1 class="article-heading" id="ap-title"><\/h1>/,'<h1 class="article-heading" id="ap-title">'+esc(a.title)+'</h1>');
  html = replace(html,/<div class="article-byline" id="ap-byline"><\/div>/,'<div class="article-byline" id="ap-byline">'+esc((a.aiGenerated?'AI-assisted · ':'')+(a.author||'DefencePost Desk'))+'</div>');
  html = replace(html,/<div class="article-body" id="ap-body"><\/div>/,'<div class="article-body" id="ap-body">'+plainText(a.content).split(/\n+/).filter(x=>x.trim()).map(x=>'<p>'+esc(x.trim())+'</p>').join('')+'</div>');
  return html;
}
module.exports = { sitemap, renderArticle, esc, validSlug };
