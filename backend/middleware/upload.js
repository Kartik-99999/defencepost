const multer = require('multer');
const fs = require('node:fs/promises');
const path = require('node:path');
const crypto = require('node:crypto');
const types = { 'image/jpeg': '.jpg', 'image/png': '.png', 'image/webp': '.webp' };
const upload = multer({storage: multer.memoryStorage(), limits:{fileSize:5*1024*1024,files:1},fileFilter(req,file,cb){
  const ext = path.extname(file.originalname).toLowerCase();
  if (!types[file.mimetype] || (types[file.mimetype] !== ext && !(file.mimetype === 'image/jpeg' && ext === '.jpeg'))) return cb(Object.assign(new Error('Images only'),{status:400}));
  cb(null,true);
}});
function validSignature(buf,mime) {
  if (!Buffer.isBuffer(buf)) return false;
  if (mime === 'image/jpeg') return buf.length >= 3 && buf.subarray(0,3).equals(Buffer.from([255,216,255]));
  if (mime === 'image/png') return buf.length >= 8 && buf.subarray(0,8).equals(Buffer.from([137,80,78,71,13,10,26,10]));
  if (mime === 'image/webp') return buf.length >= 12 && buf.toString('ascii',0,4)==='RIFF' && buf.toString('ascii',8,12)==='WEBP';
  return false;
}
async function persist(req,res,next) {
  try {
    if (!req.file || !validSignature(req.file.buffer,req.file.mimetype)) return res.status(400).json({error:'Invalid image signature'});
    const dir=path.join(__dirname,'../uploads');
    await fs.mkdir(dir,{recursive:true});
    const filename=crypto.randomUUID()+types[req.file.mimetype];
    await fs.writeFile(path.join(dir,filename),req.file.buffer,{flag:'wx'});
    req.file.filename=filename;
    next();
  } catch(err) {next(err);}
}
module.exports = { single: name => [upload.single(name),persist], validSignature };
