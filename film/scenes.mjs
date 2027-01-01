// The film, shot by shot. Every function draws one moment `t` (in seconds) and remembers nothing.
// A post has to say it in its first picture, so the film begins with the comparison, and the saw comes for it.
import fs from 'node:fs'; import path from 'node:path'; import { loadImage } from 'skia-canvas';
import { W, H, C, clamp, lerp, at, ease, spring, ring, rnd, text, width, box, circle, around, splash, caption } from './draw.mjs';
import { once, blade, logEnd, longLog, dust, band, BAND, grain, FOUND, RINGS, SAID } from './saw.mjs';
const here = import.meta.dirname, file = f => path.join(here, f), read = f => JSON.parse(fs.readFileSync(file(f)));
export const N = read('numbers.json'); const P = read('shots/places.json'), img = {}; for (const n of ['lines-empty', 'kinds']) img[n] = await loadImage(file(`shots/${n}.png`));
export const prepare = async () => {};

/** When each shot starts. A beat is half a second. */
export const T = { bill: 0, cheaper: 1.5, cut: 2.84, split: 3.64, agent: 4, mill: 8, find: 12, lines: 15, kinds: 17, alert: 19, ask: 20.5, race: 24, end: 28, stop: 31.5 };
const PX = 2.4, MONO = 'Menlo', PINK = '#ff5d78';
const mono = (c, s, x, y, fill, size = 44, alpha = 1, align = 'left') => { c.save(); c.font = `bold ${size}px ${MONO}`; c.fillStyle = fill; c.globalAlpha *= alpha; c.textBaseline = 'alphabetic'; c.textAlign = align; c.fillText(s, x, y); const w = c.measureText(s).width; c.restore(); return x + w; };
const pop = (c, x, y, s, from, f, freq = 3.2, calm = 11) => { if (s <= 0) return; c.save(); c.globalAlpha *= at(s, 0, .05); around(c, x, y, { s: lerp(from, 1, spring(s, freq, calm)) }, f); c.restore(); };

