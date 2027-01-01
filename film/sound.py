"""The sound of the film, made from nothing but sums: python3 sound.py  (reads timing.json, writes sound.wav)

The organ plays the first notes of Bach's Toccata in D minor, which belong to everybody. The voice over it is a singing saw."""
import json, numpy as np
from scipy.signal import fftconvolve, butter, sosfilt
from scipy.io import wavfile
SR = 48000
T = json.load(open('timing.json')); END = T['stop'] + .2
rng = np.random.default_rng(1897)  # the year Dracula came out
mix = {k: np.zeros((int(END * SR), 2)) for k in ('dry', 'wet', 'beat')}

def secs(n): return np.arange(int(n * SR)) / SR
def put(x, at, gain=1., pan=0., bus='dry', send=0.):
    """Adds a sound at a time. `pan` goes from -1 to 1, and may move. `send` is how much of it goes to the hall."""
    i = int(at * SR)
    if x.ndim == 1: x = np.stack([x * np.cos((pan + 1) * np.pi / 4), x * np.sin((pan + 1) * np.pi / 4)], 1) * 1.414
    if i < 0: x, i = x[-i:], 0
    n = min(len(x), len(mix[bus]) - i)
    if n <= 0: return
    mix[bus][i:i + n] += x[:n] * gain
    if send: mix['wet'][i:i + n] += x[:n] * gain * send
def band(x, lo, hi, order=2): return sosfilt(butter(order, [lo, hi], 'band', fs=SR, output='sos'), x, axis=0)
def low(x, f, order=2): return sosfilt(butter(order, f, 'low', fs=SR, output='sos'), x, axis=0)
def high(x, f, order=2): return sosfilt(butter(order, f, 'high', fs=SR, output='sos'), x, axis=0)
def noise(d): return rng.standard_normal(int(d * SR))
def phase(f): return 2 * np.pi * np.cumsum(f) / SR
def sweep(f0, f1, d, bend=1.): t = secs(d) / d; return np.sin(phase(f0 * (f1 / f0) ** (t ** bend)))
def fade(x, a=.002, r=.01): n, m = min(int(a * SR), len(x)), min(int(r * SR), len(x)); x = x.copy(); x[:n] *= np.linspace(0, 1, n)[:, None] if x.ndim > 1 else np.linspace(0, 1, n); x[-m:] *= np.linspace(1, 0, m)[:, None] if x.ndim > 1 else np.linspace(1, 0, m); return x
def midi(n): return 440 * 2 ** ((n - 69) / 12)

# --- instruments ---------------------------------------------------------------------------------------------
def slam():
    d = 1.3; t = secs(d); x = sweep(110, 30, d, .35) * np.exp(-t * 4.2) * 1.3 + low(noise(d), 900) * np.exp(-t * 13) * .9 + high(noise(d), 2500) * np.exp(-t * 32) * .3; return fade(np.tanh(x * 1.5), r=.2)
def plink(f=620, size=1.):  # a drop that falls in water: the pitch jumps up
    d = .42; t = secs(d); a = np.sin(phase(f * (1 + 1.5 * np.clip(t / .075, 0, 1) ** 1.6))) * np.exp(-t * 27 / size); b = np.zeros_like(a); q = int(.085 * SR); t2 = t[:-q]
    b[q:] = np.sin(phase(f * 1.9 * (1 + .8 * np.clip(t2 / .05, 0, 1)))) * np.exp(-t2 * 40) * .45; return fade(a + b + high(noise(d), 3000) * np.exp(-t * 190) * .12)
def bubble(f, d=.07): t = secs(d); return fade(np.sin(phase(f * (1 + .9 * t / d))) * np.sin(np.pi * t / d) ** 1.3)
def whoosh(d, f0, f1, peak=.7):
    n, out, t = noise(d), np.zeros(int(d * SR)), secs(d) / d; f = f0 * (f1 / f0) ** t; edges = np.geomspace(min(f0, f1) * .7, max(f0, f1) * 1.4, 13)
    for a, b in zip(edges, edges[1:]): out += band(n, a, b, 1) * np.exp(-(np.log(f / np.sqrt(a * b)) / .33) ** 2)
    env = np.where(t < peak, (t / peak) ** 2, ((1 - t) / (1 - peak)) ** 1.5); return fade(out * env * 2.2)
