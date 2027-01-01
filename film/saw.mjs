// What a sawmill needs: the blade of the icon, logs, dust, and the band saw under the pages.
import fs from 'node:fs'; import path from 'node:path'; import { Canvas } from 'skia-canvas';
import { W, H, C, clamp, lerp, at, ease, rnd, wave, circle } from './draw.mjs';

/** A picture that is drawn once, `k` times as large, and then used again and again. */
const kept = new Map();
export const once = (name, w, h, k, draw) => { if (!kept.has(name)) { const s = new Canvas(Math.ceil(w * k), Math.ceil(h * k)), x = s.getContext('2d'); x.scale(k, k); draw(x); kept.set(name, s); } return kept.get(name); };

// --- The blade -----------------------------------------------------------------------------------------------
const icon = fs.readFileSync(path.join(import.meta.dirname, '../web/icon.svg'), 'utf8').match(/<path d="M([^Z]+)Z/)[1].split('L').map(p => p.split(' ').map(v => (v - 32) / 31));
const CORE = Math.min(...icon.map(([x, y]) => Math.hypot(x, y)));
const outline = (c, x, y, r, a) => { const s = Math.sin(a) * r, k = Math.cos(a) * r; c.beginPath(); icon.forEach(([u, v], i) => i ? c.lineTo(x + u * k - v * s, y + u * s + v * k) : c.moveTo(x + u * k - v * s, y + u * s + v * k)); c.closePath(); };
/** The blade at (x, y), turned by `a`. It is half full of blood, and the blood stays level while the blade turns. `spin` is how
 *  far it turns in a second, and smears the teeth. */
export const blade = (c, x, y, r, a, { t = 0, spin = 0, steel = '#d9cfe8', full = -.19, slosh = 0 } = {}) => {
  const sweep = Math.abs(spin) / 120 / 5, n = clamp(Math.ceil(sweep / .035), 1, 7), one = n === 1 ? 1 : 1 - .06 ** (1 / n);
  const level = q => y - r * full + wave((q - x) * (460 / r), t, r * .15, 0) + slosh * r * Math.sin((q - x) / r * 2.2 + t * 9);
  const paint = () => { c.fillStyle = steel; c.fillRect(x - r, y - r, 2 * r, 2 * r); c.beginPath(); c.moveTo(x - r, y + r); for (let q = -1; q <= 1.001; q += .05) c.lineTo(x + q * r, level(x + q * r)); c.lineTo(x + r, y + r); c.closePath(); c.fillStyle = C.blood; c.fill(); };
  // Fast teeth are a haze around a solid middle.
  if (n > 1) { c.save(); c.beginPath(); c.arc(x, y, r * CORE, 0, 7); c.clip(); paint(); c.restore(); }
  for (let i = 0; i < n; i++) {
    const turn = a + Math.sign(spin) * sweep * i / n; c.save(); c.globalAlpha *= one; outline(c, x, y, r, turn); c.clip(); paint();
    // Slits, as in a real blade: they show how fast it goes.
    c.strokeStyle = 'rgba(43, 11, 46, .2)'; c.lineWidth = r * .022; c.lineCap = 'round';
    for (let k = 0; k < 5; k++) { const q = turn + k * 6.28318 / 5; c.beginPath(); c.arc(x + Math.cos(q) * r * .2, y + Math.sin(q) * r * .2, r * .42, q - .15, q + .75); c.stroke(); }
    c.restore();
  }
  circle(c, x, y, r * .274, C.cap); circle(c, x, y, r * .113, C.velvet);
};

// --- Logs ----------------------------------------------------------------------------------------------------
/** A ring that isn't quite round. */
const ringPath = (c, x, y, r, seed, off = .035) => { const n = r > 110 ? 140 : 44; c.beginPath(); for (let i = 0; i <= n; i++) { const q = i / n * 6.28318, k = r * (1 + off * Math.sin(q * 2 + seed * 7) + off * .6 * Math.sin(q * 3 + seed * 13) + off * .3 * Math.sin(q * 7 + seed * 5)); i ? c.lineTo(x + Math.cos(q) * k, y + Math.sin(q) * k) : c.moveTo(x + Math.cos(q) * k, y + Math.sin(q) * k); } c.closePath(); };
/** The end of a log: bark, wood, and a ring for every year. */
export const logEnd = (c, x, y, r, { bark = '#1d0620', wood = '#36112f', line = '#55285f', n = 4, seed = 1, heart = line } = {}) => {
  ringPath(c, x, y, r * .985, seed, .012); c.fillStyle = bark; c.fill(); ringPath(c, x, y, r * .875, seed, .014); c.fillStyle = wood; c.fill();
  const ox = (rnd(seed, 1) - .5) * r * .14, oy = (rnd(seed, 2) - .5) * r * .14; c.strokeStyle = line;
  for (let i = 1; i <= n; i++) { const k = i / (n + .9), p = 1 - k; c.lineWidth = r * (.028 + .014 * rnd(seed, i)) * (4 / n) ** .55; ringPath(c, x + ox * p, y + oy * p, r * .875 * k * (.97 + .06 * rnd(seed, i + 9)), seed + i * .07); c.stroke(); }
  circle(c, x + ox, y + oy, r * .045, heart);
  // It dries, and so it cracks.
  const q = rnd(seed, 3) * 6.28, s = Math.sin(q), k = Math.cos(q); c.beginPath(); c.moveTo(x + ox + k * r * .1, y + oy + s * r * .1); c.lineTo(x + k * r * .84 - s * r * .035, y + s * r * .84 + k * r * .035); c.lineTo(x + k * r * .84 + s * r * .035, y + s * r * .84 - k * r * .035); c.closePath(); c.fillStyle = bark; c.fill();
};
/** What the logs in the film say: lines as a Hadoop file system writes them, with made-up numbers. */
export const SAID = Array.from({ length: 96 }, (_, i) => {
  const n = (k, a, b) => Math.floor(a + rnd(i, k) * (b - a)), two = v => String(v).padStart(2, '0'), ip = k => `10.25${n(k, 0, 2)}.${n(k + 1, 1, 255)}.${n(k + 2, 1, 255)}`, blk = `blk_${n(1, 0, 2) ? '-' : ''}${n(2, 1, 9)}${String(n(3, 0, 1e9)).padStart(9, '0')}${String(n(4, 0, 1e9)).padStart(9, '0')}`, at = `0811${two(n(5, 9, 12))} ${two(n(6, 0, 24))}${two(n(7, 0, 60))}${two(n(8, 0, 60))} ${n(9, 13, 3800)}`, a = ip(10);
  return at + [` INFO dfs.DataNode$DataXceiver: Receiving block ${blk} src: /${a}:${n(13, 33000, 60000)} dest: /${a}:50010`, ` INFO dfs.DataNode$PacketResponder: Received block ${blk} of size 67108864 from /${a} and ${ip(14)}`, ` INFO dfs.FSNamesystem: BLOCK* NameSystem.addStoredBlock: blockMap updated: ${a}:50010 is added to ${blk} size 67108864`,
    ` INFO dfs.DataNode$PacketResponder: PacketResponder ${n(17, 0, 3)} for block ${blk} terminating after ${n(18, 2, 90)} packets`, ` WARN dfs.DataNode$DataXceiver: ${a}:50010:Got exception while serving ${blk} to /${ip(14)}:`][i % 9 === 8 ? 4 : i % 4];
});
/** A long log on its side, from x0 to x1, with lines all around it. `roll` turns it. */
export const longLog = (c, x0, x1, y, r, { roll = 0, body = '#cfc0ec', ink = C.velvet, shade = '#b39fd8', size = 21, rows = 30, shift = 0, font = 'Menlo', seed = 0 } = {}) => {
  if (x1 <= x0) return; c.save(); c.beginPath(); c.rect(x0, y - r, x1 - x0, 2 * r); c.clip(); c.fillStyle = body; c.fillRect(x0, y - r, x1 - x0, 2 * r);
  // Under the light it is pale, and below it is darker.
  c.fillStyle = shade; c.globalAlpha = .55; c.fillRect(x0, y + r * .58, x1 - x0, r); c.globalAlpha = .45; c.fillRect(x0, y + r * .84, x1 - x0, r); c.globalAlpha = .5; c.fillRect(x0, y - r, x1 - x0, r * .09); c.globalAlpha = 1;
  c.font = `bold ${size}px ${font}`; c.fillStyle = ink; c.textBaseline = 'middle';
  for (let i = 0; i < rows; i++) { const q = (i / rows * 6.28318 + roll) % 6.28318, k = Math.cos(q); if (k < .09) continue; c.save(); c.translate(x0 - 60 - 330 * rnd(i, 4) + shift * 0, y + Math.sin(q) * r); c.scale(1, k); c.globalAlpha = .25 + .6 * k; c.fillText(SAID[(i + seed) % SAID.length], 0, 0); c.restore(); }
  c.restore();
};

// --- Dust ----------------------------------------------------------------------------------------------------
const DUST = ['#cfc0ec', '#f8f6fc', '#b39fd8', '#c8102e', '#e3a9bb'];
/** Chips that fly off while the blade goes from t0 to t1. `from(t)` is where it cuts, and `way` is where they go. */
export const dust = (c, t, t0, t1, from, { n = 260, way = Math.PI * .94, spread = .5, power = 900, size = 9, life = 1.1, g = 2100, colors = DUST, seed = 1, floor = 1e9 } = {}) => {
  if (t < t0 || t > t1 + life) return;
  for (let i = 0; i < n; i++) {
    const b = t0 + (t1 - t0) * (i + rnd(i, seed)) / n, s = t - b; if (s <= 0 || s > life) continue;
    const [x, y] = from(b), a = way + (rnd(i, seed + 1) - .5) * 2 * spread, v = power * (.25 + .75 * rnd(i, seed + 2)), drag = (1 - Math.exp(-1.6 * s)) / 1.6, px = x + Math.cos(a) * v * drag, py = y + (rnd(i, seed + 7) - .5) * 40 + Math.sin(a) * v * drag + g * s * s / 2, k = size * (.35 + .9 * rnd(i, seed + 3) ** 2);
    if (py > floor) continue; c.save(); c.translate(px, py); c.rotate(rnd(i, seed + 4) * 6.28 + s * (rnd(i, seed + 5) - .5) * 30); c.fillStyle = colors[Math.floor(rnd(i, seed + 6) * colors.length)]; c.globalAlpha *= 1 - at(s, life * .75, life); c.fillRect(-k, -k * .38, k * 2, k * .76); c.restore();
  }
};

// --- The band saw --------------------------------------------------------------------------------------------
/** The blade on which the pages stand, with its teeth down. `y` is its upper edge, and `run` is how far it has gone. */
export const BAND = { top: 772, h: 214, tooth: 104, deep: 60 };
export const band = (c, y, run, { h = BAND.h, fill = C.blood } = {}) => {
  const w = BAND.tooth, d = BAND.deep; c.fillStyle = fill; c.fillRect(-10, y, W + 20, h + 1); c.beginPath();
  for (let x = -w * 2 - ((run % w) + w) % w; x < W + w; x += w) { c.moveTo(x, y + h); c.lineTo(x + w, y + h); c.lineTo(x + w * .25, y + h + d); c.closePath(); }
  c.fill();
};

// --- The rings of a billion lines ----------------------------------------------------------------------------
/** From afar each line is a dash in a ring, and close by it can be read. */
export const RINGS = 92; const DASHES = Array.from({ length: RINGS }, (_, i) => { const out = [], n = 5 + Math.round(i * 1.25); let q = rnd(i, 2) * 6.28; const end = q + 6.28318; while (q < end - .01) { const l = Math.min(6.28318 / n * (.45 + 1.15 * rnd(out.length, i)), end - q); out.push([q, q + l * .86, rnd(i, out.length + 40)]); q += l; } return out; });
const INKS = ['#4f2459', '#5f2f6c', '#47204f', '#70408a'];
/** `R` is the radius of the whole. `read` says how much of the text there is, from 0 to 1. The line that is looked for is in ring `FOUND` at the top. */
export const FOUND = 61;
export const grain = (c, x, y, R, { turn = 0, read = 0, hit = 0, dim = 0, inks = INKS, every = 1, line = '', id = '' } = {}) => {
  const gap = R / (RINGS + .6), thick = gap * .44 * every ** .9, whole = c.globalAlpha;
  c.save(); c.lineCap = 'butt';
  for (let i = 2; i < RINGS; i += every) {
    const r = (i + .5) * gap; if (r - gap > Math.hypot(Math.max(x, W - x), Math.max(y, H - y))) continue;
    // Only what is in the picture
    const near = y - r < H + gap && y + r > -gap; if (!near) continue;
    const at0 = turn * (i % 2 ? 1 : .8) * (1 - .35 * i / RINGS), close = R > 3200;
    for (const [q0, q1, k] of DASHES[i]) {
      const a = q0 + at0, b = q1 + at0;
      if (close) { const m = ((a + Math.PI / 2 + Math.PI) % 6.28318 + 6.28318) % 6.28318 - Math.PI, half = (q1 - q0) / 2 + 1.5 * W / r; if (Math.abs(m) > half && Math.abs(m + q1 - q0) > half) continue; }
      if (read < 1) { c.globalAlpha = whole * (1 - read) * (1 - .62 * dim); c.strokeStyle = inks[Math.floor(k * inks.length)]; c.lineWidth = thick; c.beginPath(); c.arc(x, y, r, a, b); c.stroke(); }
    }
    if (read > 0 && close) ringText(c, x, y, r, SAID[(i * 7) % SAID.length], gap * .36, '#8d68a6', whole * read * (1 - .45 * dim) * (1 - .6 * at(y - r, 780, 860)), (rnd(i, 5) - .5) * 900 * gap / 150);
  }
  c.restore();
  if (hit > 0) {
    const r = (FOUND + .5) * gap, half = Math.min(.9, line.length * gap * .36 * .602 / 2 / r); c.save();
    // The ring around it makes room.
    c.strokeStyle = C.velvet; c.lineWidth = gap * 1.02; c.beginPath(); c.arc(x, y, r, -Math.PI / 2 - Math.max(half * 1.02, .05), -Math.PI / 2 + Math.max(half * 1.02, .05)); c.stroke();
    if (read < 1) { c.globalAlpha = 1 - read; c.strokeStyle = '#ff3b5c'; c.lineWidth = thick * (1 + .5 * (1 - read)); c.beginPath(); c.arc(x, y, r, -Math.PI / 2 - .075, -Math.PI / 2 + .075); c.stroke(); c.globalAlpha = 1; }
    if (read > 0) foundText(c, x, y, r, line, id, gap * .36, read);
    c.restore();
  }
};
/** Letters along a ring, around its top. */
const ringText = (c, x, y, r, s, size, fill, alpha, shift = 0) => {
  const w = size * .602; c.save(); c.font = `bold ${size}px Menlo`; c.fillStyle = fill; c.globalAlpha = alpha; c.textBaseline = 'middle'; c.textAlign = 'center';
  for (let i = 0; i < s.length; i++) { const d = (i - s.length / 2 + .5) * w + shift, px = x + d; if (px < -w * 2 || px > W + w * 2) continue; const q = d / r; c.save(); c.translate(x + Math.sin(q) * r, y - Math.cos(q) * r); c.rotate(q); c.fillText(s[i], 0, 0); c.restore(); }
  c.restore();
};
const foundText = (c, x, y, r, s, id, size, alpha) => {
  const w = size * .602, from = s.indexOf(id), mid = from + id.length / 2; c.save(); c.globalAlpha = alpha; const half = (id.length / 2 + .55) * w / r;
  c.strokeStyle = C.blood; c.lineWidth = size * 1.75; c.lineCap = 'butt'; c.beginPath(); c.arc(x, y, r, -Math.PI / 2 - half, -Math.PI / 2 + half); c.stroke(); c.restore();
  ringText(c, x, y, r, s, size, '#fff', alpha, (s.length / 2 - mid) * w);
};
export { lerp, ease };