// --- 1. Datadog's bill ---------------------------------------------------------------------------------------
// Every log is a hundred dollars, so this is a pile of 54, and next to it lies a single one.
const R = 58, X0 = 104, FLOOR = 948, RISE = R * Math.sqrt(3), WIDE = 18 * R, count = Math.round(N.datadog_usd / 100);
const SEATS = []; for (let row = 0; SEATS.length < count; row++) { const n = row % 2 ? 8 : 9, rest = count - SEATS.length, k = Math.min(n, rest); for (let i = 0; i < k; i++) SEATS.push([X0 + R + (i + (k < n ? 3 : 0)) * 2 * R + (row % 2 ? R : 0), FLOOR - R - row * RISE, row]); }
const pile = c => {
  box(c, X0 - 26, FLOOR - 6.35 * RISE, 22, 6.35 * RISE, [9, 9, 0, 0], '#b39fd8'); box(c, X0 + WIDE + 4, FLOOR - 6.35 * RISE, 22, 6.35 * RISE, [9, 9, 0, 0], '#b39fd8');
  c.fillStyle = '#1d0620'; c.fillRect(X0, FLOOR - R - 5 * RISE, WIDE, R + 5 * RISE);
  SEATS.forEach(([x, y], i) => logEnd(c, x, y, R, { seed: i + 2, wood: ['#36112f', '#321038', '#3a1540'][i % 3], line: '#4d2256' }));
};
const ONE = [X0 + WIDE + 160, R * Math.sqrt(N.ours_usd / 100)], RX = X0 + WIDE + 98;
// The cut runs upwards through the number, and over the head of Bloodsaw.
const SLOPE = -.335, MID = [626, 704], ANGLE = Math.atan(SLOPE);
export const cutY = x => MID[1] + (x - MID[0]) * SLOPE;
export const BLADE_R = 250; const bladeX = t => lerp(-BLADE_R - 30, W + BLADE_R + 60, at(t, T.cut, T.cut + .66));
/** When the blade is at a place. */
export const passes = x => T.cut + .66 * (x + BLADE_R + 30) / (W + 2 * BLADE_R + 90);
export const BEATS = [.5, .72];
const still = (c, t) => {
  c.fillStyle = C.page; c.fillRect(-500, -500, W + 1000, H + 1000); c.fillStyle = '#d9ceec'; c.fillRect(-500, FLOOR, W + 1000, 900);
  text(c, N.title, X0 - 24, 142, 92, { font: 'Bold' });
  // It hears the saw coming.
  const fear = ease.in2(at(t, T.cut - .55, T.cut + .1)) * 5; c.save(); c.translate(Math.sin(t * 190) * fear, Math.sin(t * 233 + 1) * fear * .6); c.drawImage(once('pile', W, H, 1.5, pile), 0, 0, W, H);
  text(c, 'Datadog', X0 + 42, FLOOR - 492, 104, { fill: C.white }); text(c, N.datadog, X0 + 30, FLOOR - 154, 316, { fill: C.white, track: -.035 }); text(c, 'a month', X0 + 44, FLOOR - 40, 78, { font: 'Bold', fill: C.white }); c.restore();
  const beat = BEATS.reduce((a, q, i) => a + ring(t - q, 1.9, 9) * [.34, .24][i], 0), [x, r] = ONE;
  text(c, 'Bloodsaw', RX, FLOOR - 364, 104); text(c, N.ours, RX - 6, FLOOR - 166, 232, { fill: C.blood, track: -.035 }); text(c, 'a month', RX + 146, FLOOR - 32, 78, { font: 'Bold' });
  around(c, x, FLOOR, { s: 1 + beat }, () => logEnd(c, x, FLOOR - r, r, { bark: C.clot, wood: C.blood, line: '#f07a8c', seed: 5 }));
  around(c, RX + 230, 290, { s: 1 + Math.max(0, ring(t - T.cheaper, 1.5, 7)) * .3 }, () => { text(c, N.cheaper, RX - 6, 262, 232, { fill: C.blood, track: -.04 }); text(c, 'cheaper', RX + 2, 366, 108, { fill: C.blood }); });
  text(c, N.price_note, X0 - 22, 1016, 30, { font: 'Mid', fill: C.soft, track: 0 });
};
export const billShot = (c, t) => {
  const s = t - T.split, bx = bladeX(t), push = 1 + .022 * ease.io(at(t, 0, T.cut));
  if (s > 0) agentShot(c, t); else { c.fillStyle = C.blood; c.fillRect(0, 0, W, H); }
  if (s <= 0) around(c, W / 2, H / 2, { s: push }, () => still(c, t));
  // Two halves, that slide off each other along the cut
  else for (const up of [1, -1]) {
    const go = s * s * 5200 + s * 420, off = s * s * 3900; c.save();
    c.translate(Math.cos(ANGLE) * go * up + Math.sin(ANGLE) * off * up, Math.sin(ANGLE) * go * up - Math.cos(ANGLE) * off * up);
    c.translate(...MID); c.rotate(s * s * .55 * up); c.translate(-MID[0], -MID[1]);
    c.beginPath(); const far = 1400; c.moveTo(-far, cutY(-far)); c.lineTo(W + far, cutY(W + far)); c.lineTo(W + far, up > 0 ? -far : H + far); c.lineTo(-far, up > 0 ? -far : H + far); c.closePath(); c.clip();
    around(c, W / 2, H / 2, { s: push }, () => still(c, t)); c.restore();
  }
  // It bleeds where it was cut.
  if (bx > -40 && s <= .02) {
    const x1 = Math.min(bx, W + 20), fresh = at(t, T.cut, T.split); c.save(); c.fillStyle = C.blood; c.beginPath(); c.moveTo(-20, cutY(-20) - 2); c.lineTo(x1, cutY(x1) - 2); c.lineTo(x1, cutY(x1) + 2); c.lineTo(-20, cutY(-20) + 5 + 9 * fresh); c.closePath(); c.fill();
    for (let i = 0; i < 22; i++) { const x = X0 + 30 + i * 47 + rnd(i, 1) * 30, q = t - passes(x) - .05 * rnd(i, 2); if (q <= 0) continue; const w = 5 + 8 * rnd(i, 3), l = (26 + 150 * rnd(i, 4) ** 2) * ease.out(at(q, 0, .5)); box(c, x - w / 2, cutY(x), w, l + w, w / 2, C.blood); }
    c.restore();
  }
  const x = bx + BLADE_R * .5; dust(c, t, passes(X0 - 40), passes(X0 + WIDE + 20), q => { const u = Math.min(bladeX(q) + BLADE_R * .5, W); return [u, cutY(u)]; }, { n: 340, way: Math.PI + ANGLE - .25, spread: .75, power: 1700, size: 15, life: .8, colors: ['#4d2256', '#2b0b2e', '#b39fd8', C.blood, C.blood], seed: 3 });
  if (bx > -BLADE_R - 20 && bx < W + BLADE_R + 40) blade(c, bx, cutY(bx), BLADE_R, t * 46, { t: t * 3, spin: 46, slosh: .12 });
};