def organ(notes, d, bright=1., attack=.012, release=.16):
    t = secs(d); out = np.zeros((len(t), 2)); bars = [(.5, .55), (1, 1.), (1.5, .32), (2, .75 * bright), (3, .42 * bright), (4, .42 * bright), (5, .16 * bright), (6, .2 * bright), (8, .22 * bright)]
    for n in notes:
        f = midi(n)
        for m, g in bars:
            for ch, cents in ((0, -3.5), (1, 3.5)): out[:, ch] += np.sin(2 * np.pi * f * m * 2 ** (cents / 1200) * t + rng.uniform(0, 6.28)) * g
    chiff = high(noise(d), 1800)[:, None] * np.exp(-t * 60)[:, None] * .25
    return fade(out / len(notes) ** .7 * .3 + chiff * .3, attack, release)
def tooth(f, d): t = secs(d); return 2 * ((f * t) % 1) - 1
def bass(n, d=.21): t = secs(d); f = midi(n); return fade((low(tooth(f, d) + .6 * tooth(f * 1.004, d), 420) * 1.3 + np.sin(2 * np.pi * f * t)) * np.exp(-t * 5.5), .003, .04)
def kick(): d = .3; t = secs(d); return fade(np.tanh((sweep(165, 46, d, .32) * np.exp(-t * 11) + high(noise(d), 2000) * np.exp(-t * 260) * .5) * 1.6))
def clap(): d = .24; t = secs(d); e = sum(np.exp(-np.clip(t - o, 0, 9) * k) * (t >= o) for o, k in ((0, 190), (.011, 190), (.023, 26))); return fade(band(noise(d), 900, 3800) * e * .8)
def tick(f=2100): d = .05; t = secs(d); return fade(np.sin(2 * np.pi * f * t) * np.exp(-t * 130) + high(noise(d), 4000) * np.exp(-t * 320) * .5)
def pluck(n, d=.5): t = secs(d); f = midi(n); return fade((np.sin(2 * np.pi * f * t) + .5 * np.sin(4 * np.pi * f * t) * np.exp(-t * 9) + .25 * np.sin(2 * np.pi * f * 4.01 * t) * np.exp(-t * 24)) * np.exp(-t * 9))
def heart_beat(f=62): d = .26; t = secs(d); return fade(np.sin(phase(f * (1 - .35 * t / d))) * np.exp(-t * 15) + low(noise(d), 160) * np.exp(-t * 24) * .8, .006, .05)
def heart(at, g=1.):  # lub-dub
    for o, f, k in ((0, 62, 1.), (.2, 78, .7)): put(heart_beat(f), at + o, g * k, send=.12)

# What a sawmill adds
def wood(f=190, d=.5):  # a log that is hit
    t = secs(d); x = sum(np.sin(2 * np.pi * f * m * t) * np.exp(-t * k) * g for m, k, g in ((1, 18, 1.), (2.57, 30, .6), (4.9, 46, .35), (7.3, 70, .2))); return fade(x + band(noise(d), 200, 2400) * np.exp(-t * 60) * .9)
def stroke(there, d=.2):  # one pull of a hand saw. Its teeth go faster on the way there
    t = secs(d) / d; f = 120 + (70 * t if there else 70 * (1 - t)); rasp = .35 + .65 * (((np.cumsum(f) / SR) % 1) ** 2); return fade(band(noise(d), 1700 if there else 1300, 7200 if there else 5200) * rasp * np.sin(np.pi * t) ** .8, .01, .03)
