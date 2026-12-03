const fs = require('node:fs');
const vm = require('node:vm');
for (const file of ['frontend/public/index.html','frontend/public/admin/index.html']) {
  const html = fs.readFileSync(file,'utf8');
  for (const match of html.matchAll(/<script\b([^>]*)>([\s\S]*?)<\/script>/gi)) {
    if (/src\s*=|application\/ld\+json/i.test(match[1])) continue;
    new vm.Script(match[2],{filename:file});
  }
  console.log('Inline scripts valid:',file);
}