// --- 2. Four lines -------------------------------------------------------------------------------------------
export const SWAPS = [5, 5.5, 6, 6.5];
const YAML = [['api_key: ', "3f9a…c27e"], ['logs_enabled: ', 'true'], ['logs_config:', ''], ['  logs_dd_url: ', 'http://logs:7700'], ['  api_key: ', 'send_…'], ['  use_http: ', 'true'], ['  expected_tags_duration: ', '87600h']];
export const agentShot = (c, t) => {
  c.fillStyle = C.blood; c.fillRect(0, 0, W, H); const s = t - T.agent + .12; if (s <= 0) return;
  const k = spring(s, 2.2, 9), dive = at(t, T.mill - .74, T.mill - .2), hit = SWAPS.reduce((a, q) => a + ring(t - q, 8, 12), 0), w = 1500, h = 664, x = (W - w) / 2, y = 80, size = 46, lh = 73;
  const z = Math.exp(Math.log(9) * ease.in(dive)), fx = 1440, fy = 300;
  c.save(); c.translate(lerp(fx, W / 2, dive), lerp(fy, H / 2, dive)); c.scale(z, z); c.translate(-fx, -fy);
  around(c, W / 2, y + h / 2, { s: lerp(.8, 1, k), dy: (1 - k) * 420 + hit * 9 }, () => {
    box(c, x, y, w, h, 34, C.velvet); for (let i = 0; i < 3; i++) circle(c, x + 46 + i * 34, y + 46, 10, C.velvet3); mono(c, 'datadog.yaml', x + 160, y + 57, '#a98fbb', 30);
    const L = x + 64; YAML.forEach(([name, value], i) => {
      const Y = y + 146 + i * lh, q = i < 3 ? 1 : t - SWAPS[i - 3]; if (q <= 0) return;
      if (i < 3) { mono(c, value, mono(c, name, L, Y, '#e7dcf2', size), Y, '#b79be8', size); return; }
      const m = spring(q, 3, 12), lead = 2 * size * .602, full = (name.length + value.length) * size * .602; c.save(); c.globalAlpha = at(q, 0, .05); c.translate((1 - m) * 260, 0);
      box(c, L + lead - 14, Y - 51, full - lead + 28, lh - 7, 12, C.blood); mono(c, name + value, L, Y, C.white, size); c.restore();
    });
  });
  c.restore();
  caption(c, 'Keep your Datadog Agent.', t, T.agent + .1, SWAPS[0] - .12, { y: 950 }); caption(c, 'Change 4 lines.', t, SWAPS[0] + .02, T.mill - .78, { y: 950 });
};