def blade(d, f0, f1, load=1., up=.05, down=.1, teeth=94.):
    """A circular saw: a motor that hums, teeth that rattle, and wood that gives way. `f0` and `f1` are its tone."""
    t = secs(d) / d; f = f0 * (f1 / f0) ** t * (1 + .006 * np.sin(secs(d) * 41)); g = np.clip(t * d / up, 0, 1) ** 1.5 * np.clip((1 - t) * d / down, 0, 1)
    bite = ((np.cumsum(np.full(len(t), teeth)) / SR) % 1); whine = sum(np.sin(phase(f * m)) * a for m, a in ((1, .5), (2, .32), (3, .2), (4.02, .12), (6.01, .07)))
    rip = band(noise(d), 500, 6500) * (.25 + .9 * bite ** 1.5) * load; growl = low(tooth(teeth, d) + .5 * tooth(teeth * 1.01, d), 700) * .5 * load
    return fade(np.tanh((whine * .5 + rip * .85 + growl * .5) * 1.1) * g)
def singing(notes, end, depth=34, bow=.05):
    """A saw that is bent and played with a bow. `notes` are (time, note): it slides from one to the next, and trembles."""
    t0 = notes[0][0]; d = end - t0; t = secs(d); pitch = np.full(len(t), float(notes[0][1]))
    for (a, n), (_, old) in zip(notes[1:], notes): k = np.clip((t - (a - t0) + .05) / .13, 0, 1); k = k * k * (3 - 2 * k); pitch += (n - old) * k
    since = np.zeros(len(t)); starts = [a - t0 for a, _ in notes]
    for a in starts: since = np.where(t >= a, t - a, since)
    tremble = depth / 100 * np.sin(2 * np.pi * np.cumsum(5.3 + .5 * np.sin(t * .9)) / SR) * np.clip(since / .35, .25, 1); f = midi(pitch + tremble); p = phase(f)
    tone = np.sin(p) + .16 * np.sin(2 * p + .4) + .07 * np.sin(3 * p) + .025 * np.sin(5 * p); hiss = np.sin(p + 2.2 * low(noise(d), 300) * 6) * bow
    return fade((tone + hiss) * (.86 + .14 * np.sin(2 * np.pi * 5.3 * t + 1)), .09, .22)

# --- 1. the bill, and the saw that comes for it --------------------------------------------------------------
put(slam(), 0, .95, send=.3)
put(organ([69, 81, 57], .13), .01, .8, send=.5); put(organ([67, 79, 55], .11), .14, .75, send=.5); put(organ([69, 81, 57, 45], .62, release=.35), .25, .85, send=.7)   # A, G, A
put(heart_beat(62), T['beats'][0], .95, pan=.35, send=.12); put(heart_beat(78), T['beats'][1], .75, pan=.35, send=.12)
put(wood(210), T['cheaper'], .55, pan=.4, send=.3); put(organ([62, 65, 69, 74], .42, .8, release=.3), T['cheaper'], .5, pan=.2, send=.6); put(slam(), T['cheaper'], .42, send=.3)
c = T['cut']; a, b = T['pile']
up = .95; t = secs(up) / up; put(blade(up, 70, midi(69), .12, up=.7, down=.02, teeth=60), c - up + .06, .55, pan=-.7, send=.2)   # it gets up to speed
put(singing([(c - 1.05, 50), (c - .6, 57), (c - .1, 69)], a + .05), c - 1.05, .2, pan=-.3, send=.8)
put(blade(b - a + .1, midi(69), midi(62), 1.2, up=.015, down=.12), a - .02, .95, pan=-.1, send=.25); put(slam(), a, .6, pan=-.3, send=.3)
for i in range(9): put(wood(rng.uniform(150, 330), .3), a + (b - a) * (i + .4) / 9, rng.uniform(.2, .42), pan=-.6 + i * .12, send=.25)
put(blade(.26, midi(64), midi(74), .1, up=.01, down=.24), b + .06, .3, pan=.8, send=.4)
# It holds its breath, and falls: G, F, E, D, C sharp
run = np.linspace(T['split'] - .13, T['agent'] - .098, 5)
for at, n in zip(run, (67, 65, 64, 62, 61)): put(organ([n, n + 12, n - 12], .11 if n != 61 else .13), at, .66, send=.45)
put(whoosh(.5, 300, 2400, .9), T['split'] - .04, .55, send=.2)
for i in range(7): put(wood(rng.uniform(110, 240), .4), T['split'] + .07 + i * .045, .3, pan=rng.uniform(-.7, .5), send=.3)

