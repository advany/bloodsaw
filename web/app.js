// The page. It asks /api/view for everything it shows, and draws it. Text from logs is only ever set as text, never as HTML.

const h = (tag, props = {}, ...kids) => {
  const e = document.createElement(tag);
  for (const [k, v] of Object.entries(props ?? {})) {
    if (v == null || v === false) continue;
    if (k.startsWith('on')) e.addEventListener(k.slice(2), v); else if (k === 'style') for (const [p, x] of Object.entries(v)) e.style.setProperty(p, x); else if (k in e && k !== 'list' && typeof v !== 'string') e[k] = v; else e.setAttribute(k, v === true ? '' : v);
  }
  e.append(...kids.flat(9).filter(x => x != null && x !== false)); return e;
};
const svg = (tag, props = {}, ...kids) => { const e = document.createElementNS('http://www.w3.org/2000/svg', tag); for (const [k, v] of Object.entries(props)) e.setAttribute(k, v); e.append(...kids); return e; };
const num = n => Number(n?.['='] ?? n).toLocaleString('en'), short = n => n < 10000 ? num(n) : n < 1e6 ? (n / 1e3).toFixed(n < 1e5 ? 1 : 0) + 'K' : n < 1e9 ? (n / 1e6).toFixed(n < 1e8 ? 1 : 0) + 'M' : (n / 1e9).toFixed(1) + 'B';
const size = n => { const u = ['bytes', 'KB', 'MB', 'GB', 'TB']; let i = 0; while (n >= 1000 && i < 4) { n /= 1000; i++; } return (i && n < 10 ? n.toFixed(1) : Math.round(n)) + ' ' + u[i]; };
const get = async (path, body) => {
  const r = await fetch(path, body ? { method: 'POST', body: JSON.stringify(body) } : {});
  if (r.status === 401 || r.redirected) { location.href = '/login?next=' + encodeURIComponent(location.pathname + location.search); throw new Error('login'); }
  const j = exact(await r.text()); if (!r.ok) throw new Error(j.errors?.[0] ?? r.statusText); return j;
};
/** Reads JSON. A browser rounds very long numbers, and an id with another end is another id, so those stay text: {'=': '1234567890123456789'}. */
const exact = text => JSON.parse(text.replace(/"[^"\\]*(?:\\.[^"\\]*)*"|-?(?:\d{16,}(?:\.\d+)?|\d+\.\d{16,})(?:[eE][+-]?\d+)?/g, m => m[0] === '"' ? m : `{"=":"${m}"}`));
const json = v => v?.['='] ?? (Array.isArray(v) ? `[${v.map(json).join(', ')}]` : v && typeof v === 'object' ? `{${Object.entries(v).map(([k, x]) => `${JSON.stringify(k)}: ${json(x)}`).join(', ')}}` : JSON.stringify(v));
const plain = v => typeof v === 'string' ? v : json(v);

// From bad to good, in the order in which the bars are stacked from the blade up.
const LEVELS = [['critical', 'critical', ['critical', 'alert', 'emergency']], ['error', 'error', ['error']], ['warn', 'warn', ['warn']], ['notice', 'notice', ['notice']], ['info', 'quiet', ['info']], ['ok', 'ok', ['ok']], ['debug', 'debug', ['debug']]];
const levelOf = s => LEVELS.find(l => l[2].includes(s)) ?? LEVELS[4], colorOf = s => `var(--${levelOf(s)[1]})`;
const RANGES = [['15m', 15 * 60e3, '15 min'], ['1h', 3600e3, '1 hour'], ['4h', 4 * 3600e3, '4 hours'], ['1d', 864e5, '1 day'], ['7d', 7 * 864e5, '7 days'], ['30d', 30 * 864e5, '30 days']];
const STEPS = [1, 2, 5, 10, 15, 30, 60, 120, 300, 600, 900, 1800, 3600, 7200, 10800, 21600, 43200, 86400, 172800, 604800].map(s => s * 1000);

const NAMES = { '/patterns': 'Patterns', '/alerts': 'Alerts', '/setup': 'Set up' };

let state, status = {}, fields = [], last = null, timer = 0, turn = 0, open = null;
const read = () => { const p = new URLSearchParams(location.search); state = { page: location.pathname, q: p.get('q') ?? '', range: p.get('range') ?? '1h', from: +p.get('from') || 0, to: +p.get('to') || 0, live: p.has('live'), facets: p.get('facets')?.split(',') ?? null }; if (state.from) state.range = ''; };
const go = (change, page = state.page) => {
  Object.assign(state, change); state.page = page;
  const p = new URLSearchParams(); if (state.q) p.set('q', state.q);
  if (state.from) { p.set('from', state.from); p.set('to', state.to); } else if (state.range !== '1h') p.set('range', state.range);
  if (state.live) p.set('live', ''); if (state.facets) p.set('facets', state.facets.join(','));
  history.pushState(null, '', page + (p.size ? '?' + p : '')); open = null; draw();
};
addEventListener('popstate', () => { read(); draw(); });

// ---------------------------------------------------------------------------------------------------------------------
// The search

/** The parts of a search, as they were typed: words, fields and what stands between brackets. */
const parts = q => q.match(/-?(?:\\.|[^\s"()\\]|"(?:[^"\\]|\\.)*"|\((?:[^()"]|"(?:[^"\\]|\\.)*")*\))+/g) ?? [];
const quote = v => /^[\w.\-/@]+$/.test(v) && !/^-/.test(v) ? v : `"${v.replace(/["\\]/g, '\\$&')}"`;
const named = field => field.replace(/[\s()":\\*?]/g, '\\$&') + ':';
const term = (field, value) => named(field) + quote(plain(value));
const has = t => parts(state.q).includes(t);
const toggle = t => { const opposite = t.startsWith('-') ? t.slice(1) : '-' + t, all = parts(state.q).filter(x => x !== opposite); go({ q: (all.includes(t) ? all.filter(x => x !== t) : [...all, t]).join(' ') }); };

function searchBar() {
  const input = h('input', { type: 'text', value: state.q, spellcheck: false, autocomplete: 'off', autocapitalize: 'off', 'aria-label': 'Search', placeholder: 'service:web status:error "connection refused"' });
  const hints = h('div', { class: 'hints', hidden: true, role: 'listbox' }); let list = [], at = -1;
  const close = () => { hints.hidden = true; at = -1; };
  const word = () => { const to = input.selectionStart, from = Math.max(input.value.lastIndexOf(' ', to - 1), input.value.lastIndexOf('(', to - 1)) + 1; return [from, to, input.value.slice(from, to).replace(/^-/, '')]; };
  const show = () => {
    const [, , w] = word(), colon = w.indexOf(':'), known = Object.fromEntries((last?.facets ?? []).map(f => [f.field, f.values]));
    if (colon > 0 && known[w.slice(0, colon)]) list = known[w.slice(0, colon)].filter(v => plain(v[0]).toLowerCase().startsWith(w.slice(colon + 1).toLowerCase())).slice(0, 8).map(v => [term(w.slice(0, colon), v[0]), short(v[1])]);
    else if (w && colon < 0) list = fields.filter(f => f[0].toLowerCase().includes(w.toLowerCase()) && f[0] !== 'message').slice(0, 8).map(f => [named(f[0]), short(f[1])]); else list = [];
    hints.replaceChildren(...list.map(([t, n], i) => h('button', { type: 'button', role: 'option', 'aria-selected': String(i === at), onmousedown: e => { e.preventDefault(); take(i); } }, h('span', {}, t), h('span', {}, n))));
    hints.hidden = !list.length;
  };
  const take = i => { const [from, to] = word(), minus = input.value[from] === '-' ? '-' : '', t = list[i][0]; input.setRangeText(minus + t + (t.endsWith(':') ? '' : ' '), from, to, 'end'); at = -1; show(); input.focus(); };
  input.addEventListener('input', () => { at = -1; show(); }); input.addEventListener('blur', close);
  input.addEventListener('keydown', e => {
    if (e.key === 'ArrowDown' && !hints.hidden) { at = (at + 1) % list.length; show(); e.preventDefault(); } else if (e.key === 'ArrowUp' && !hints.hidden) { at = (at + list.length) % (list.length + 1) - 1; show(); e.preventDefault(); }
    else if (e.key === 'Escape') close(); else if ((e.key === 'Enter' || e.key === 'Tab') && at >= 0) { take(at); e.preventDefault(); } else if (e.key === 'Enter') { close(); go({ q: input.value.trim() }); }
  });
  return h('div', { class: 'search', role: 'search' }, input, state.q ? h('button', { type: 'button', onclick: () => go({ q: '' }) }, 'Clear') : null, state.q ? h('button', { type: 'button', onclick: save }, 'Save') : null, hints);
}
async function save() { const name = prompt('A name for this search', state.q); if (!name) return; await get('/api/settings', { views: [...status.views, { name, query: state.q }] }); await about(); draw(); }

const askBar = () => h('div', { class: 'ask' }, searchBar(),
  h('div', { class: 'ranges' }, RANGES.map(([id, , label]) => h('button', { type: 'button', 'aria-pressed': String(state.range === id), onclick: () => go({ range: id, from: 0, to: 0 }) }, label)),
    state.from ? h('button', { type: 'button', 'aria-pressed': 'true', onclick: () => go({ range: '1h', from: 0, to: 0 }) }, span(state.from, state.to)) : null),
  state.page === '/' ? h('button', { type: 'button', class: 'live', 'aria-pressed': String(state.live), onclick: () => go({ live: !state.live, ...(state.from ? { from: 0, to: 0, range: '15m' } : {}) }) }, h('i'), 'Live') : null);
const clock = (t, s) => new Date(t).toLocaleTimeString('en-GB', { hour: '2-digit', minute: '2-digit', ...(s ? { second: '2-digit' } : {}) }), day = t => new Date(t).toLocaleDateString('en-GB', { day: 'numeric', month: 'short' });
const span = (a, b) => day(a) === day(b) ? `${day(a)}, ${clock(a)} to ${clock(b)}` : `${day(a)} ${clock(a)} to ${day(b)} ${clock(b)}`;

const times = () => {
  const now = Date.now(), long = RANGES.find(r => r[0] === state.range)?.[1] ?? 3600e3, to = state.from ? state.to : now, from = state.from || now - long;
  const step = STEPS.find(s => (to - from) / s <= 110) ?? STEPS.at(-1); return { from, to, step };
};

// ---------------------------------------------------------------------------------------------------------------------
// The chart

function chart(v, { from, to, step }) {
  const a = Math.floor(from / step) * step, n = Math.max(Math.ceil((to - a) / step), 1), bars = Array.from({ length: n }, () => ({}));
  for (const [t, s, k] of v.chart) { const i = Math.round((t - a) / step); if (i >= 0 && i < n) { const l = levelOf(s)[0]; bars[i][l] = (bars[i][l] ?? 0) + k; } }
  const sums = bars.map(b => Object.values(b).reduce((x, y) => x + y, 0)), top = Math.max(...sums, 1), H = 138, gap = n > 70 ? .16 : .1, g = svg('svg', { viewBox: `0 0 ${n} ${H}`, preserveAspectRatio: 'none', 'aria-hidden': 'true' });
  g.append(svg('line', { class: 'rule', x1: 0, x2: n, y1: 20, y2: 20 }));
  bars.forEach((b, i) => { let y = H; for (const [l, c] of LEVELS) if (b[l]) { const s = Math.max(b[l] / top * (H - 20), 1.2); y -= s; g.append(svg('rect', { x: i + gap / 2, width: 1 - gap, y, height: Math.max(s - (y > 24 && s > 3 ? .8 : 0), 1), fill: `var(--${c})` })); } });
  const blade = h('div', { class: 'blade' }, h('i')), every = [1, 2, 3, 4, 5, 6, 10, 12, 15, 20, 24, 30, 48, 60].find(k => n / k <= (innerWidth < 700 ? 4 : 9)) ?? 30, long = to - from > 2 * 864e5;
  for (let i = 0; i < n; i++) { const t = a + i * step, local = t - new Date(t).getTimezoneOffset() * 60e3; if (Math.round(local / step) % every === 0 && i / n > .03 && i / n < .97) blade.append(h('span', { style: { left: (i + .5) / n * 100 + '%' } }, long ? day(t) + (step < 864e5 && every * step < 864e5 ? ' ' + clock(t) : '') : clock(t, step < 60e3))); }
  const tip = h('div', { class: 'tip', hidden: true }), drag = h('div', { class: 'drag', hidden: true }), box = h('div', { class: 'chart', role: 'img', 'aria-label': `${num(v.total)} lines over time. The most in one bar is ${num(top)}.` }, g, h('span', { class: 'most' }, num(top)), blade, drag, tip);
  let start = null; const where = e => { const r = box.getBoundingClientRect(); return Math.min(Math.max((e.clientX - r.left) / r.width, 0), 1); };
  box.onpointermove = e => {
    const x = where(e), i = Math.min(Math.floor(x * n), n - 1), t = a + i * step; if (start != null) { drag.hidden = false; drag.style.left = Math.min(x, start) * 100 + '%'; drag.style.width = Math.abs(x - start) * 100 + '%'; }
    tip.hidden = false; tip.replaceChildren(h('b', {}, `${day(t)}, ${clock(t, step < 60e3)}${step >= 60e3 ? ' to ' + clock(t + step) : ''}`), ...LEVELS.filter(([l]) => bars[i][l]).map(([l, c]) => h('div', {}, h('i', { style: { background: `var(--${c})` } }), h('span', {}, l), h('span', {}, num(bars[i][l])))), sums[i] ? '' : h('div', {}, 'no lines'));
    tip.style.left = x < .6 ? `calc(${x * 100}% + 14px)` : 'auto'; tip.style.right = x < .6 ? 'auto' : `calc(${(1 - x) * 100}% + 14px)`;
  };
  box.onpointerleave = () => { tip.hidden = true; if (start == null) drag.hidden = true; };
  box.onpointerdown = e => { start = where(e); box.setPointerCapture(e.pointerId); };
  box.onpointerup = e => { const x = where(e), s = start; start = null; drag.hidden = true; if (s == null) return; let p = Math.min(s, x), q = Math.max(s, x); if (q - p < .008) { const i = Math.min(Math.floor(x * n), n - 1); p = i / n; q = (i + 1) / n; } go({ from: Math.round(a + p * n * step), to: Math.round(a + q * n * step), range: '', live: false }); };
  return box;
}

const legend = v => { const n = {}; for (const [, s, k] of v.chart) { const l = levelOf(s)[0]; n[l] = (n[l] ?? 0) + k; } return LEVELS.filter(([l]) => n[l]).map(([l, c, all]) => { const t = all.length > 1 ? `status:(${all.join(' OR ')})` : 'status:' + l; return h('button', { type: 'button', class: 'key', 'aria-pressed': String(has(t)), title: has(t) ? 'Show all lines again' : `Only ${l}`, onclick: () => toggle(t) }, h('i', { style: { background: `var(--${c})` } }), h('b', {}, short(n[l])), l); }); };

// ---------------------------------------------------------------------------------------------------------------------
// Lines

/** The words of the search, to mark them in the lines. */
const wanted = () => parts(state.q).filter(t => !t.startsWith('-') && !/^(OR|AND|NOT)$/.test(t) && !/^[\w@.]+:/.test(t)).map(t => t.replace(/^\(|\)$|^"|"$|[*\\]/g, '')).filter(t => t.length > 1);
function marked(text) {
  const words = wanted().map(w => w.replace(/[.*+?^${}()|[\]\\]/g, '\\$&').replace(/\s+/g, '\\W+')), out = [], re = new RegExp((words.length ? `(\\b(?:${words.join('|')})\\b)|` : '(?!)()|') + `((?:[\\w.:\\-/]*\\d[\\w.:\\-/]*))`, 'gi'); let at = 0;
  for (const m of text.slice(0, 4000).matchAll(re)) { if (m.index > at) out.push(text.slice(at, m.index)); out.push(h(m[1] ? 'mark' : 'em', {}, m[0])); at = m.index + m[0].length; }
  out.push(text.slice(at, 4000)); return out;
}
const value = (l, k) => l.fields.find(f => f[0] === k)?.[1];
/** What to show of a line without a message: its attributes. */
const inside = l => l.fields.filter(f => f[0][0] === '@').slice(0, 14).flatMap(([k, v]) => [h('u', {}, k.slice(1) + '='), plain(v).slice(0, 200) + ' ']);

/** What to show behind a short message: the fields that say more. */
const beside = l => l.fields.filter(f => f[0][0] === '@' && !/^@(level|time|pid|otel\.|syslog\.)/.test(f[0]) && plain(f[1]).length < 80).slice(0, 6).map(([k, v]) => h('u', {}, ' ' + k.slice(1) + '=', h('span', {}, plain(v))));

function line(l, fresh) {
  const s = value(l, 'status') ?? 'info', message = value(l, 'message'), color = { '--s': colorOf(s) }, wide = times().to - times().from > 864e5, t = new Date(l.ts);
  const row = h('button', { type: 'button', class: 'one' + (fresh ? ' fresh' : ''), style: color, 'aria-expanded': String(open === l.id), 'aria-label': `${s} line`, onclick: () => { open = open === l.id ? null : l.id; row.replaceWith(...line(l)); box?.remove(); } },
    h('time', { title: l.ts }, wide ? `${day(t)} ${clock(t)}` : clock(t, true) + '.' + l.ts.slice(20, 23)), h('span', { class: 'who' }, value(l, 'service') ?? value(l, 'source') ?? value(l, 'host') ?? ''), h('span', { class: 'what' }, message == null ? inside(l) : [marked(plain(message)), plain(message).length < 90 && !plain(message).includes('\n') ? beside(l) : null]));
  const box = open === l.id ? whole(l, color) : null; return box ? [row, box] : [row];
}

function whole(l, color) {
  const order = k => k === 'message' ? 0 : ['status', 'service', 'host', 'source'].includes(k) ? 1 : k[0] !== '@' ? 2 : 3, at = Date.parse(l.ts), message = value(l, 'message'), host = value(l, 'host'), service = value(l, 'service');
  const pretty = message == null ? null : plain(message);
  return h('div', { class: 'whole', style: color }, pretty == null ? null : h('pre', {}, pretty),
    h('div', { class: 'do' }, h('button', { type: 'button', onclick: () => go({ q: service ? term('service', service) : host ? term('host', host) : '', from: at - 30e3, to: at + 30e3, range: '', live: false }) }, 'What happened around it'),
      value(l, 'trace_id') ? h('button', { type: 'button', onclick: () => go({ q: term('trace_id', value(l, 'trace_id')) }) }, 'All lines of this trace') : null,
      h('button', { type: 'button', onclick: e => { navigator.clipboard.writeText(`{\n${[['timestamp', l.ts], ...l.fields].map(([k, v]) => `  ${JSON.stringify(k)}: ${json(v)}`).join(',\n')}\n}`); e.target.textContent = 'Copied'; } }, 'Copy as JSON')),
    h('table', {}, h('tbody', {}, h('tr', {}, h('td', {}, 'time'), h('td', {}, l.ts), h('td')), ...l.fields.filter(f => f[0] !== 'message').sort((a, b) => order(a[0]) - order(b[0]) || (a[0] < b[0] ? -1 : 1)).map(([k, v]) => {
      const one = x => typeof x !== 'object' || x?.['='], list = Array.isArray(v) ? v.filter(one) : [v], simple = one(v) || Array.isArray(v) && list.length;
      return h('tr', {}, h('td', {}, k), h('td', {}, plain(v)), h('td', {}, simple ? [h('button', { type: 'button', title: 'Only lines with this', onclick: () => toggle(term(k, list[0])) }, 'Only'), h('button', { type: 'button', title: 'Only lines without this', onclick: () => toggle('-' + term(k, list[0])) }, 'Without')] : null)); }))));
}

const standard = ['status', 'service', 'source', 'host'];
function facets(v) {
  const shown = v.facets.filter(f => f.values.length), rest = fields.filter(f => !standard.includes(f[0]) && f[0] !== 'message' && f[2] < 5000 && !(state.facets ?? []).includes(f[0]));
  return h('details', { class: 'facets', open: innerWidth > 900 }, h('summary', {}, 'Filter'),
    shown.map(f => { const top = f.values[0][1]; let all = false; const list = h('div'), put = () => list.replaceChildren(...f.values.slice(0, all ? 50 : 6).map(([x, n]) => { const t = term(f.field, x); return h('button', { type: 'button', class: 'value', 'aria-pressed': String(has(t)), title: plain(x), style: { '--w': n / top * 100 + '%' }, onclick: () => toggle(t) }, f.field === 'status' ? h('i', { style: { background: colorOf(x) } }) : null, h('span', {}, plain(x)), h('b', {}, short(n))); }), f.values.length > 6 ? h('button', { type: 'button', class: 'more', onclick: () => { all = !all; put(); } }, all ? 'Fewer' : `${num(f.different - 6)} more`) : ''); put();
      return h('section', { class: 'facet' }, h('header', {}, h('h2', {}, f.field), standard.includes(f.field) ? null : h('button', { type: 'button', onclick: () => go({ facets: state.facets.filter(x => x !== f.field) }) }, 'Remove')), list); }),
    rest.length ? h('section', { class: 'facet' }, h('header', {}, h('h2', {}, 'Other fields')), h('div', { class: 'fields' }, rest.map(f => h('button', { type: 'button', class: 'value', title: 'Show its values', onclick: () => go({ facets: [...(state.facets ?? []), f[0]] }) }, h('span', {}, f[0]), h('b', {}, short(f[1])))))) : null);
}

async function linesPage(main) {
  const mine = ++turn, t = times(), body = h('div'), ask = { query: state.q, from: String(Math.round(t.from)), to: String(Math.round(t.to)), step: t.step, facets: [...standard, ...(state.facets ?? [])], lines: 100 };
  main.replaceChildren(askBar(), body); if (last) paint(body, last, t, new Set(), true);
  const again = async first => {
    const now = times(); let v; try { v = await get('/api/view', { ...ask, from: String(Math.round(now.from)), to: String(Math.round(now.to)) }); } catch (e) { if (mine === turn) body.replaceChildren(h('div', { class: 'wrong', role: 'alert' }, e.message + '.')); return; }
    if (mine !== turn) return; const known = first ? null : new Set(last.lines.map(l => l.id)); last = v; paint(body, v, now, known);
    if (first) get('/api/fields?from=' + Math.round(now.from) + '&to=' + Math.round(now.to)).then(f => { if (mine === turn) { fields = f.fields; paint(body, last, now, new Set(last.lines.map(l => l.id))); } });
    if (state.live) timer = setTimeout(() => again(false), document.hidden ? 5000 : 1500);
  };
  await again(true);
}

function paint(body, v, t, known) {
  const named = v.lines.some(l => value(l, 'service') ?? value(l, 'source') ?? value(l, 'host')), list = h('div', { class: 'lines' + (named ? '' : ' plain') }, v.lines.length ? v.lines.flatMap(l => line(l, known && !known.has(l.id))) : nothing(v)), more = h('button', { type: 'button', class: 'next' }, 'Older lines');
  let end = v.lines.at(-1)?.id; more.onclick = async () => { more.textContent = 'Reading…'; const n = await get('/api/view', { query: state.q, from: String(Math.round(t.from)), to: String(Math.round(t.to)), lines: 200, after: end }); end = n.lines.at(-1)?.id; more.before(...n.lines.flatMap(l => line(l))); more.textContent = 'Older lines'; if (n.lines.length < 200) more.remove(); };
  if (v.lines.length === 100) list.append(more);
  body.className = state.live ? 'sawing' : '';
  const old = body.querySelector('.facets'), was = old && [...old.querySelectorAll('.fields')].map(x => x.scrollTop), side = facets(v);
  body.replaceChildren(h('div', { class: 'sum' }, h('span', { class: 'total' }, num(v.total), h('small', {}, v.total === 1 ? 'line' : 'lines')), legend(v), h('span', { class: 'speed' }, `Looked through ${short(v.scanned)} lines in ${v.took < 10 ? v.took.toFixed(1) : Math.round(v.took)} ms`)), chart(v, t), h('div', { class: 'desk' }, side, list));
  if (was) side.querySelectorAll('.fields').forEach((x, i) => x.scrollTop = was[i] ?? 0); if (old && innerWidth <= 900) side.open = old.open;
}
const nothing = v => h('div', { class: 'none' }, status.lines ? [h('b', {}, 'No line fits. '), v.scanned ? 'Try a longer time, or fewer words. A word is found as a whole: use timeout* for timeouts too.' : 'There are no lines at all in this time. Try a longer one.'] : [h('b', {}, 'Nothing has come in yet. '), 'The page Set up shows how to send your lines here.']);

// ---------------------------------------------------------------------------------------------------------------------
// Lines that look alike

async function patternsPage(main) {
  const mine = ++turn, t = times(), body = h('div'); main.replaceChildren(askBar(), body);
  let v; try { v = await get('/api/view', { query: state.q, from: String(Math.round(t.from)), to: String(Math.round(t.to)), step: t.step * 2, patterns: true }); } catch (e) { if (mine === turn) body.replaceChildren(h('div', { class: 'wrong', role: 'alert' }, e.message + '.')); return; }
  if (mine !== turn) return; const from = Math.floor(t.from / t.step / 2) * t.step * 2, n = Math.ceil((t.to - from) / t.step / 2);
  body.replaceChildren(h('div', { class: 'sum' }, h('span', { class: 'total' }, num(v.different), h('small', {}, v.different === 1 ? 'kind of line' : 'kinds of lines')), h('span', { class: 'speed' }, `Sorted ${short(v.total)} lines in ${v.took < 10 ? v.took.toFixed(1) : Math.round(v.took)} ms`)),
    ...(v.patterns.length ? v.patterns.map(p => {
      const worst = LEVELS.find(l => l[2].some(s => p.status[s])) ?? LEVELS[4], top = Math.max(...p.steps.map(s => s[1]), 1), g = svg('svg', { viewBox: `0 0 ${n} 26`, preserveAspectRatio: 'none', 'aria-hidden': 'true' });
      for (const [at, k] of p.steps) { const i = Math.round((at - from) / t.step / 2), s = Math.max(k / top * 26, 1.5); g.append(svg('rect', { x: i + .1, width: .8, y: 26 - s, height: s, fill: `var(--${worst[1]})` })); }
      const born = p.first > t.from + (t.to - t.from) * .1;
      return h('button', { type: 'button', class: 'alike', title: 'Show these lines', style: { '--s': `var(--${worst[1]})` }, onclick: () => go({ q: p.search }, '/') }, h('b', {}, short(p.count)), g, h('p', {}, p.text.map(x => x == null ? h('i', {}, '…') : x)), born ? h('span', { class: 'new' }, `First seen ${day(p.first)}, ${clock(p.first, true)}`) : null);
    }) : [h('div', { class: 'none' }, h('b', {}, 'No lines with a message in this time.'))]), v.different > v.patterns.length ? h('p', { class: 'soft', style: { 'margin-top': '14px' } }, `The ${v.patterns.length} most common kinds are here, of ${num(v.different)}.`) : '');
}

// ---------------------------------------------------------------------------------------------------------------------
// Alerts

async function alertsPage(main) {
  const mine = ++turn, { alerts } = await get('/api/alerts'); if (mine !== turn) return; const wrong = h('p', { class: 'bad', role: 'alert' }), input = (name, props) => h('input', { name, ...props });
  const form = h('form', { class: 'make', onsubmit: async e => {
    e.preventDefault(); const f = new FormData(form); wrong.textContent = '';
    try { await get('/api/alerts', { name: f.get('name'), query: f.get('query'), more_than: +f.get('more_than'), minutes: +f.get('minutes'), webhook: f.get('webhook') }); draw(); } catch (x) { wrong.textContent = x.message + '.'; } } },
    h('h2', {}, 'New alert'), h('label', {}, 'Name', input('name', { required: true, placeholder: 'Checkout is failing' })), h('label', {}, 'Search', input('query', { class: 'mono', value: state.q, placeholder: 'service:checkout status:error' })),
    h('div', { class: 'say' }, 'Tell me when there are more than', input('more_than', { type: 'number', min: 0, value: '10', required: true, 'aria-label': 'Number of lines' }), 'lines in', input('minutes', { type: 'number', min: 1, max: 1440, value: '5', required: true, 'aria-label': 'Minutes' }), 'minutes'),
    h('label', {}, 'Webhook, such as one of Slack or Discord', input('webhook', { type: 'url', required: true, placeholder: 'https://hooks.slack.com/services/…' })), wrong, h('button', { class: 'go' }, 'Add alert'));
  const act = (body) => async () => { try { const r = await get('/api/alerts', body); if (r.said) alert(r.said); draw(); } catch (e) { alert(e.message); } };
  main.replaceChildren(h('h1', {}, 'Alerts'), h('div', { class: 'cards' }, alerts.length ? alerts.map(a => h('div', { class: 'card ' + (a.paused ? 'off' : a.since ? 'on' : '') }, h('header', {}, h('h2', {}, a.name), h('div', { class: 'do' }, h('button', { type: 'button', onclick: () => go({ q: a.query, range: '1h', from: 0, to: 0 }, '/') }, 'Show lines'), h('button', { type: 'button', onclick: act({ test: a.id }) }, 'Try it'), h('button', { type: 'button', onclick: act({ id: a.id, paused: !a.paused }) }, a.paused ? 'Go on' : 'Pause'), h('button', { type: 'button', onclick: () => confirm(`Delete the alert ${a.name}?`) && act({ delete: a.id })() }, 'Delete'))),
    h('p', {}, h('code', {}, a.query || 'every line'), ` more than ${num(a.more_than)} in ${a.minutes === 1 ? 'a minute' : a.minutes + ' minutes'}`), h('p', { class: a.since ? 'bad' : 'soft' }, a.paused ? 'Paused' : a.since ? `Going off since ${day(a.since)}, ${clock(a.since)}: ${num(a.count)} lines now` : a.count > a.more_than ? `About to go off: ${num(a.count)} lines now` : `Quiet: ${num(a.count)} lines now`), a.trouble ? h('p', { class: 'bad' }, `The webhook didn’t take the last message: ${a.trouble}`) : null)) : h('p', { class: 'soft' }, 'There are none yet. An alert calls a webhook when too many lines fit a search.')), form);
}

// ---------------------------------------------------------------------------------------------------------------------
// Set up

let tab = 'Datadog Agent';
function setupPage(main) {
  // Some senders have a port of their own in mind, so the port is always there.
  ++turn; const home = status.home, key = status.send_key, plainHttp = home.startsWith('http:'), { protocol, hostname, port: own } = new URL(home), port = own || (plainHttp ? 80 : 443), whole = `${protocol}//${hostname}:${port}`, code = text => { const p = h('pre', {}, h('code', {}, text)); p.append(h('button', { type: 'button', onclick: e => { navigator.clipboard.writeText(text); e.target.textContent = 'Copied'; } }, 'Copy')); return p; };
  const ways = {
    'Datadog Agent': ['Change these lines in datadog.yaml, and restart the Agent. Everything else stays as it is, also your own API key.', `logs_enabled: true\nlogs_config:\n  logs_dd_url: "${hostname}:${port}"${key ? `\n  api_key: "${key}"` : ''}\n  use_http: true${plainHttp ? '\n  logs_no_ssl: true' : ''}
  # Puts the Agent's own tags on every line. Datadog does that by itself.
  expected_tags_duration: 87600h`],
    OpenTelemetry: ['In the Collector, add an exporter and use it for logs.', `exporters:\n  otlphttp/bloodsaw:\n    logs_endpoint: ${home}/v1/logs${key ? `\n    headers:\n      Authorization: "Bearer ${key}"` : ''}\n\nservice:\n  pipelines:\n    logs:\n      exporters: [otlphttp/bloodsaw]`],
    Filebeat: ['Bloodsaw answers as Elasticsearch does.', `output.elasticsearch:\n  hosts: ["${whole}/elastic"]${key ? `\n  username: "bloodsaw"\n  password: "${key}"` : ''}\nsetup.ilm.enabled: false\nsetup.template.enabled: false`],
    'Fluent Bit': ['', `[OUTPUT]\n    Name            es\n    Match           *\n    Host            ${hostname}\n    Port            ${port}${plainHttp ? '' : '\n    tls             On'}\n    Path            /elastic\n    Suppress_Type_Name On${key ? `\n    HTTP_User       bloodsaw\n    HTTP_Passwd     ${key}` : ''}`],
    Vector: ['', `[sinks.bloodsaw]\ntype = "elasticsearch"\ninputs = ["your_logs"]\nendpoints = ["${home}/elastic"]\napi_version = "v8"\nhealthcheck.enabled = false${key ? `\nauth.strategy = "basic"\nauth.user = "bloodsaw"\nauth.password = "${key}"` : ''}`],
    'Promtail, Alloy': ['Whatever sends to Loki only needs another address.', `clients:\n  - url: ${home}/loki/api/v1/push${key ? `\n    basic_auth:\n      username: bloodsaw\n      password: ${key}` : ''}`],
    Splunk: ['Programs with Splunk’s HTTP Event Collector, such as Docker, use this address and token.', `docker run --log-driver=splunk \\\n  --log-opt splunk-url=${home} \\\n  --log-opt splunk-token=${key || 'anything'} \\\n  --log-opt splunk-format=json --log-opt tag={{.Name}} your-image`],
    'syslog': ['Start Bloodsaw with --syslog 5514. This is for rsyslog:', `*.* action(type="omfwd" target="${hostname}" port="5514" protocol="tcp")`],
    'Files and curl': ['One line for each event, as text or as JSON.', `curl "${home}/lines?service=web"${key ? ` -H "Authorization: Bearer ${key}"` : ''} --data-binary @app.log`],
  };
  main.replaceChildren(h('h1', {}, 'Set up'), h('div', { class: 'how' },
    h('section', {}, h('h2', {}, 'Send your lines here'), h('div', { class: 'tabs' }, Object.keys(ways).map(k => h('button', { type: 'button', 'aria-pressed': String(k === tab), onclick: () => { tab = k; setupPage(main); } }, k))), ways[tab][0] ? h('p', {}, ways[tab][0]) : null, code(ways[tab][1])),
    h('section', {}, h('h2', {}, 'Connect your agent'), h('p', {}, 'Then ask it what went wrong last night. This is for Claude Code, and other agents take the same address and key.'), code(`claude mcp add --transport http bloodsaw ${home}/mcp --header "Authorization: Bearer ${status.key}"`)),
    h('section', {}, h('h2', {}, 'Ask from a script'), h('p', {}, 'These are the addresses and questions of Datadog’s API for logs.'), code(`curl ${home}/api/v2/logs/events/search \\\n  -H "DD-APPLICATION-KEY: ${status.key}" \\\n  -d '{"filter": {"query": "status:error", "from": "now-1h"}}'`)),
    h('section', {}, h('h2', {}, 'What is here'), h('p', {}, `${num(status.lines)} lines. They were ${size(status.raw)}, and take ${size(status.bytes)} here${status.bytes ? `, ${Math.round(status.raw / status.bytes)} times less` : ''}.`), status.full ? h('p', { class: 'bad' }, `The disk is full, so nothing more is taken. ${num(status.refused)} requests were sent back.`) : null, status.damaged ? h('p', { class: 'bad' }, `${size(status.damaged)} on the disk are damaged and can’t be read. Everything else is here.`) : null)));
}

// ---------------------------------------------------------------------------------------------------------------------

async function about() { status = await get('/api/status'); }
function draw() {
  clearTimeout(timer); document.title = NAMES[state.page] ? NAMES[state.page] + ' – Bloodsaw' : 'Bloodsaw';
  const to = (page, label, extra) => h('a', { class: 'to', href: page, 'aria-current': state.page === page ? 'page' : null, onclick: e => { if (e.metaKey || e.ctrlKey) return; e.preventDefault(); go({ live: false }, page); } }, label, extra ? h('b', {}, String(extra)) : null);
  const main = h('main'); document.body.replaceChildren(h('nav', {}, h('a', { class: 'name', href: '/', 'aria-label': 'Bloodsaw' }, h('img', { src: '/icon.svg', alt: '' }), 'Bloodsaw'), to('/', 'Lines'), to('/patterns', 'Patterns'), to('/alerts', 'Alerts', status.firing), to('/setup', 'Set up', status.full ? 'Disk full' : 0),
    status.views?.length ? [h('h2', {}, 'Saved'), status.views.map((v, i) => h('a', { class: 'to view', href: '/?q=' + encodeURIComponent(v.query), title: v.query, onclick: e => { e.preventDefault(); go({ q: v.query }, '/'); }, oncontextmenu: async e => { e.preventDefault(); if (confirm(`Forget the search ${v.name}?`)) { await get('/api/settings', { views: status.views.filter((_, k) => k !== i) }); await about(); draw(); } } }, h('span', {}, v.name)))] : null,
    h('div', { class: 'rest' }, `${num(status.lines ?? 0)} lines`, h('br'), `${size(status.bytes ?? 0)} on disk`)), main);
  ({ '/patterns': patternsPage, '/alerts': alertsPage, '/setup': setupPage })[state.page]?.(main) ?? (state.page === '/' ? linesPage(main) : null);
  // On a phone the times don't all fit. The chosen one has to be seen.
  const row = document.querySelector('.ranges'), chosen = row?.querySelector('[aria-pressed=true]'); if (chosen) row.scrollLeft = chosen.offsetLeft - row.offsetLeft - (row.clientWidth - chosen.offsetWidth) / 2;
}
addEventListener('keydown', e => { if (e.key === '/' && !/INPUT|TEXTAREA/.test(document.activeElement?.tagName)) { e.preventDefault(); document.querySelector('.search input')?.focus(); } });
read(); about().then(draw); setInterval(() => about().then(() => { const r = document.querySelector('nav .rest'); r?.replaceChildren(`${num(status.lines)} lines`, h('br'), `${size(status.bytes)} on disk`); }).catch(() => {}), 10000);