// --- 3. A billion lines --------------------------------------------------------------------------------------
const LX = [220, 1700], LY = 596, LR = 166, THIN = (LX[1] - LX[0]) * N.after_gb / N.before_gb, STOP = LX[1] - THIN, MB = 284;
export const SAW = [9.2, 10.5], TURNED = 11.05, DIVE = 11.5;
const sawX = t => lerp(LX[0], STOP, ease.io(at(t, ...SAW)) * .55 + .45 * at(t, ...SAW));
// The rings of the slice become the whole picture, around a point that stays where it is.
const FACE = { x: 960, y: 590, R: 236 }, FIELD = { x: 960, y: 1480, R: 1750 }, FIX = (FIELD.y - FACE.y * FIELD.R / FACE.R) / (1 - FIELD.R / FACE.R);
const LIGHT = ['#b39fd8', '#9a7be0', '#c5b4e4', '#8b6cc9'], DARK = ['#4f2459', '#5f2f6c', '#47204f', '#70408a'];
export const millShot = (c, t) => {
  c.fillStyle = C.velvet; c.fillRect(0, 0, W, H); const s = t - T.mill, land = ring(s, 5, 9), cutting = at(t, SAW[0] - .03, SAW[0] + .05) * (1 - at(t, SAW[1] - .02, SAW[1] + .08));
  const dive = at(t, DIVE, T.find), turn = ease.io(at(t, SAW[1] + .1, TURNED)), shake = Math.sin(t * 210) * 3.5 * cutting;
  const fall = s < 0 ? (1 - ((s + .24) / .24) ** 2) * -900 : 0, x0 = t < SAW[0] ? LX[0] : sawX(t), done = t >= SAW[1];
  if (!done) {
    c.save(); c.translate(0, shake + fall); around(c, W / 2, LY + LR, { sx: 1 + land * .03, sy: 1 - land * .07 }, () => {
      const roll = .2 + (s < 0 ? s * 2 : .5 * (1 - Math.exp(-3.2 * Math.max(0, s)))) + .12 * Math.max(0, t - SAW[0]); longLog(c, x0, LX[1], LY, LR, { roll });
      // Its other end, seen from the side
      c.save(); c.translate(LX[1], LY); c.scale(.16, 1); logEnd(c, 0, 0, LR, { bark: '#8b6cc9', wood: '#f1ebf9', line: '#b39fd8', n: 7, seed: 4 }); c.restore();
      if (x0 > LX[0]) { c.fillStyle = '#9a7be0'; c.fillRect(x0 - 2, LY - LR, 7, 2 * LR); }
    }); c.restore();
  } else {
    // The slice turns its face to us.
    const q = spring(t - TURNED + .04, 2.6, 9), g = ease.io(at(t, SAW[1] + .1, TURNED)), R0 = lerp(LR, FACE.R, g), z = Math.exp(Math.log(FIELD.R / FACE.R) * ease.in2(dive)), R = R0 * z, cx = lerp((STOP + LX[1]) / 2, FACE.x, g), cy = dive > 0 ? FIX + (FACE.y - FIX) * z : lerp(LY, FACE.y, g), a = turn * Math.PI / 2, thick = THIN * Math.cos(a) * (1 - dive), wide = Math.sin(a);
    if (dive < 1) {
      c.save(); c.translate(cx, cy); if (wide < .995) { c.fillStyle = '#8b6cc9'; c.beginPath(); c.ellipse(-thick / 2, 0, R * Math.max(wide, .001), R, 0, 0, 7); c.fill(); c.fillStyle = '#cfc0ec'; c.fillRect(-thick / 2, -R, thick, 2 * R); for (let i = 0; i < 17; i++) { const v = Math.sin(i / 17 * 3.14 - 1.57); c.fillStyle = 'rgba(43, 11, 46, .5)'; c.fillRect(-thick / 2, v * R, thick, 5 * Math.cos(Math.asin(v)) + 1); } c.translate(thick / 2, 0); c.scale(Math.max(wide, .02), 1); }
      c.beginPath(); c.arc(0, 0, R, 0, 7); c.fillStyle = '#8b6cc9'; c.fill(); c.beginPath(); c.arc(0, 0, R * .955, 0, 7); c.fillStyle = '#f1ebf9'; c.fill(); c.restore();
      c.save(); c.translate(cx + thick / 2, cy); c.scale(Math.max(wide, .02), 1); c.translate(-cx, -cy); c.beginPath(); c.arc(cx, cy, R * .95, 0, 7); c.clip(); grain(c, cx, cy, R * .95, { inks: LIGHT, turn: fieldTurn(t), every: 3 }); c.restore();
    }
    // On the way in it gets dark.
    if (dive > 0) { c.save(); c.globalAlpha = ease.io(at(dive, .35, .95)); c.fillStyle = C.velvet; c.fillRect(0, 0, W, H); grain(c, cx, cy, R, { turn: fieldTurn(t) }); c.restore(); }
  }
  // What is left of it
  const gb = N.before_gb * (done ? THIN : LX[1] - x0) / (LX[1] - LX[0]), word = `${gb >= 10 ? Math.round(gb) : gb.toFixed(1)} GB`, gone = 1 - ease.in(at(dive, 0, .5));
  if (!done) { const k = spring(s + .02, 2.6, 10); if (s > 0) { c.save(); c.globalAlpha = at(s, 0, .06); around(c, W / 2, 246, { s: lerp(1.5, 1, k) }, () => text(c, word, W / 2, 284, 252, { fill: C.white, align: 'center', track: -.035 })); c.restore(); } }
  else { c.save(); c.globalAlpha = gone; around(c, W / 2, 230, { s: lerp(1.35, 1, spring(t - SAW[1], 3, 10)) + ease.in(at(dive, 0, .5)) * .6 }, () => text(c, `${N.after_gb} GB`, W / 2, 284, 270, { fill: PINK, align: 'center', track: -.035 })); c.restore(); }
  dust(c, t, ...SAW, q => [sawX(q), LY + LR * .3], { n: 620, way: Math.PI * .97, spread: .55, power: 1500, size: 11, life: 1.0, seed: 11, floor: H + 20 });
  const come = ease.out(at(t, SAW[0] - .42, SAW[0])), leave = ease.in(at(t, SAW[1], SAW[1] + .34));
  if (come > 0 && leave < 1) blade(c, sawX(t) - (1 - come) * 620 + leave * 700, LY - (1 - come) * 420 - leave * 620 + shake, MB, t * 42, { t: t * 3, spin: 42, slosh: .1 * cutting });
  caption(c, '1 billion lines.', t, T.mill + .1, SAW[0] + .3, { y: 968, size: 140 }); caption(c, 'Every line is still there.', t, SAW[1] + .14, DIVE - .02, { y: 984, size: 140 });
};