# --- the beat ------------------------------------------------------------------------------------------------
B = .5; start, stop = T['agent'], T['race']
put(slam(), start, .55, send=.2); put(organ([50, 57, 62, 65, 69], .8, .8, release=.4), start, .5, send=.5)
line = [38, 38, 50, 38, 41, 38, 43, 41, 38, 38, 50, 38, 44, 43, 41, 37]
for k in range(int(round((stop - start) / B))):
    at = start + k * B; put(kick(), at, .62, bus='beat')
    if k % 2: put(clap(), at, .30, bus='beat', send=.12)
    for j in range(2): put(bass(line[(k * 2 + j) % 16]), at + j * B / 2, .46, bus='beat')
    # A hand saw instead of a hat: there, and back.
    put(stroke(True), at - .02, .085, pan=-.25, bus='beat'); put(stroke(False), at + B / 2 - .02, .12, pan=.25, bus='beat')
    if k == int(round((stop - start) / B)) - 1:
        for j in range(4): put(clap(), at + j * B / 4, .12 + .05 * j, bus='beat', send=.15)
chords = [[62, 65, 69], [62, 65, 70], [62, 67, 70], [61, 64, 69]]
for k in range(int((stop - start) / 2)):
    for o in (.75, 1.25): put(organ(chords[k % 4], .17, .55), start + k * 2 + o, .24, bus='beat', send=.25)
m = T['mill']; f = T['find']; h = T['hits']
put(singing([(m + .02, 74), (m + 1, 70), (m + 1.5, 67), (T['saw'][1] + .02, 76), (T['turned'], 73), (T['dive'], 69), (f, 74)], f + .9), m + .02, .17, pan=-.1, send=.9)
put(singing([(h + .01, 81), (f + 2, 82), (f + 2.5, 79)], T['lines'] - .2), h + .01, .18, pan=.1, send=.9)
k = T['kinds']; put(singing([(k + .5, 74), (k + 1, 70), (k + 1.5, 67), (T['alert'], 73), (T['alert'] + .5, 76)], T['ask'] - .25), k + .5, .13, pan=-.1, send=.9)
put(singing([(T['answer'], 77), (T['answer'] + .5, 81), (T['answer'] + 1, 77)], T['race'] - .15), T['answer'], .14, send=.9)

# --- 2. four lines -------------------------------------------------------------------------------------------
for i, at in enumerate(T['swaps']): put(wood(170 + 28 * i), at, .75, pan=-.3 + .2 * i, send=.25); put(pluck([62, 65, 69, 74][i], .5), at, .42, pan=-.3 + .2 * i, send=.35); put(tick(1500), at, .35)
put(whoosh(.62, 260, 2300, .92), m - .78, .5, send=.2)

# --- 3. a billion lines --------------------------------------------------------------------------------------
put(slam(), m, .85, send=.3); put(wood(88, .8), m, 1.1, send=.35); put(wood(120, .5), m + .17, .4, pan=.3, send=.3)
a, b = T['saw']; put(blade(.6, 90, midi(62), .1, up=.5, down=.03, teeth=60), a - .58, .4, pan=-.7, send=.2)
parts = 24; x = blade(b - a, midi(62), midi(74), 1.05, up=.03, down=.05); n = len(x); pan = np.linspace(-.7, .6, n)
put(np.stack([x * np.cos((pan + 1) * np.pi / 4), x * np.sin((pan + 1) * np.pi / 4)], 1) * 1.414, a, .62, send=.2)
for i in range(parts): u = i / parts; put(wood(160 + 220 * u + rng.uniform(-20, 20), .22), a + (b - a) * u, rng.uniform(.1, .2), pan=-.7 + 1.3 * u, send=.15)
put(wood(240, .6), b, .9, pan=.5, send=.4); put(slam(), b, .5, send=.3); put(organ([61, 64, 69, 73], .5, .8, release=.35), b, .42, send=.6); put(plink(520, 1.4), b + .03, .6, pan=.2, send=.6)
put(whoosh(.35, 500, 1300, .5), b + .1, .2, send=.2); put(wood(300, .4), T['turned'], .5, send=.4)
put(whoosh(.62, 180, 1900, .93), T['dive'] - .08, .55, send=.25)

