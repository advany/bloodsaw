"""Fills disks to the last byte while four senders pour lines in, and looks for every line that was confirmed:
python3 bench/full.py ./bloodsaw [how many disks] (the disks are images in a folder of their own. On Linux it takes root to mount them)
The first kind of disk is filled by Bloodsaw itself, and then another program takes what is left. On the second kind, the lines are random
letters, which can't be squeezed, and the other program comes in between. Of the third and larger kind, it takes all it can, in one go."""
import http.client, json, os, random, shutil, subprocess, sys, tempfile, threading, time, urllib.error, urllib.request

bin, disks, PORT, KEY, MAC = os.path.abspath(sys.argv[1]), int((sys.argv[2:] or [3])[0]), int(os.environ.get('PORT', 7771)), 'key_full', sys.platform == 'darwin'
# The size, the lines of a request, how random each is, and when the other program comes. On a Mac with little room, Bloodsaw waits for the disk.
KINDS = [('220m', 1000, 300, None), ('200m', 3000, 1200, (.1, 1.5)), ('6000m' if MAC else '1500m', 3000, 300, (.5, 1.5))]
quiet = dict(stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

def one_disk(n):
    (size, per, bits, comes), port = KINDS[n % 3], PORT + n; rnd = random.Random(time.time_ns() + n)
    work = tempfile.mkdtemp(prefix=f'bloodsaw-full-{n}-'); image, disk, said = work + '/disk.dmg', work + '/disk', work + '/said'
    server, other, out, wrong, answers, done = None, None, [], [], [], threading.Event()
    def attach():
        if MAC: cmds = [['hdiutil', 'create', '-quiet', '-size', size, '-fs', 'APFS', '-volname', f'bloodsaw-full-{n}', image], ['hdiutil', 'attach', '-quiet', '-nobrowse', '-mountpoint', disk, image]]
        else: os.mkdir(disk); cmds = [['truncate', '-s', size.upper(), image], ['mkfs.ext4', '-q', '-m', '0', image], ['sudo', 'mount', '-o', 'loop', image, disk], ['sudo', 'chown', str(os.getuid()), disk]]
        for c in cmds: subprocess.run(c, check=True, **quiet)
    def start():
        p = subprocess.Popen([bin, '--data', disk + '/data', '--port', str(port), '--free-space', '0'], env={**os.environ, 'BLOODSAW_KEY': KEY, 'BLOODSAW_SEND_KEY': 'off'}, stdout=subprocess.DEVNULL, stderr=open(said, 'a'))
        for _ in range(400):
            try: urllib.request.urlopen(f'http://127.0.0.1:{port}/health', timeout=30); break
            except OSError:
                if p.poll() is not None: break
                time.sleep(.05)
        return p
    def send(batch):
        body = '\n'.join(json.dumps({'message': f'line {i} {random.getrandbits(bits):x}', 'batch': batch, 'i': i}) for i in range(per)).encode(); t = time.time()
        try: urllib.request.urlopen(urllib.request.Request(f'http://127.0.0.1:{port}/lines', body), timeout=60); code, again = 200, None
        except urllib.error.HTTPError as e: code, again = e.code, e.headers.get('Retry-After')
        # Nobody knows whether these lines are in. A real sender sends them again.
        except (OSError, http.client.HTTPException): code, again = 0, None
        answers.append((code, again, time.time() - t)); return code
    def pour(k):
        i = 0
        while not done.is_set():
            if send(f'{k}-{i}') != 200: time.sleep(.01)
            i += 1
    def check(what, good, saw): out.append(('ok    ' if good else 'WRONG ') + what + ': ' + str(saw)); good or wrong.append(what)
    def all_there(what):
        want, maybe = per * sum(code == 200 for code, _, _ in answers), per * sum(code == 0 for code, _, _ in answers)
        q = {'filter': {'query': '@batch:*', 'from': 'now-1d', 'to': 'now+1h'}, 'compute': [{'aggregation': 'count'}]}
        try: r = json.load(urllib.request.urlopen(urllib.request.Request(f'http://127.0.0.1:{port}/api/v2/logs/analytics/aggregate', json.dumps(q).encode(), {'Authorization': 'Bearer ' + KEY}), timeout=60))
        except OSError as e: return check(what, False, f'it does not answer: {e}')
        got, warned = sum(b['computes']['c0'] for b in r['data']['buckets']), ' '.join(w['detail'] for w in r['meta'].get('warnings', [])); check(what, want <= got <= want + maybe and (got - want) % per == 0 and not warned, f'{got:,} of {want:,} {warned}')
    try:
        attach(); server = start(); t0 = time.time(); crew = [threading.Thread(target=pour, args=(k,), daemon=True) for k in range(4)]
        # It gives its room back in the end.
        with open(disk + '/ballast', 'wb') as f: f.write(rnd.randbytes(60_000_000))
        for c in crew: c.start()
        if comes: time.sleep(rnd.uniform(*comes))
        else:
            while time.time() - t0 < 60 and not (len(answers) > 100 and all(a[0] != 200 for a in answers[-100:])): time.sleep(.05)
        before = len(answers); other = subprocess.Popen(['sh', '-c', f'dd if=/dev/zero of={disk}/other bs=1048576; dd if=/dev/zero of={disk}/rest bs=512; sync'], **quiet); other.wait(); free = os.statvfs(disk); free = free.f_bavail * free.f_frsize; time.sleep(2.5); done.set()
        for c in crew: c.join()
        no, late = [a for a in answers if a[0] not in (0, 200)], sum(a[0] == 0 for a in answers)
        # Lines that get packed in the meantime give some room back.
        check('the other program found no more room', free < 40_000_000, f'{free / 1e6:.1f} MB are left, after {len(answers) - len(no) - late:,} requests were taken, {sum(a[0] == 200 for a in answers[before:])} of them while the other program wrote')
        check('senders hear that they should try later', no and all(code == 503 and again for code, again, _ in no), f'{len(no):,} times, {set((c, a) for c, a, _ in no)}, the slowest answer took {max(a[2] for a in answers):.1f} seconds{f", and {late} didn’t come" * bool(late)}')
        all_there('everything confirmed can be found'); server.kill(); server.wait(); server = start(); all_there('also after a kill -9, and a start on a full disk')
        server.terminate(); server.wait(); server = start(); all_there('and after a normal stop')
        # Room again, and it goes on by itself.
        for f in ('rest', 'other', 'ballast'): os.remove(f'{disk}/{f}')
        t1 = time.time()
        while (code := send('again')) != 200 and time.time() - t1 < 30: time.sleep(.2)
        check('with room again, it takes lines', code == 200 and [send(f'more {i}') for i in range(8)] == [200] * 8, f'after {time.time() - t1:.1f} seconds'); all_there('which are there as well')
        time.sleep(1.5); server.kill(); server.wait(); server = start(); all_there('also after another kill -9')
    except Exception as e: check('the test itself', False, repr(e)[:300])
    finally:
        done.set()
        for p in (server, other):
            if p: p.kill(); p.wait()
        subprocess.run(['hdiutil', 'detach', '-quiet', '-force', disk] if MAC else ['sudo', 'umount', '-l', disk], **quiet)
        words = [x for x in dict.fromkeys(open(said).read().splitlines()) if not x.startswith('Stopped. Everything')] if os.path.exists(said) else []; shutil.rmtree(work, ignore_errors=True)
    print(f'disk {n + 1}, {size}:\n  ' + '\n  '.join(out if wrong else out[:2] + [f'ok    and {len(out) - 2} more: every time all {out[2].split()[-1]} lines are there']) + ('\n  it said: ' + ' | '.join(words)[:900] if words and wrong else ''), flush=True); return not wrong

if not disks: sys.exit()
children = []
for n in range(disks):
    p = os.fork()
    if not p: os._exit(0 if one_disk(n) else 1)
    children.append(p)
failed = sum(os.waitpid(p, 0)[1] != 0 for p in children); print(f'{disks - failed} of {disks} disks lost nothing'); sys.exit(failed > 0)
