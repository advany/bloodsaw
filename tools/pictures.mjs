// Takes the pictures in docs/ of the demo, light and dark: node tools/pictures.mjs ./bloodsaw [only these, with commas]. Needs Chrome.
import { createRequire } from 'node:module'; import { spawn, execFileSync } from 'node:child_process'; import fs from 'node:fs'; import http from 'node:http'; import os from 'node:os'; import path from 'node:path';
const need = createRequire(import.meta.url), { chromium } = need('playwright-core'), root = new URL('..', import.meta.url).pathname, port = +(process.env.PORT ?? 7790), home = 'http://localhost:' + port, wait = ms => new Promise(r => setTimeout(r, ms));
const only = (process.argv[3] ?? '').split(',').filter(Boolean), dir = fs.mkdtempSync(path.join(process.env.TMP_IN ?? os.tmpdir(), 'pictures-')), server = spawn(process.argv[2], ['demo', '--data', dir + '/d', '--port', String(port)], { env: { ...process.env, BLOODSAW_KEY: 'k' }, stdio: 'ignore' });
while (!await fetch(home + '/health').then(r => r.ok, () => false)) await wait(100);
const ask = (p, body) => fetch(home + p, { method: 'POST', headers: { Authorization: 'Bearer k', 'content-type': 'application/json' }, body: JSON.stringify(body) }).then(r => r.json());

// The bad night: from half an hour before the release to half an hour after the rollback.
const found = await ask('/api/v2/logs/events/search', { filter: { query: 'service:orders "4.7.0"', from: 'now-2d', to: 'now' }, sort: 'timestamp', page: { limit: 1 } }), begin = Date.parse(found.data[0].attributes.timestamp), night = `from=${begin - 18e5}&to=${begin + 57e5}`;
// Somebody answers the webhook of an alert, as Slack would.
const hook = http.createServer((q, r) => { q.resume(); r.end('ok'); }).listen(0, '127.0.0.1'); await new Promise(r => hook.once('listening', r)); const webhook = `http://127.0.0.1:${hook.address().port}/night-shift`;
await ask('/api/alerts', { name: 'Failed checkouts', query: 'service:shop @http.status_code:>=500', more_than: 20, minutes: 5, webhook });
await ask('/api/alerts', { name: 'A cellar gets warm', query: 'service:cellar @celsius:>7', more_than: 5, minutes: 10, webhook });
const pages = { lines: '/?' + night, patterns: '/patterns?' + night + '&q=' + encodeURIComponent('status:(error OR critical OR emergency)'), alerts: '/alerts', phone: '/?' + night + '&q=' + encodeURIComponent('status:error') };

while (!(await fetch(home + '/api/alerts', { headers: { Authorization: 'Bearer k' } }).then(r => r.json())).alerts.some(a => a.since)) await wait(300);
const b = await chromium.launch({ channel: 'chrome' }), taken = [];
for (const colorScheme of ['light', 'dark']) {
  const end = colorScheme === 'dark' ? '-dark' : '';
  for (const [name, to] of Object.entries(pages)) {
    if (only.length && !only.includes(name)) continue;
    const phone = name === 'phone', w = await (await b.newContext({ viewport: phone ? { width: 390, height: 844 } : { width: 1360, height: 850 }, deviceScaleFactor: phone ? 2 : 1.5, isMobile: phone, colorScheme })).newPage();
    w.on('pageerror', e => { console.log(name, 'page error:', e.message); process.exitCode = 1; });
    await w.goto(home + '/login?key=k'); await w.goto(home + to); await w.evaluate(() => document.fonts.ready); await wait(900);
    const wide = await w.evaluate(() => document.documentElement.scrollWidth - innerWidth); if (wide > 0) { console.log(name, 'is', wide, 'pixels too wide'); process.exitCode = 1; }
    const file = `${root}docs/${name}${end}.png`; await w.screenshot({ path: file }); taken.push(file); console.log(name + end); await w.close();
  }
}
await b.close(); hook.close(); server.kill(); await wait(400); fs.rmSync(dir, { recursive: true });
// 256 colours are enough for these pages, and take a third of the space.
execFileSync('python3', ['-c', `import sys; from PIL import Image\nfor f in sys.argv[1:]: Image.open(f).convert('RGB').quantize(256, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE).save(f, optimize=True)`, ...taken]);