# --- 4. one of them ------------------------------------------------------------------------------------------
put(low(slam(), 900), f, .4, send=.3); a, b = T['typed']
for i in range(24): put(tick(rng.uniform(1500, 2300)), a + (b - a) * (i + rng.uniform(-.2, .2)) / 24, rng.uniform(.18, .3), pan=rng.uniform(-.2, .2))
put(tick(900), T['enter'] - .012, .9); put(wood(420, .2), T['enter'] - .012, .5)
put(plink(700, 1.5), h, .95, send=.8); put(pluck(86, .9), h, .5, send=.6); put(pluck(81, .9), h + .03, .3, pan=.3, send=.6); put(organ([62, 65, 69, 74, 81], .6, .8, release=.4), h, .4, send=.6)
put(whoosh(.56, 300, 2600, .85), T['near'][0], .4, send=.25); put(low(slam(), 1400), T['near'][1] - .04, .32, send=.3)

# --- 5 to 7. the pages on the band saw -----------------------------------------------------------------------
l = T['lines']; put(blade(.36, midi(74), midi(50), .9, up=.1, down=.02), l - .36, .5, send=.2); put(slam(), l, .75, send=.3); put(wood(95, .6), l, .6, send=.3)
a, b = T['bars']; scale = [62, 65, 67, 69, 72, 74, 77, 79, 81, 84]
for i in range(20): u = i / 19; put(pluck(scale[int(u * 9.9)], .22), a + .06 + (b - a) * u, .16, pan=-.8 + 1.6 * u, send=.3)
r = T['red']; put(organ([56, 62, 65, 68], .55, .9, release=.35), r + .1, .5, send=.6); put(slam(), r + .1, .6, send=.35); put(plink(330, 1.5), r + .13, .5, send=.5); heart(r + .6, .8)
s = T['sort']
for i in range(46): put(tick(rng.uniform(900, 2600)), k + .5 * i / 46, rng.uniform(.16, .34), pan=rng.uniform(-.8, .8))
put(blade(.5, midi(50), midi(62), .7, up=.03, down=.03), k, .3, send=.1); put(slam(), s, .6, send=.25)
for i, at in enumerate(T['rows']): put(wood(200 + 26 * i, .3), at, .4, pan=-.4 + .1 * i, send=.2); put(pluck([86, 84, 81, 79, 77, 74, 72, 69][i], .35), at, .32, pan=-.4 + .1 * i, send=.35)
for at in T['buzz']:   # a phone on a table
    d = .2; t = secs(d); put(fade(np.tanh(low(tooth(152, d) + tooth(154, d), 1100) * 1.6) * (.6 + .4 * np.sign(np.sin(2 * np.pi * 31 * t))) * np.sin(np.pi * t / d) ** .4, .005, .02), at, .42, send=.1); put(wood(230, .15), at, .25)
put(pluck(81, .7), T['alert'] + .02, .42, pan=.2, send=.5); put(pluck(86, .8), T['alert'] + .14, .42, pan=.2, send=.5)
put(whoosh(.45, 180, 1100, .85), T['ask'] - .36, .5, send=.25)

# --- 8. the agent --------------------------------------------------------------------------------------------
a, b = T['asked']; put(low(slam(), 900), T['ask'], .4, send=.2)
for i in range(26): put(tick(rng.uniform(1500, 2300)), a + (b - a) * (i + rng.uniform(-.2, .2)) / 26, rng.uniform(.15, .26), pan=rng.uniform(-.15, .15))
for i, at in enumerate(T['called']): put(tick(1300 + 250 * i), at, .5); put(pluck([69, 72, 76][i], .4), at + .01, .36, send=.35)
put(organ([62, 65, 69, 74], .5, .8, release=.3), T['answer'], .42, send=.55)

