const sanitize = require('sanitize-html');
function sanitizeContent(value) {
  if (typeof value !== 'string' || Buffer.byteLength(value) > 512*1024) throw new Error('Invalid article content');
  return sanitize(value, {
    allowedTags: ['p','br','h1','h2','h3','h4','h5','h6','ul','ol','li','blockquote','strong','b','em','i','u','s','hr','a','img','figure','figcaption','table','thead','tbody','tr','th','td','pre','code','div','span'],
    allowedAttributes: {a:['href','title'],img:['src','alt','title','loading'],th:['scope','colspan','rowspan'],td:['colspan','rowspan']},
    allowedSchemes: ['https','http'],
    allowProtocolRelative: false,
    disallowedTagsMode: 'discard',
    transformTags: {a: sanitize.simpleTransform('a',{rel:'noopener noreferrer'},true)},
  });
}
module.exports = { sanitizeContent };