// --- 4. One of them ------------------------------------------------------------------------------------------
const fieldTurn = t => .07 * (t - 10);
export const TYPED = [12.3, 12.86], ENTER = 13, HITS = ENTER + .042, NEAR = [13.12, 13.66];
const FAR_Y = FIELD.y - (FOUND + .5) / (RINGS + .6) * FIELD.R, NEAR_Y = 560, NEAR_R = 14000;
export const findShot = (c, t) => {
  c.fillStyle = C.velvet; c.fillRect(0, 0, W, H); const s = t - T.find, q = t - HITS, zoom = ease.io(at(t, ...NEAR)), R = Math.exp(lerp(Math.log(FIELD.R * (1 + .018 * s)), Math.log(NEAR_R), zoom)), top = lerp(FAR_Y, NEAR_Y, zoom) + ring(q, 7, 9) * 10, cy = top + (FOUND + .5) / (RINGS + .6) * R;
  const close = ease.io(at(Math.log(R), Math.log(4200), Math.log(9000)));
  grain(c, W / 2, cy, R, { turn: fieldTurn(Math.min(t, NEAR[0])) + .004 * Math.max(0, t - NEAR[0]), read: close, hit: q > 0 ? 1 : 0, dim: ease.out(at(q, 0, .2)), line: N.line, id: N.id });
  if (q > 0 && q < .7 && zoom < .9) for (let i = 0; i < 2; i++) { const k = at(q, i * .09, .5 + i * .09); if (k > 0 && k < 1) { c.save(); c.globalAlpha = (1 - k) * .9; c.strokeStyle = PINK; c.lineWidth = 9 * (1 - k) + 1; c.beginPath(); c.arc(W / 2, top, 30 + ease.out(k) * 330, 0, 7); c.stroke(); c.restore(); } }
  splash(c, W / 2, top, q, { n: 26, power: 900, r: 12, spread: 2.1, seed: 9, fill: C.blood });
  // What is asked
  const k = spring(s - .02, 2.6, 10), w = 1240, h = 124, x = (W - w) / 2, y = 78 - (1 - k) * 260, press = at(t, ENTER - .03, ENTER) * (1 - at(t, ENTER + .05, ENTER + .16)), typed = N.id.slice(0, Math.round(N.id.length * at(t, ...TYPED)));
  around(c, W / 2, y + h / 2, { s: 1 - press * .025 }, () => {
    box(c, x - 5, y - 5, w + 10, h + 10, 29, t > TYPED[0] - .1 ? C.blood : '#d3cbe0'); box(c, x, y, w, h, 25, C.raised); const end = mono(c, typed, x + 44, y + 80, C.ink, 54);
    if (q <= 0) { c.fillStyle = C.blood; c.globalAlpha = (t * 2.4) % 1 < .6 || t > TYPED[0] ? 1 : .2; c.fillRect(end + 6, y + 32, 7, 62); c.globalAlpha = 1; }
    if (q > 0) pop(c, x + w - 150, y + h / 2, q, 1.9, () => text(c, N.found, x + w - 44, y + 86, 74, { fill: C.blood, align: 'right' }));
  });
  caption(c, 'Find one of them.', t, T.find + .1, ENTER - .06, { y: 960, size: 160 }); caption(c, `Found in ${N.found}.`, t, NEAR[0] + .12, T.lines - .34, { y: 960, size: 160 });
};

