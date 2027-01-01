// The picture that leads to the film: node play.mjs ../docs/play.jpg. The bill falls apart, and the blade that did it is the button.
import { Canvas } from 'skia-canvas'; import fs from 'node:fs'; import { W, H, C, circle } from './draw.mjs'; import { blade } from './saw.mjs'; import { T, billShot, cutY } from './scenes.mjs';
const sheet = new Canvas(W, H), c = sheet.getContext('2d'), k = .92, x = 1879, y = cutY(x), r = 172;
c.fillStyle = C.blood; c.fillRect(0, 0, W, H); c.translate(26, H * (1 - k) / 2); c.scale(k, k); billShot(c, T.split + .085);
// It hasn't cut further than this.
c.fillStyle = C.page; c.fillRect(x, 0, W, 600);
blade(c, x, y, r, .2, { t: 1 }); circle(c, x, y, r * .5, C.cap); circle(c, x, y, r * .43, C.velvet);
const s = r * .25; c.beginPath(); c.moveTo(x - s * .72, y - s); c.lineTo(x + s * 1.08, y); c.lineTo(x - s * .72, y + s); c.closePath(); c.fillStyle = c.strokeStyle = C.white; c.lineJoin = 'round'; c.lineWidth = s * .28; c.fill(); c.stroke();
fs.writeFileSync(process.argv[2], sheet.toBufferSync('jpeg', { quality: .84 }));
