const test = require('node:test');
const assert = require('node:assert/strict');
const app = require('../server');
const jwt = require('jsonwebtoken');
const User = require('../models/User');
const { once } = require('node:events');

test('HTTP API rejects unsafe or unauthorized requests without a database', async t => {
  const server = app.listen(0,'127.0.0.1');
  await once(server,'listening');
  t.after(()=>new Promise(resolve=>server.close(resolve)));
  const base='http://127.0.0.1:'+server.address().port;
  const request=(url,opts)=>fetch(base+url,opts);
  const post=(url,body)=>request(url,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)});
  assert.equal((await post('/api/auth/setup',{})).status,410);
  assert.equal((await post('/api/auth/login',{email:{$ne:null},password:'test'})).status,400);
  assert.equal((await request('/api/articles?limit=101')).status,400);
  assert.equal((await request('/api/articles?search[x]=a')).status,400);
  assert.equal((await request('/api/articles/admin/export')).status,401);
  assert.equal((await post('/api/newsletter/comment',{name:'test',email:'invalid',content:'x'})).status,400);
  assert.equal((await post('/api/newsletter/subscribe',{name:'test',email:'invalid'})).status,400);
  assert.equal((await request('/api/health')).status,503);
  const missing=await request('/api/unknown');
  assert.equal(missing.status,404);
  assert.deepEqual(await missing.json(),{error:'Not found'});
  assert.equal(missing.headers.get('x-content-type-options'),'nosniff');
});

test('administrative middleware rejects editors and revoked tokens',async t=>{
  const key='regression-test-only-not-a-real-secret';
  const old=process.env.JWT_SECRET;
  process.env.JWT_SECRET=key;
  const original=User.findById;
  User.findById=()=>({select:async()=>({_id:'000000000000000000000001',role:'editor',tokenVersion:2})});
  t.after(()=>{User.findById=original;if(old===undefined) delete process.env.JWT_SECRET;else process.env.JWT_SECRET=old;});
  const server=app.listen(0,'127.0.0.1');
  await once(server,'listening');
  t.after(()=>new Promise(resolve=>server.close(resolve)));
  const base='http://127.0.0.1:'+server.address().port;
  const request=ver=>fetch(base+'/api/articles/admin/export',{headers:{Authorization:'Bearer '+jwt.sign({id:'000000000000000000000001',ver},key,{algorithm:'HS256'})}});
  assert.equal((await request(2)).status,403);
  assert.equal((await request(1)).status,401);
});