// --- 5 to 7. The pages, which stand on a band saw ------------------------------------------------------------
const Z = W / 1392, run = t => t * 330 + [T.lines, T.kinds, T.kinds + .5, T.alert].reduce((a, q) => a + 420 * ease.out(at(t, q - .05, q + .5)), 0);
const onBand = (c, words, t, from, to, size = 142) => caption(c, words, t, from, to, { y: BAND.top + 166, size });
const B = P.lines.bars, base = P.lines.chart.y + P.lines.chart.h, tall = (BAND.top - 262) / 118, isRed = f => /200, 16|109, 5/.test(f);
// The first bar with errors in it, and when that was
const first = Math.min(...B.filter(b => isRed(b.fill) && b.h > 4).map(b => b.x));
export const RED = T.lines + .62, barAt = x => T.lines + .02 + .42 * (x - 208) / 1392, redAt = x => RED + .34 * (x - first) / 900;
export const linesShot = (c, t) => {
  c.fillStyle = C.page; c.fillRect(0, 0, W, H); c.drawImage(img['lines-empty'], 210 * PX, 0, 1390 * PX, 132 * PX, 0, 14, W, 132 * Z);
  c.fillStyle = C.line; c.fillRect(0, 262, W, 2); text(c, P.lines.most.text, 44, 250, 26, { font: 'Text', fill: C.soft, track: 0 });
  const groups = new Map(); for (const b of B) { if (!groups.has(b.x)) groups.set(b.x, []); groups.get(b.x).push(b); }
  for (const [x, list] of groups) {
    const up = spring(t - barAt(x), 2.4, 10), red = spring(t - redAt(x), 2.6, 10); let y = BAND.top + 1;
    for (const b of list) { const h = b.h * tall * (isRed(b.fill) ? red : up); if (h <= .5) continue; y -= h; c.fillStyle = b.fill; c.fillRect((x - 208) * Z, y, b.w * Z, h + .7); }
  }
  band(c, BAND.top, run(t)); for (const q of P.lines.times) text(c, q.text, (q.x + q.w / 2 - 208) * Z, BAND.top + 38, 29, { font: 'Mid', fill: '#ffd3db', align: 'center', track: 0 });
  // When it was
  const q = t - RED - .12, X = (first - 208) * Z; if (q > 0) { c.fillStyle = C.blood; c.fillRect(X - 5, 296, 7, (BAND.top - 296) * ease.out(at(q, 0, .15))); pop(c, X, 360, q, .5, () => text(c, '02:31', X - 28, 424, 178, { fill: C.blood, align: 'right', track: -.035 })); }
  onBand(c, 'See when it broke.', t, T.lines + .1, T.kinds - .1);
};
const K = P.kinds, errors = K.counts.reduce((a, q) => a + +q.text.replace(',', ''), 0);
export const ERRORS = errors, SORT = T.kinds + .5, ROWS = K.rows.map((_, i) => SORT + i * .0625);
export const kindsShot = (c, t) => {
  c.fillStyle = C.page; c.fillRect(0, 0, W, H); const s = t - T.kinds, flood = s < .5 ? 1 : 1 - at(t, SORT, SORT + .16);
  if (flood > 0) {
    // They come too fast to read.
    c.save(); c.beginPath(); c.rect(0, 0, W, BAND.top); c.clip(); c.globalAlpha = flood; const lh = 46, gone = 2600 * s + 200; c.font = `bold 27px ${MONO}`; c.textBaseline = 'alphabetic';
    for (let i = Math.floor(gone / lh) - 1; i < (gone + BAND.top) / lh + 2; i++) { const [status, line] = P.errors[((i % P.errors.length) + P.errors.length) % P.errors.length], y = i * lh - gone; c.fillStyle = status === 'error' ? C.blood : '#6d0517'; c.fillRect(0, y - 30, 9, lh - 6); c.fillStyle = C.ink; c.fillText(line, 34, y); }
    c.restore();
  }
  const x0 = 214, z = 1.84, y0 = 26, step = (BAND.top - y0 - 18) / K.rows.length;
  K.rows.forEach((r, i) => {
    const q = t - ROWS[i]; if (q <= 0) return; const k = spring(q, 3, 12), y = y0 + i * step, n = +K.counts[i].text.replace(',', ''), tint = 1 - at(q, .05, .6); c.save(); c.globalAlpha = at(q, 0, .05); c.translate(0, (1 - k) * 60);
    if (tint > 0) { c.save(); c.globalAlpha *= tint * .28; c.fillStyle = C.blood; c.fillRect(0, y, W, step - 3); c.restore(); }
    c.fillStyle = C.line; c.fillRect(40, y + step - 3, W - 80, 2); text(c, Math.round(n * ease.out(at(q, 0, .35))).toLocaleString('en-US'), 268, y + step * .66, 60, { font: 'Bold', align: 'right' });
    const g = K.graphs[i], w = K.words[i]; c.drawImage(img.kinds, g.x * PX, g.y * PX, g.w * PX, g.h * PX, 312, y + step * .2, 210, step * .56);
    c.drawImage(img.kinds, w.x * PX, w.y * PX, (W - 560) / z * PX, 20 * PX, 560, y + step * .5 - 18.5, W - 560, 20 * z); c.restore();
  });
  band(c, BAND.top, run(t)); onBand(c, `${errors.toLocaleString('en-US')} errors.`, t, T.kinds + .02, SORT - .1, 160); onBand(c, `${K.rows.length} kinds.`, t, SORT + .06, T.alert - .1, 160);
};
export const BUZZ = [T.alert + .02, T.alert + .3];
export const alertShot = (c, t) => {
  c.fillStyle = C.velvet; c.fillRect(0, 0, W, H); const s = t - T.alert, buzz = BUZZ.reduce((a, q) => { const v = t - q; return a + (v > 0 && v < .2 ? Math.sin(v * 220) * Math.sin(v / .2 * Math.PI) : 0); }, 0), k = spring(s + .03, 2.5, 10), w = 1480, h = 300, x = (W - w) / 2, y = 398;
  text(c, '02:31', W / 2, 300, 250, { fill: '#cfc0ec', align: 'center', track: -.03, alpha: at(s, -.02, .08) });
  around(c, W / 2, y + h / 2, { s: lerp(.86, 1, k), dx: buzz * 13, r: buzz * .006, dy: (1 - k) * -200 }, () => {
    box(c, x, y, w, h, 52, C.raised); blade(c, x + 136, y + h / 2, 92, .3 + t * 1.2, { t }); text(c, 'Bloodsaw', x + 272, y + 92, 52, { font: 'Bold' }); text(c, 'now', x + w - 56, y + 90, 42, { font: 'Mid', fill: C.soft, align: 'right', track: 0 });
    text(c, 'Failed checkouts: 21 lines in 5 minutes,', x + 272, y + 166, 58, { font: 'Mid', track: -.01 }); text(c, 'and the limit is 20.', x + 272, y + 238, 58, { font: 'Mid', track: -.01 });
  });
  band(c, BAND.top, run(t)); onBand(c, 'It tells you in seconds.', t, T.alert + .08, T.ask - .32);
  const up = ease.in(at(t, T.ask - .3, T.ask)); if (up > 0) band(c, lerp(H + 20, -BAND.deep, up), run(t), { h: H * 2 });
};

