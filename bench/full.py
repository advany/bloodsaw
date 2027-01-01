"""Fills a small disk to the last byte, and looks what that does to those who send, to the lines that were there, and to who asks:
python3 bench/full.py ./bloodsaw (on a Mac, because it makes a disk image)"""
import json, os, random, subprocess, sys, tempfile, time, urllib.error, urllib.request

bin, port, KEY = sys.argv[1], int(os.environ.get('PORT', 7771)), 'key_full'
image = tempfile.mktemp(prefix='full-', suffix='.dmg', dir=os.environ.get('TMP_IN')); mount = image[:-4]
subprocess.run(['hdiutil', 'create', '-quiet', '-size', '160m', '-fs', 'APFS', '-volname', 'bloodsaw-full', image], check=True)
subprocess.run(['hdiutil', 'attach', '-quiet', '-nobrowse', '-mountpoint', mount, image], check=True)
def start():
    p = subprocess.Popen([bin, '--data', mount + '/data', '--port', str(port), '--free-space', '0'], env={**os.environ, 'BLOODSAW_KEY': KEY, 'BLOODSAW_SEND_KEY': 'off'}, stdout=subprocess.DEVNULL)
    for _ in range(200):
        try: urllib.request.urlopen(f'http://127.0.0.1:{port}/health'); return p
        except OSError: time.sleep(.05)
def send(b):
    body = '\n'.join(json.dumps({'message': f'line {i} {random.getrandbits(300):x}', 'batch': b, 'i': i}) for i in range(1000)).encode(); t = time.time()
    try: urllib.request.urlopen(urllib.request.Request(f'http://127.0.0.1:{port}/lines', body), timeout=10); return 200, None, time.time() - t
    except urllib.error.HTTPError as e: return e.code, e.headers.get('Retry-After'), time.time() - t
def count():
    q = {'filter': {'query': '@batch:*', 'from': 'now-1d', 'to': 'now+1h'}, 'compute': [{'aggregation': 'count'}]}
    return json.load(urllib.request.urlopen(urllib.request.Request(f'http://127.0.0.1:{port}/api/v2/logs/analytics/aggregate', json.dumps(q).encode(), {'Authorization': 'Bearer ' + KEY})))['data']['buckets'][0]['computes']['c0']
bad = []
def check(what, good, saw):
    print('ok   ' if good else 'WRONG', what, saw)
    if not good: bad.append(what)
server = start()
try:
    good, refused, slow, end = 0, [], 0, time.time() + 40
    while len(refused) < 300 and time.time() < end:
        code, again, took = send(good + len(refused)); slow = max(slow, took)
        if code == 200: good += 1
        else: refused.append((code, again))
    free = os.statvfs(mount); check('the disk is full', free.f_bavail * free.f_frsize < 12_000_000, f'{free.f_bavail * free.f_frsize / 1e6:.1f} MB left after {good * 1000:,} lines')
    check('senders hear that they should try later', refused and all(code == 503 and again for code, again in refused), set(refused)); check('at once', slow < 1, f'{slow * 1000:.0f} ms at most')
    check('all lines that were confirmed can be found', count() == good * 1000, f'{count():,}')
    server.kill(); server.wait(); server = start(); check('also after a kill -9', count() == good * 1000, f'{count():,}')
    others = [f for f in os.listdir(mount) if f != 'data' and not f.startswith('.')]; server.terminate(); server.wait(); server = start(); check('and after a normal stop', count() == good * 1000, f'{count():,}')
    # Room again: everything goes on without help.
    subprocess.run(['hdiutil', 'detach', '-quiet', '-force', mount]); server.kill(); server.wait(); subprocess.run(['hdiutil', 'resize', '-size', '400m', image], check=True); subprocess.run(['hdiutil', 'attach', '-quiet', '-nobrowse', '-mountpoint', mount, image], check=True); server = start()
    codes = [send(10 ** 6 + i)[0] for i in range(20)]; check('with more room it goes on', codes == [200] * 20 and count() == good * 1000 + 20_000, f'{count():,}')
finally:
    server.kill(); server.wait(); subprocess.run(['hdiutil', 'detach', '-quiet', '-force', mount]); os.remove(image)
sys.exit(bool(bad))
