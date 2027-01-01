// Takes pictures of the real product for the film: start `bloodsaw demo`, then node shoot.mjs BASE KEY
// Everything that moves in the film is left out of the pictures. Where it was goes into places.json.
import { createRequire } from 'node:module'; import fs from 'node:fs';
const { chromium } = createRequire(import.meta.dirname + '/../tools/package.json')('playwright-core');
const [,, base, key] = process.argv, out = import.meta.dirname + '/shots'; fs.mkdirSync(out, { recursive: true });
const ask = (p, body) => fetch(base + p, { method: 'POST', headers: { Authorization: 'Bearer ' + key, 'content-type': 'application/json' }, body: JSON.stringify(body) }).then(r => r.json());
const find = (query, sort = 'timestamp', limit = 1) => ask('/api/v2/logs/events/search', { filter: { query, from: 'now-2d', to: 'now' }, sort, page: { limit } }).then(r => r.data.map(d => d.attributes));
// The bad night: from half an hour before the release to half an hour after the rollback.
// The film says 02:31, so that is when the first checkout has to fail.
const began = new Date((await find('service:shop "checkout failed"'))[0].timestamp).toLocaleTimeString('en-GB', { hour: '2-digit', minute: '2-digit' }); if (began !== '02:31') { console.error(`The trouble of this demo begins at ${began}, and the film says 02:31. Start a new demo between 04:10 and midnight.`); process.exit(1); }
const release = Date.parse((await find('service:orders "4.7.0"'))[0].timestamp), night = `from=${release - 18e5}&to=${release + 57e5}`;
const b = await chromium.launch({ channel: 'chrome', headless: true }), places = {};
const p = await (await b.newContext({ viewport: { width: 1600, height: 900 }, deviceScaleFactor: 2.4, colorScheme: 'light' })).newPage();
await p.goto(`${base}/login?key=${key}`);
const open = async path => { await p.goto(base + path); await p.evaluate(() => document.fonts.ready); await p.waitForTimeout(900); };
const boxes = sel => p.evaluate(sel => [...document.querySelectorAll(sel)].map(e => { const r = e.getBoundingClientRect(), y = getComputedStyle(e); return { x: r.x, y: r.y, w: r.width, h: r.height, text: e.textContent, fill: y.fill, ink: y.color, side: y.borderLeftColor }; }), sel);
const without = async (name, css) => { const tag = await p.addStyleTag({ content: css }); await p.screenshot({ path: `${out}/${name}.png` }); await tag.evaluate(e => e.remove()); };

// The lines, without the chart and the blade that it stands on
await open('/?' + night);
places.lines = { chart: (await boxes('.chart svg'))[0], most: (await boxes('.chart .most'))[0], blade: (await boxes('.chart .blade'))[0], bars: (await boxes('.chart rect')).map(({ x, y, w, h, fill }) => ({ x, y, w, h, fill })), times: (await boxes('.chart .blade span')).map(({ x, w, text }) => ({ x, w, text })), total: (await boxes('.sum .total'))[0], speed: (await boxes('.sum .speed'))[0] };
await without('lines-empty', '.chart{visibility:hidden}');
// The errors of that night, by kind
await open('/patterns?' + night + '&q=' + encodeURIComponent('status:(error OR critical OR emergency)'));
places.kinds = { rows: await boxes('.alike'), counts: await boxes('.alike > b'), words: await boxes('.alike p'), graphs: await boxes('.alike svg'), total: (await boxes('.sum .total'))[0], speed: (await boxes('.sum .speed'))[0] };
await p.screenshot({ path: `${out}/kinds.png` });
await without('kinds-empty', '.alike,.sum .total{visibility:hidden}');
// Lines as they came, to rain down before they are sorted
const errors = await find('status:(error OR critical OR emergency)', 'timestamp', 400); places.errors = errors.filter((_, i) => i % 5 === 0).map(e => [e.status, e.message.split('\n')[0].slice(0, 150)]);
fs.writeFileSync(`${out}/places.json`, JSON.stringify(places)); await b.close();
console.log(places.lines.bars.length, 'bars;', places.lines.total.text, places.lines.speed.text, ';', places.kinds.rows.length, places.kinds.total.text, places.kinds.speed.text, ';', places.errors.length, 'errors');