// --- 8. The agent --------------------------------------------------------------------------------------------
const ASK = 'What went wrong last night?', CALLS = ['what_changed', 'log_patterns', 'search_logs'], SAYS = ['Checkouts failed from 02:31 to 03:13.', "Release 4.7.0 doesn't close its database connections."];
export const ASKED = [T.ask + .25, T.ask + .85], CALLED = CALLS.map((_, i) => T.ask + 1 + i * .25), ANSWER = T.ask + 1.75;
export const askShot = (c, t) => {
  c.fillStyle = C.blood; c.fillRect(0, 0, W, H); const s = t - T.ask, k = spring(s + .1, 2.2, 9), leave = ease.in(at(t, T.race - .22, T.race)), hit = CALLED.reduce((a, q) => a + ring(t - q, 8, 13), 0), w = 1600, h = 664, x = (W - w) / 2, y = 76;
  around(c, W / 2, y + h / 2, { s: lerp(.8, 1, k), dy: (1 - k) * 420 - leave * 920 + hit * 5, r: -leave * .04 }, () => {
    box(c, x, y, w, h, 34, C.velvet); for (let i = 0; i < 3; i++) circle(c, x + 46 + i * 34, y + 46, 10, C.velvet3);
    const L = x + 64, typed = ASK.slice(0, Math.round(ASK.length * at(t, ...ASKED))); let Y = y + 148; mono(c, '>', L, Y, PINK, 54); const end = mono(c, typed, L + 58, Y, C.white, 54);
    if (t < ASKED[1] + .1) { c.fillStyle = PINK; c.fillRect(end + 8, Y - 44, 26, 54); }
    Y += 90; CALLS.forEach((name, i) => { const q = t - CALLED[i], m = spring(q, 3, 11); if (q <= 0) return; const yy = Y + i * 68; circle(c, L + 16, yy - 15, 14 * m, C.blood); mono(c, name, L + 58 + (1 - m) * 60, yy, '#d9c7ee', 42, at(q, 0, .06)); });
    SAYS.forEach((line, i) => { const q = t - ANSWER - i * .12; if (q > 0) { const m = spring(q, 2.8, 11); mono(c, line, L + 58, Y + 3 * 68 + 42 + i * 66 + (1 - m) * 30, C.white, 44, at(q, 0, .08)); } });
  });
  caption(c, 'Or ask your agent.', t, T.ask + .12, T.race - .12, { y: 950, size: 150 });
};

// --- 9. Four saws --------------------------------------------------------------------------------------------
export const GO = T.race + .6, JUMP = GO + 1, THERE = GO + 1.95, ENDS = N.race.map(r => r[1]);
/** Seconds on the clock. After a while it runs faster, so that nobody has to wait. */
export const clockAt = t => { const s = t - GO, last = ENDS.at(-1); if (s <= 0) return 0; if (t < JUMP) return s; return Math.min(last, 1 + (last - 1) * ease.io(at(t, JUMP, THERE))); };
export const raceShot = (c, t) => {
  const s = t - T.race, k = spring(s + .06, 2.4, 10), now = clockAt(t), won = t - THERE - .03; c.fillStyle = C.velvet; c.fillRect(0, 0, W, H);
  c.save(); c.translate(0, (1 - k) * 120); c.globalAlpha = (1 - at(won, -.08, .02)) * at(s, -.02, .06); text(c, '10 questions. 11 million lines.', W / 2, 158, 112, { fill: C.white, align: 'center', track: -.03 }); c.restore();
  pop(c, W / 2, 118, won, 1.7, () => text(c, N.faster, W / 2, 170, 158, { fill: PINK, align: 'center', track: -.03 }));
  N.race.forEach(([name, end], i) => {
    const q = spring(s - .03 * i, 2.3, 10), y = 320 + i * 190, x0 = 650, x1 = 1340, r = 62, part = clamp(now / end), over = part >= 1 && t > GO, head = lerp(x0, x1, part), ours = i === 0, len = (x1 - x0) / 10; c.save(); c.translate((1 - q) * (i % 2 ? 900 : -900), 0);
    const done = Math.floor(part * 10 + 1e-6), since = n => (t - GO) - (end * n / 10);
    // Ten questions are ten slices.
    for (let j = 0; j < done; j++) { const m = ours ? ease.out(at(since(j + 1), 0, .2)) : 1, px = x0 + j * len; around(c, px + len / 2, y, { s: 1 - .03 * m, dx: 0, r: (rnd(j, i) - .5) * .16 * m, dy: 7 * m * rnd(i, j + 4) }, () => { longLog(c, px + 5, px + len - 7, y, r, { roll: .3 + i, size: 15, rows: 20, seed: i * 20, body: ours ? '#e3a9bb' : '#b7a4d6', shade: ours ? '#c97a92' : '#8f78b8' }); c.save(); c.translate(px + len - 7, y); c.scale(.17, 1); circle(c, 0, 0, r, ours ? '#ffe3e8' : '#e5dbf3'); c.restore(); }); }
    if (part < 1) { const from = x0 + done * len; longLog(c, from, x1, y, r, { roll: .3 + i, size: 15, rows: 20, seed: i * 20, body: '#b7a4d6', shade: '#8f78b8' }); c.save(); c.translate(x1, y); c.scale(.17, 1); circle(c, 0, 0, r, '#e5dbf3'); c.restore(); if (head > from) { c.fillStyle = C.velvet; c.fillRect(from + len * 0, y - r - 1, head - from, 2 * r + 2); longLog(c, from, head - 4, y, r, { roll: .3 + i, size: 15, rows: 20, seed: i * 20, body: ours ? '#e3a9bb' : '#9a86bd', shade: '#7c66a6' }); } }
    const spin = t < GO - .35 ? 0 : over && t > GO + end + .05 ? 9 : 38, turn = spin === 38 ? t * 38 : t * 9; if (!over) dust(c, t, GO, GO + Math.min(end, 2.2), u => [lerp(x0, x1, clamp(clockAt(u) / end)), y + 20], { n: ours ? 60 : 150, way: Math.PI * .95, spread: .5, power: 620, size: 6, life: .5, g: 1700, seed: i * 31 });
    blade(c, over ? lerp(x1, x1 + 52, ease.out(at(t - GO - Math.min(end, 1.95), 0, .25))) : lerp(x0 - 34, x0, Math.min(1, part * 30)) + part * (x1 - x0), y, 82, turn, { t: t * 2 + i, spin: spin === 38 ? 38 : 9, steel: ours ? '#d9cfe8' : '#a897bd', full: ours ? .05 : -1.2 });
    const v = Math.min(now, end); text(c, name, 104, y + 24, 70, { fill: ours ? C.white : '#d9cde6' }); text(c, `${v < 10 ? v.toFixed(2) : v.toFixed(1)} s`, 1830, y + 36, ours ? 112 : 100, { fill: over ? C.white : '#a98fbb', align: 'right', track: -.035 }); c.restore();
  });
  text(c, N.race_note, W / 2, 1034, 28, { font: 'Mid', fill: '#a98fbb', align: 'center', track: 0, alpha: at(s, .1, .4) });
};

