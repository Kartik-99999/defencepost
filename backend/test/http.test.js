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

test('login with unknown email returns 401 without a database', async t => {
  const original = User.findOne;
  User.findOne = async () => null;
  t.after(() => { User.findOne = original; });
  const server = app.listen(0, '127.0.0.1');
  await once(server, 'listening');
  t.after(() => new Promise(resolve => server.close(resolve)));
  const r = await fetch('http://127.0.0.1:' + server.address().port + '/api/auth/login', {
    method: 'POST', headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ email: 'nobody@example.com', password: 'some-password' })
  });
  assert.equal(r.status, 401);
  assert.deepEqual(await r.json(), { error: 'Invalid credentials' });
});

test('logout revokes all sessions for the account', async t => {
  const key = 'regression-test-only-not-a-real-secret';
  const old = process.env.JWT_SECRET;
  process.env.JWT_SECRET = key;
  const fake = { _id: '000000000000000000000001', role: 'admin', tokenVersion: 2, save: async function () { return this; } };
  const original = User.findById;
  User.findById = () => { const p = Promise.resolve(fake); p.select = async () => fake; return p; };
  t.after(() => { User.findById = original; if (old === undefined) delete process.env.JWT_SECRET; else process.env.JWT_SECRET = old; });
  const server = app.listen(0, '127.0.0.1');
  await once(server, 'listening');
  t.after(() => new Promise(resolve => server.close(resolve)));
  const base = 'http://127.0.0.1:' + server.address().port;
  assert.equal((await fetch(base + '/api/auth/logout', { method: 'POST' })).status, 401);
  const r = await fetch(base + '/api/auth/logout', { method: 'POST', headers: { Authorization: 'Bearer ' + jwt.sign({ id: fake._id, ver: 2 }, key, { algorithm: 'HS256' }) } });
  assert.equal(r.status, 200);
  assert.equal(fake.tokenVersion, 3);
  assert.equal(r.headers.get('cache-control'), 'no-store');
});

test('responses carry framing, referrer, and nosniff headers', async t => {
  const server = app.listen(0, '127.0.0.1');
  await once(server, 'listening');
  t.after(() => new Promise(resolve => server.close(resolve)));
  const r = await fetch('http://127.0.0.1:' + server.address().port + '/api/unknown');
  assert.equal(r.headers.get('x-frame-options'), 'DENY');
  assert.equal(r.headers.get('referrer-policy'), 'strict-origin-when-cross-origin');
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