# --- 9. four saws --------------------------------------------------------------------------------------------
q, go, there = T['race'], T['go'], T['there']; put(slam(), q, .7, send=.35); put(organ([50, 57, 62], .4, .7, release=.3), q, .5, send=.5)
put(blade(.56, 80, midi(57), .08, up=.4, down=.03, teeth=60), go - .55, .4, send=.2); put(tick(2800), go, .8, send=.2); put(kick(), go, .7)
for i, (e, n) in enumerate(zip(T['ends'], (81, 69, 65, 50))):
    d = max(min(e, there - go), .07); last = i == 3; put(blade(d, midi(n), midi(n + (12 if last else 7)), .8 if last else 1., up=.01, down=.05), go, (.55, .26, .24, .3)[i], pan=(-.5, -.1, .2, .5)[i], send=.15)
    if not last: put(wood(300 - 45 * i, .5), go + e, (.95, .6, .6)[i], pan=(-.5, -.1, .2)[i], send=.4); put(pluck((86, 74, 72)[i], .6), go + e, (.5, .3, .3)[i], pan=(-.5, -.1, .2)[i], send=.5)
at = go + .125
while at < there - .02: put(tick(1150 if int(at * 8) % 2 else 1000), at, .2, pan=.3); at += .125
put(wood(140, .7), there, .8, pan=.3, send=.4); put(slam(), there + .03, .8, send=.4); put(organ([50, 57, 62, 66, 69, 74], .95, .9, release=.5), there + .03, .5, send=.6)
heart(there + .75, .7)

# --- 10. the name --------------------------------------------------------------------------------------------
e, h = T['end'], T['hit']; x = blade(h - e, midi(57), midi(69), .5, up=.04, down=.04); pan = np.linspace(.9, -.5, len(x)); put(np.stack([x * np.cos((pan + 1) * np.pi / 4), x * np.sin((pan + 1) * np.pi / 4)], 1) * 1.414, e, .5, send=.3)
put(slam(), h, 1., send=.5); put(wood(130, .8), h, .8, pan=-.4, send=.5); put(plink(420, 2.), h, .5, pan=-.3, send=.6); put(whoosh(.8, 3800, 500, .06), h, .45, send=.4)
for i in range(22): put(bubble(rng.uniform(300, 1300), .05), h + .15 + .9 * rng.random() ** 1.6, rng.uniform(.04, .13), pan=rng.uniform(-.9, .9), send=.4)
put(organ([38, 50, 57, 62, 66, 69, 74], 2.3, .9, release=1.2), h, .62, send=.8)   # ends in D major, so all is well
put(singing([(h + .5, 81), (h + 1, 78), (h + 1.5, 74)], T['stop'] - .25, depth=42), h + .5, .2, send=1.); heart(h + 1.6, .75); heart(h + 2.4, .6)

# --- the hall, and the balance -------------------------------------------------------------------------------
d = 2.4; t = secs(d); hall = np.stack([low(high(noise(d), 160), 5200) * np.exp(-t * 2.9) for _ in range(2)], 1); hall[:int(.012 * SR)] = 0; hall /= np.sqrt((hall ** 2).sum(0))
wet = np.stack([fftconvolve(mix['wet'][:, c], hall[:, c])[:len(mix['wet'])] for c in range(2)], 1)
# The beat makes way for the big moments.
duck = np.ones(len(mix['beat']))
for at, deep, length in [(T['saw'][1] - .02, .35, .5), (T['hits'], .35, .5), (T['lines'] - .36, .5, .5), (T['ask'] - .34, .45, .6), (T['answer'], .3, .5)]: i = int(at * SR); n = int(length * SR); duck[i:i + n] *= 1 - deep * np.linspace(1, 0, n)
out = mix['dry'] + mix['beat'] * duck[:, None] + wet * .55
out = high(out, 28); out = np.tanh(out / np.percentile(np.abs(out), 99.7) * .82); tail = int(.35 * SR); out[-tail:] *= np.linspace(1, 0, tail)[:, None]
wavfile.write('sound.wav', SR, (out / np.abs(out).max() * .89 * 32767).astype(np.int16)); print('sound.wav', round(len(out) / SR, 2), 's')
