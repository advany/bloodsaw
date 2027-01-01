"""Kills Bloodsaw with -9 while lines pour in, again and again, and looks whether every line that was confirmed is there:
python3 bench/crash.py ./bloodsaw [seconds]
Eight senders each talk one of the formats. When a request fails they send it again, as real senders do, so a batch may be
there twice. It may never be missing, and never be there for a part."""
import concurrent.futures, gzip, json, os, random, shutil, signal, subprocess, sys, tempfile, threading, time, urllib.request

bin, seconds, port, KEY = sys.argv[1], float((sys.argv[2:] or [40])[0]), int(os.environ.get('PORT', 7761)), 'key_crash'
work = tempfile.mkdtemp(prefix='crash-', dir=os.environ.get('TMP_IN')); LINES = 700; over = threading.Event(); sent = {}; tries = {}; numbers = iter(range(1, 10 ** 9)); lock = threading.Lock()

def start():
    p = subprocess.Popen([bin, '--data', work, '--port', str(port)], env={**os.environ, 'BLOODSAW_KEY': KEY, 'BLOODSAW_SEND_KEY': 'off'}, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL); t = time.time()
    while time.time() - t < 30:
        try: urllib.request.urlopen(f'http://127.0.0.1:{port}/health', timeout=5); return p, time.time() - t
        except OSError: time.sleep(.005)
    sys.exit('It did not start again.')

def body(kind, b):
    ns = time.time_ns(); text = lambda i: f'batch {b} line {i} took {i * 7 % 913}ms for {b * 7919 + i:012x}'
    one = lambda i: json.dumps({'message': text(i), 'batch': b, 'i': i})
    if kind == 0: return '/api/v2/logs', gzip.compress(('[' + ','.join('{"ddsource":"x","service":"dd","message":' + json.dumps(one(i)) + '}' for i in range(LINES)) + ']').encode(), 1), {'Content-Encoding': 'gzip'}
    if kind == 1: return '/_bulk', ''.join('{"create":{}}\n' + one(i) + '\n' for i in range(LINES)).encode(), {'Content-Type': 'application/x-ndjson'}
    if kind == 2: return '/loki/api/v1/push', json.dumps({'streams': [{'stream': {'service': 'loki'}, 'values': [[str(ns), one(i)] for i in range(LINES)]}]}).encode(), {'Content-Type': 'application/json'}
    if kind == 3: return '/services/collector', ''.join(json.dumps({'event': {'message': text(i), 'batch': b, 'i': i}}) for i in range(LINES)).encode(), {}
    return '/lines', '\n'.join(one(i) for i in range(LINES)).encode(), {}

def sender(n):
    while not over.is_set():
        with lock: b = next(numbers)
        path, data, headers = body(n % 5, b); tries[b] = 0
        while True:
            if over.is_set() and tries[b]: break
            try:
                tries[b] += 1
                with urllib.request.urlopen(urllib.request.Request(f'http://127.0.0.1:{port}{path}', data, headers), timeout=10) as r:
                    answer = r.read()
                    if r.status < 300 and not (path == '/_bulk' and json.loads(answer)['errors']): sent[b] = LINES; break
            except OSError: time.sleep(.01)
            except Exception as e:
                if type(e).__module__ != 'http.client': raise
                time.sleep(.01)

server, _ = start(); kills, slowest, end = 0, 0, time.time() + seconds
crew = [threading.Thread(target=sender, args=(n,)) for n in range(8)]; [t.start() for t in crew]
try:
    while time.time() < end:
        time.sleep(random.choice([.05, .3, 1, 2, 3])); server.kill(); server.wait(); kills += 1
        if random.random() < .3: # Also in the middle of getting up.
            q = subprocess.Popen([bin, '--data', work, '--port', str(port)], env={**os.environ, 'BLOODSAW_KEY': KEY, 'BLOODSAW_SEND_KEY': 'off'}, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL); time.sleep(random.random() * .1); q.kill(); q.wait(); kills += 1
        server, took = start(); slowest = max(slowest, took)
    over.set(); [t.join() for t in crew]; server.kill(); server.wait(); kills += 1; server, took = start()
    # With nothing to do it is gone at once, and Linux can hold its port a little longer than that.
    for i in range(16):
        if i % 4: server.kill()
        else: server.terminate()
        server.wait(); kills += i % 4 > 0; server, took = start(); slowest = max(slowest, took)
    def ask(low):
        q = {'filter': {'query': f'@batch:[{low} TO {low + 4999}]', 'from': 'now-1d', 'to': 'now+1h'}, 'compute': [{'aggregation': 'count'}, {'aggregation': 'sum', 'metric': '@i'}], 'group_by': [{'facet': '@batch', 'limit': 5000}]}
        r = json.load(urllib.request.urlopen(urllib.request.Request(f'http://127.0.0.1:{port}/api/v2/logs/analytics/aggregate', json.dumps(q).encode(), {'Authorization': 'Bearer ' + KEY}))); return {int(b['by']['@batch']): (b['computes']['c0'], b['computes']['c1']) for b in r['data']['buckets']}
    there = {}; [there.update(ask(low)) for low in range(0, max(tries) + 1, 5000)]
    missing = [b for b in sent if b not in there]; part = [b for b, (n, total) in there.items() if n % LINES or total != n // LINES * (LINES * (LINES - 1) // 2)]; odd = [b for b, (n, _) in there.items() if n > LINES * tries.get(b, 0)]
    twice = sum(n // LINES > 1 for n, _ in there.values())
    print(f'{kills} times kill -9, {len(sent) * LINES:,} lines confirmed, {len(missing)} batches missing, {len(part)} there for a part, {len(odd)} there more often than they were sent. {twice} batches are there twice, because their answer was lost. It was back within {slowest:.2f} seconds each time.')
    if missing or part or odd: print('missing', missing[:9], 'part', [(b, there[b]) for b in part[:9]], 'odd', odd[:9]); sys.exit(1)
finally: over.set(); server.kill(); server.wait(); shutil.rmtree(work, ignore_errors=True)