// --- 10. The name --------------------------------------------------------------------------------------------
export const HIT = T.end + .46;
export const endShot = (c, t) => {
  c.fillStyle = C.page; c.fillRect(0, 0, W, H); const s = t - HIT, size = 300, r = 138, word = 'Bloodsaw', w = width(c, word, size, { track: -.035 }), whole = 2 * r + 42 + w, left = (W - whole) / 2, bx = left + r, tx = left + 2 * r + 42, by = 470, y = by + 104;
  // It rolls in from the right, and the name stands where it has been.
  const go = at(t, T.end, HIT), x = s < 0 ? lerp(W + r + 20, bx, go ** 1.15) : bx + ring(s, 3.1, 7) * -26, a = (x - bx) / r + Math.max(0, s) * .9;
  c.save(); c.beginPath(); c.rect(Math.max(x, tx - 30), 0, W, H); c.clip(); around(c, tx, y, { sy: 1 + ring(s, 4, 8) * .05 }, () => text(c, word, tx, y, size, { fill: C.blood, track: -.035 })); c.restore();
  if (s < 0) dust(c, t, T.end, HIT, q => [lerp(W + r, bx, at(q, T.end, HIT) ** 1.15) + r * .3, by + r * .8], { n: 120, way: -.35, spread: .5, power: 1300, size: 12, life: .7, colors: [C.blood, C.blood, '#e3a9bb'], seed: 41 });
  blade(c, x, by, r, a, { t, spin: s < 0 ? -40 : 0, slosh: Math.abs(ring(s, 1.6, 2.2)) * .5 });
  splash(c, bx, by, s, { n: 40, power: 1400, r: 16, spread: 2.1, seed: 21, life: 1.3 });
  const k = spring(s - .5, 2.6, 10); if (s > .5) text(c, 'Written in Blood.', W / 2, 750 + (1 - k) * 70, 96, { align: 'center', alpha: at(s, .5, .57) });
  text(c, N.link, W / 2, 862, 56, { font: 'Mid', fill: C.soft, align: 'center', alpha: ease.out(at(s, .9, 1.2)), track: 0 });
};

/** The film at a time. */
export const draw = (c, t) => {
  if (t < T.split + .62) billShot(c, t); else if (t < T.mill - .24) agentShot(c, t); else if (t < T.find) millShot(c, t);
  else if (t < T.lines) {
    // The band saw comes down through the old picture, and what is behind it is the new one.
    const k = ease.io(at(t, T.lines - .34, T.lines)); findShot(c, t); if (k > 0) { const y = lerp(-BAND.h - BAND.deep - 10, BAND.top, k); c.save(); c.beginPath(); c.rect(0, 0, W, Math.max(0, y)); c.clip(); linesShot(c, t); c.restore(); band(c, y, run(t)); }
  }
  else if (t < T.kinds) linesShot(c, t); else if (t < T.alert) kindsShot(c, t); else if (t < T.ask) alertShot(c, t); else if (t < T.race) askShot(c, t); else if (t < T.end) raceShot(c, t); else endShot(c, t);
};
