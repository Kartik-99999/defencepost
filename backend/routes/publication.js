const express = require('express');
const fs = require('node:fs/promises');
const path = require('node:path');
const Article = require('../models/Article');
const { sitemap, renderArticle, validSlug } = require('../utils/publication');
const router = express.Router();
for (const [route, news] of [['/sitemap.xml', false], ['/news-sitemap.xml', true]]) {
  router.get(route, async (req,res,next) => {
    try {
      const cutoff = new Date(Date.now()-2*86400000);
      const query = news ? {status:'published',$or:[{publishedAt:{$gte:cutoff}},{publishedAt:null,createdAt:{$gte:cutoff}}]} : {status:'published'};
      const max = news ? 1000 : 49995;
      const articles = await Article.find(query).select('slug title createdAt updatedAt publishedAt').sort({publishedAt:-1,createdAt:-1}).limit(max+1).lean();
      if (articles.length > max && !news) return res.status(503).send('Sitemap index required');
      res.set('Cache-Control','public, max-age=60, s-maxage=300').type('application/xml').send(sitemap(articles.slice(0,max), news));
    } catch(err) { next(err); }
  });
}
router.get('/render/article/:slug', async (req,res,next) => {
  try {
    if (!validSlug(req.params.slug)) return res.status(404).send('Article not found');
    const a = await Article.findOne({slug:req.params.slug,status:'published'}).lean();
    if (!a) return res.status(404).type('text/plain').send('Article not found');
    let template;
    try { template = await fs.readFile(path.join(__dirname,'../public/index.html'),'utf8'); }
    catch (err) { if (err.code !== 'ENOENT') throw err; template = await fs.readFile(path.join(__dirname,'../../frontend/public/index.html'),'utf8'); }
    res.set('Cache-Control','public, max-age=60, s-maxage=300').type('html').send(renderArticle(template,a));
  } catch(err) { next(err); }
});
module.exports = router;
