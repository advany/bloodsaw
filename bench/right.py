"""Asks Bloodsaw and plain Python the same questions about the same files, and compares the answers:
python3 bench/right.py ./bloodsaw [folder with hdfs.log, tb.log and bluesky.json]
Python reads the raw lines, and knows nothing of columns, blocks or patterns. Words are cut by the `regex` module, which has
Unicode's own rule for that (pip install regex). Without the folder, it only uses lines that it makes up.
Bloodsaw answers three times: with the files imported, with their lines sent over HTTP, and after a kill -9."""
import collections, concurrent.futures, datetime, ipaddress, itertools, json, math, os, random, re, shutil, signal, statistics, subprocess, sys, tempfile, time, traceback, urllib.request, uuid
import regex

bin, folder, port, KEY = sys.argv[1], (sys.argv[2:] or [None])[0], int(os.environ.get('PORT', 7751)), 'key_right'
work = tempfile.mkdtemp(prefix='right-', dir=os.environ.get('TMP_IN')); random.seed(7)

# ---------------------------------------------------------------------------------------------------------
# Lines of every kind, made up

people, places = ['Zoë', 'bob', 'Ålice', 'eve42', 'O’Brien', '李雷', 'Müller'], ['Paris', 'New York', 'Größe', 'crypt-7', 'eu-west-1']
def made_up(n):
    at = datetime.datetime(2026, 12, 30, 22, 0, tzinfo=datetime.timezone.utc)
    for i in range(n):
        at += datetime.timedelta(milliseconds=random.choice([0, 0, 1, 7, 130])); iso = at.strftime('%Y-%m-%dT%H:%M:%S.') + f'{at.microsecond // 1000:03d}Z'; k = i % 12
        if k < 5:
            d = {'timestamp': iso, 'level': random.choice(['info', 'info', 'INFO', 'warning', 'error', 'debug']), 'msg': random.choice([f'user {random.choice(people)} came from {random.choice(places)}', f'timeout after {random.randrange(90)}ms', 'connection refused', f'Order #{i} is paid']), 'n': i,
                 'http': {'status_code': random.choice([200, 200, 201, 404, 500, 503]), 'method': random.choice(['GET', 'POST']), 'url': f'/api/v{random.randrange(3)}/things/{random.randrange(4000)}'}, 'duration': random.choice([random.randrange(5000), round(random.random() * 100, 3), -random.randrange(50)]), 'usr': {'id': f'u-{random.randrange(9000)}'}}
            if k == 0: d['status'] = random.choice(['shipped', 'Paid', 'error', 'WARN', 200, 3]); d['ref'] = random.choice([f'{random.randrange(3000):08d}', str(random.getrandbits(90)), f'{i:010d}', str(uuid.UUID(int=i * 7 ** 40 % 2 ** 128)).upper()])
            if k == 1: d['tags'] = random.sample(['red', 'Blue', 'green', 'x y', 'Größe', 'a/b', 'q"t\n\\z', '😀 up', 'caf\u00e9', 'up\ndown', '\t7654321', '00012', 'E621E1F8-C36C-495A-93FC-0C247A3E6E5F'], random.randrange(4)); d['ok'] = random.random() < .5
            if k == 2: d['ids'] = [random.randrange(random.choice([9, 10 ** 7])) for _ in range(random.randrange(4))]; d['items'] = [{'id': random.randrange(30), 'name': random.choice(['a', 'b'])} for _ in range(random.randrange(4))]; d['nothing'] = None
            if k == 3: d['service'] = random.choice(['web', 'Api', 'worker-1']); d['host'] = f'h{random.randrange(5)}'; d['trace_id'] = f'{random.getrandbits(128):032x}'; d['request'] = str(uuid.UUID(int=random.getrandbits(128), version=4))
            if k == 4: d['network'] = {'client': {'ip': random.choice([f'10.{random.randrange(4)}.{random.randrange(256)}.{random.randrange(256)}', f'2001:db8::{random.randrange(65536):x}'])}}; d['error'] = {'kind': 'E' + str(random.randrange(5)), 'message': random.choice(['disk full', 'Access denied for user 7'])}
            if k == 4: d['amount'] = random.choice(['@1e6@', '@2.50E+3@', '@1000000@', '@-0.0@', '@12345678901234567890.123@'])
            text = json.dumps(d, ensure_ascii=random.random() < .5, separators=random.choice([(',', ':'), (', ', ': ')])); yield re.sub('"@(.*?)@"', r'\1', text.replace('/', '\\/') if random.random() < .1 else text)
        elif k < 8: yield f'{iso} {random.choice(["INFO", "WARN", "ERROR", "DEBUG"])} [main] request {uuid.UUID(int=random.getrandbits(128), version=4)} from {random.choice(people)} took {random.randrange(4000) / random.choice([1, 10, 100])}ms n={i} 🩸'
        elif k == 8: yield f'{iso} error: can’t open /var/lib/x-{random.randrange(9)}.db (error {random.randrange(30)}) n={i}'
        elif k == 9: yield f'level={random.choice(["info", "warn", "error"])} msg="payment of {random.randrange(900)} EUR" order={random.randrange(10 ** 7)} took={random.randrange(99)}ms n={i}'
        elif k == 10: yield f'10.0.{random.randrange(4)}.{random.randrange(256)} - {random.choice(["-", "bob"])} [{at.strftime("%d/%b/%Y:%H:%M:%S")} +0000] "{random.choice(["GET", "POST"])} /p/{random.randrange(500)}?a=b HTTP/1.1" {random.choice([200, 200, 304, 404, 500])} {random.randrange(1, 9000)} "-" "Mozilla/5.0 (X11; n={i})"'
        else: yield random.choice([f'wörter und mehr {i}', f'错误 {i} 次', f'a-b_c.d:e f,g;h 1,234;5 {i}', f'"quoted" \\ back\\slash {i}', f'v1.2.3 of core.42 at 10.0.0.1:8080 n={i}', 'just words', f'long {"word " * random.randrange(60)}{i}'])

# ---------------------------------------------------------------------------------------------------------
# What a line is, in plain Python

LEVELS = dict(INFO='info', ERROR='error', WARN='warn', WARNING='warn', DEBUG='debug', FATAL='emergency', TRACE='debug', NOTICE='notice', CRITICAL='critical', CRIT='critical', ERR='error', SEVERE='error', ALERT='alert', EMERG='emergency', EMERGENCY='emergency', PANIC='emergency', VERBOSE='debug', INFORMATION='info', FAILURE='error', WRN='warn', INF='info', DBG='debug')
WORD = re.compile(rb"(?<![0-9_./\-A-Za-z])([A-Za-z]{3,11})(?![0-9_./\-'A-Za-z])")
def level_in(text):
    head = text.encode()[:160]
    if re.match(rb'[IWEF][01]\d\d\d \d\d:', head) and len(head) > 20: return {b'I': 'info', b'W': 'warn', b'E': 'error', b'F': 'emergency'}[head[:1]]
    for m in WORD.finditer(head):
        w, a, z = m[1].decode(), head[m.start() - 1:m.start()], head[m.end():m.end() + 1]
        marked = (z == b':' or z == b']' and a == b'[' or z == b'>' and a == b'<' or z == b'|') and (m.start() == 0 or a in (b'[', b'<', b'|', b' '))
        if (w.isupper() or marked) and w.upper() in LEVELS: return LEVELS[w.upper()]
UTC = datetime.timezone.utc; months = {m: i + 1 for i, m in enumerate('Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec'.split())}
def nano(y, mo, d, h, mi, s, frac=''): return int(datetime.datetime(y, mo, d, h, mi, s, tzinfo=UTC).timestamp()) * 10 ** 9 + int((frac + '0' * 9)[:9])
def time_in(text):
    if m := re.match(r'(\d{4})-(\d\d)-(\d\d)T(\d\d):(\d\d):(\d\d)(?:\.(\d+))?Z', text): return nano(*map(int, m.groups()[:6]), m[7] or '')
    if m := re.match(r'(\d\d)(\d\d)(\d\d) (\d\d)(\d\d)(\d\d) ', text): return nano(2000 + int(m[1]), *map(int, m.groups()[1:]))
    if m := re.match(r'(?:\S+ )?(1\d{9}) ', text): return int(m[1]) * 10 ** 9
def words(text): return [w for w in regex.split(r'(?w)\b', text) if regex.search(r'[\w]', w)]

class Line:
    def __init__(self, raw, file, last):
        self.f, self.ts, status = {}, None, None; f = self.f
        try: d = json.loads(raw) if raw.lstrip().startswith('{') else None
        except ValueError: d = None
        if d is not None:
            def go(o, path):
                nonlocal status
                for k, v in o.items():
                    p = path + k
                    if v is None: continue
                    if isinstance(v, dict): go(v, p + '.'); continue
                    if p == '@timestamp' or p == '@time_us': self.ts = time_in(v) if isinstance(v, str) else v * 1000
                    if p == '@timestamp': continue
                    if p == '@msg': f['message'] = v; continue
                    if p in ('@service', '@host', '@trace_id'): f[p[1:]] = v; continue
                    if p == '@level': status = {'info': 'info', 'warning': 'warn', 'error': 'error', 'debug': 'debug'}[v.lower()]
                    if p == '@status' and isinstance(v, str) and v.lower() == status: continue # It says the same as the level. If not, it stays.
                    f[p] = v
            go(d, '@')
        else:
            f['message'] = raw; self.ts = time_in(raw)
            if m := re.match(r'(\S+) - (\S+) \[(\d\d)/(\w{3})/(\d{4}):(\d\d):(\d\d):(\d\d) \+0000\] "(\S+) (\S+) HTTP/(\S+)" (\d{3}) (\d+) "-" "(.*)"$', raw):
                self.ts = nano(int(m[5]), months[m[4]], int(m[3]), int(m[6]), int(m[7]), int(m[8]))
                if last is not None and 0 <= last - self.ts < 10 ** 9: self.ts = last # It only says the second. Its place in the file says more.
                f.update({'@network.client.ip': m[1], '@http.method': m[9], '@http.url': m[10], '@http.version': m[11], '@http.status_code': int(m[12]), '@network.bytes_written': int(m[13]), '@http.useragent': m[14]})
                if m[2] != '-': f['@http.auth'] = m[2]
                status = 'error' if m[12][0] == '5' else 'warn' if m[12][0] == '4' else 'info'
            elif re.match(r'level=\S+ msg="', raw):
                for k, q, v in re.findall(r'(\w+)=(?:"([^"]*)"|(\S+))', raw): f['@' + k] = q or (int(v) if v.isdigit() else v)
                status = LEVELS[f['@level'].upper()]
                # The message of logfmt stays the whole line.
        f['status'] = status or (level_in(f.get('message', '')) if d is None else None) or 'info'; f['filename'] = file
        self.timed = self.ts is not None and self.ts != last
        if self.ts is None: self.ts = last
        self.main, self.all = [[w.lower() for w in words(f[k])] for k in ('message', '@title', '@error.message', '@error.stack') if k in f], None
    def everywhere(self):
        def inner(v):
            if isinstance(v, (list, dict)):
                for x in v.values() if isinstance(v, dict) else v: yield from inner(x)
            elif v is not None: yield v
        if self.all is None: self.all = [[w.lower() for w in words(x if isinstance(x, str) else json.dumps(x))] for x in inner(self.f)]
        return self.all
def flat(v):
    if isinstance(v, list):
        for x in v: yield from flat(x)
    elif isinstance(v, dict): pass
    else: yield v

files = {}
def write(name, lines): files[name] = lines = list(lines); open(f'{work}/{name}', 'w').write('\n'.join(lines) + '\n')
write('made.log', made_up(60_000))
for name, most in (('hdfs.log', 60_000), ('tb.log', 40_000), ('bluesky.json', 40_000)):
    if folder and os.path.exists(f'{folder}/{name}'):
        with open(f'{folder}/{name}', encoding='utf8', errors='replace', newline='\n') as f: write(name, [f.readline().rstrip('\r\n') for _ in range(most)])
lines, t0 = [], time.time()
for name, raw in files.items():
    batch, last = [], None
    for r in raw: l = Line(r, name, last); l.raw = r; last = l.ts; batch.append(l)
    first = next(l.ts for l in batch if l.ts is not None)
    for l in batch: l.ts = first if l.ts is None else l.ts
    lines += batch
order = sorted(range(len(lines)), key=lambda i: (lines[i].ts, i), reverse=True)

# ---------------------------------------------------------------------------------------------------------
# Questions, each with what it means in Python

def follow(lists, seq): return any(seq[0] in ws and any(tuple(ws[i:i + len(seq)]) == seq for i in range(len(ws) - len(seq) + 1)) for ws in lists)
W = lambda *seq: lambda l: follow(l.main, seq)
Any = lambda *seq: lambda l: follow(l.everywhere(), seq)
def R(pattern):
    p, seen = re.compile(pattern, re.S), {}
    def test(l):
        for ws in l.main:
            for w in ws:
                if w not in seen: seen[w] = bool(p.fullmatch(w))
                if seen[w]: return True
        return False
    return test
def Far(*parts):
    """Words with any others between them, or none: a**b."""
    p = re.compile('(?:^|\0)' + '.*'.join(map(re.escape, parts)) + '(?:\0|$)', re.S); return lambda l: any(p.search('\0'.join(ws)) for ws in l.main)
def number(x):
    if isinstance(x, bool): return None
    try: return float(x)
    except ValueError: return None
def deep(l, key):
    """The values of a field, also those in lists and in objects in lists."""
    if key in l.f: yield from flat(l.f[key])
    parts = key.split('.')
    for i in range(1, len(parts)):
        v = l.f.get('.'.join(parts[:i]))
        if isinstance(v, list):
            def go(o, rest):
                if isinstance(o, list):
                    for x in o: yield from go(x, rest)
                elif isinstance(o, dict):
                    if rest and rest[0] in o: yield from go(o[rest[0]], rest[1:])
                elif not rest and o is not None: yield o
            yield from go(v, parts[i:])
say = lambda x: x if isinstance(x, str) else json.dumps(x)
F = lambda key, want: lambda l: any(say(x) == want or not isinstance(x, (str, bool)) and number(want) is not None and x == number(want) for x in deep(l, key))
Low = lambda key, want: lambda l: any(say(x).lower() == want for x in deep(l, key))
G = lambda key, pattern, flags=0: (lambda p: lambda l: any(p.fullmatch(say(x)) for x in deep(l, key)))(re.compile(pattern, re.S | flags))
N = lambda key, good: lambda l: any((n := number(x)) is not None and good(n) for x in deep(l, key))
Has = lambda key: lambda l: key in l.f or any(True for _ in deep(l, key))
And, Or, Not = lambda *c: lambda l: all(x(l) for x in c), lambda *c: lambda l: any(x(l) for x in c), lambda c: lambda l: not c(l)
def inside(key, *nets):
    nets = [ipaddress.ip_network(n) for n in nets]
    def test(l):
        for x in deep(l, key):
            try: ip = ipaddress.ip_address(x)
            except ValueError: continue
            if any(ip.version == n.version and ip in n for n in nets): return True
        return False
    return test
some = lambda key: next(l.f[key] for l in lines if key in l.f); trace, request = some('trace_id'), some('@request'); block = re.search(r'blk_-?(\d+)', files.get('hdfs.log', ['blk_123456789'])[0])[1]
questions = [
    ('', lambda l: True), ('timeout', W('timeout')), ('TIMEOUT after', And(W('timeout'), W('after'))), ('"timeout after"', W('timeout', 'after')), ('"connection refused"', W('connection', 'refused')), ('connection-refused', W('connection', 'refused')), ('"refused connection"', W('refused', 'connection')),
    ('user', W('user')), ('user*', R('user.*')), ('*out', R('.*out')), ('*ime*', R('.*ime.*')), ('t*t', R('t.*t')), ('t?meout', Or(R('t.meout'), W('t', 'meout'))), ('connection?refused', Or(R('connection.refused'), W('connection', 'refused'))), ('core?42', Or(R('core.42'), W('core', '42'))), ('use?', Or(R('use.'), W('use'))), ('-use?', Not(Or(R('use.'), W('use')))), ('zoë', W('zoë')), ('größe', W('größe')), ('o’brien', W('o’brien')), ('错误', W('错', '误')), ('李雷 -paris', And(W('李', '雷'), Not(W('paris')))),
    ('404', W('404')), ('10.0.0.1', W('10.0.0.1')), ('8080', W('8080')), ('"10.0.0.1 8080"', W('10.0.0.1', '8080')), ('1,234', W('1,234')), ('core.42', W('core', '42')), ('v1.2.3', W('v1.2.3')), ('disk full', And(W('disk'), W('full'))), ('"access denied" OR "disk full"', Or(W('access', 'denied'), W('disk', 'full'))),
    (request, W(*words(request))), (request[-12:], W(request[-12:])), (request[9:13], W(request[9:13])), (f'@request:{request}', F('@request', request)), (f'trace_id:{trace}', F('trace_id', trace)), (f'trace_id:{trace[:8]}*', G('trace_id', trace[:8] + '.*')), ('trace_id:*', Has('trace_id')),
    ('status:error', F('status', 'error')), ('status:(error OR warn) -timeout', And(Or(F('status', 'error'), F('status', 'warn')), Not(W('timeout')))), ('-status:info', Not(F('status', 'info'))), ('service:web', F('service', 'web')), ('service:api', Low('service', 'api')), ('service:w*', G('service', 'w.*', re.I)), ('-service:*', Not(Has('service'))), ('host:h3', F('host', 'h3')),
    ('@http.status_code:500', F('@http.status_code', '500')), ('@http.status_code:>=500', N('@http.status_code', lambda n: n >= 500)), ('@http.status_code:[400 TO 499]', N('@http.status_code', lambda n: 400 <= n <= 499)), ('@http.method:GET @http.status_code:<300', And(F('@http.method', 'GET'), N('@http.status_code', lambda n: n < 300))), ('@http.method:get', F('@http.method', 'get')),
    ('@http.url:/api/v1/*', G('@http.url', '/api/v1/.*')), ('@http.url:"/api/v1/things/77"', F('@http.url', '/api/v1/things/77')), ('@http.url:*/77', G('@http.url', '.*/77')), ('@http.url:/api/v?/things/7??', G('@http.url', '/api/v./things/7..')), ('-@http.status_code:*', Not(Has('@http.status_code'))),
    ('@duration:<0', N('@duration', lambda n: n < 0)), ('@duration:>4990', N('@duration', lambda n: n > 4990)), ('@duration:[10 TO 11.5]', N('@duration', lambda n: 10 <= n <= 11.5)), ('@duration:17', F('@duration', '17')), ('@duration:17.0', F('@duration', '17.0')), ('@usr.id:u-77', F('@usr.id', 'u-77')), ('@usr.id:U-77', F('@usr.id', 'U-77')), ('@usr.id:(u-77 OR u-78)', Or(F('@usr.id', 'u-77'), F('@usr.id', 'u-78'))),
    ('@tags:red', F('@tags', 'red')), ('@tags:blue', F('@tags', 'blue')), ('@tags:"x y"', F('@tags', 'x y')), ('@tags:(red green)', And(F('@tags', 'red'), F('@tags', 'green'))), ('@items.id:7', F('@items.id', '7')), ('@items.id:>27', N('@items.id', lambda n: n > 27)), ('@items.name:a', F('@items.name', 'a')), ('@ok:true', F('@ok', 'true')), ('@nothing:*', Has('@nothing')),
    ('@tags:Größe', F('@tags', 'Größe')), ('@tags:größe', F('@tags', 'größe')), ('*:größe', Any('größe')), ('@tags:"a/b"', F('@tags', 'a/b')), ('@tags:*/b', G('@tags', '.*/b')), ('@tags:"😀 up"', F('@tags', '😀 up')), ('@tags:caf?', G('@tags', 'caf.')), ('*:café', Any('café')), ('@tags:00012', F('@tags', '00012')), ('@tags:12', F('@tags', '12')), ('*:e621e1f8', Any('e621e1f8')), ('*:E621E1F8', Any('e621e1f8')), ('*:z', Any('z')), ('*:down', Any('down')), ('*:ndown', Any('ndown')), ('@tags:"up\ndown"', F('@tags', 'up\ndown')), ('*:7654321', Any('7654321')), ('*:"up down"', Any('up', 'down')), ('*:"red green"', Any('red', 'green')), ('*:name', Any('name')), ('*:"a a"', Any('a', 'a')),
    (f'@ids:{(one := next(x for l in lines for x in l.f.get("@ids", []) if x > 10 ** 6))}', F('@ids', str(one))), (f'*:{one}', Any(str(one))), ('@ids:>9999000', N('@ids', lambda n: n > 9999000)), ('@ids:3', F('@ids', '3')), ('*:3', Any('3')), ('*:"3 4"', Any('3', '4')),
    ('@status:shipped', F('@status', 'shipped')), ('@status:warn', F('@status', 'warn')), ('@status:WARN', F('@status', 'WARN')), ('@status:200', F('@status', '200')), ('@status:error', F('@status', 'error')), ('-@status:*', Not(Has('@status'))), (f'@ref:{(ref := some("@ref"))}', F('@ref', ref)), ('@ref:00000007', F('@ref', '00000007')), ('@ref:7', F('@ref', '7')), ('@ref:0000000*', G('@ref', '0000000.*')), ('@ref:<100', N('@ref', lambda n: n < 100)), ('*:00000007', Any('00000007')),
    ('@amount:1000000', F('@amount', '1000000')), ('@amount:1e6', F('@amount', '1e6')), ('@amount:2500', F('@amount', '2500')), ('@amount:>999999', N('@amount', lambda n: n > 999999)), ('@amount:0', F('@amount', '0')),
    ('CIDR(@network.client.ip,10.1.0.0/16)', inside('@network.client.ip', '10.1.0.0/16')), ('CIDR(@network.client.ip,10.0.0.0/22,2001:db8::/112)', inside('@network.client.ip', '10.0.0.0/22', '2001:db8::/112')), ('*:red', Any('red')), ('*:denied', Any('denied')), ('*:"things 77"', Any('things', '77')), ('*:nothing', Any('nothing')),
    ('*:"cat"', Any('cat')), ('filename:made.log', F('filename', 'made.log')), ('"payment of" -level', And(W('payment', 'of'), Not(W('level')))), ('@order:>9990000', N('@order', lambda n: n > 9990000)), (f'blk_ {block}', And(W('blk_'), W(block))), ('exception', W('exception')), ('time**after', Far('time', 'after')), ('conn**us**by**1', Far('conn', 'us', 'by', '1')), ('re**i**l**0', Far('re', 'i', 'l', '0')), ('terminating status:info', And(W('terminating'), F('status', 'info'))),
    ('"received exception"', W('received', 'exception')), ('50010', W('50010')), ('*addStoredBlock', R('.*addstoredblock')), ('snmpd', W('snmpd')), ('"got trap"', W('got', 'trap')), ('kernel -acpi', And(W('kernel'), Not(W('acpi')))), ('@commit.operation:create', F('@commit.operation', 'create')), ('@commit.collection:app.bsky.feed.post @commit.record.langs:en', And(F('@commit.collection', 'app.bsky.feed.post'), F('@commit.record.langs', 'en'))),
    ('@commit.record.langs:(en OR ja) -@commit.record.reply.root.uri:*', And(Or(F('@commit.record.langs', 'en'), F('@commit.record.langs', 'ja')), Not(Has('@commit.record.reply.root.uri')))), ('@did:did:plc:a*', G('@did', 'did:plc:a.*')), ('@kind:identity', F('@kind', 'identity')), ('*:cat OR *:dog', Or(Any('cat'), Any('dog'))),
]

fits = {q: [i for i in order if good(lines[i])] for q, good in questions}; fits['method GET'] = [i for i in order if lines[i].f.get('@http.method') == 'GET']; took = time.time() - t0

# ---------------------------------------------------------------------------------------------------------
# Asking

headers = {'Authorization': 'Bearer ' + KEY}
def post(path, body): return json.load(urllib.request.urlopen(urllib.request.Request(f'http://127.0.0.1:{port}{path}', body, headers)))
def ask(path, body): return post(path, json.dumps(body).encode())
ALL = {'from': '1', 'to': 'now+1d'}
def groups(q, by, compute=({'aggregation': 'count'},)): return ask('/api/v2/logs/analytics/aggregate', {'filter': {'query': q, **ALL}, 'compute': list(compute), 'group_by': [{'facet': b, 'limit': 10000} for b in by]})['data']['buckets']
def mark(e):
    """What tells lines apart: their number, their text or their id. With the time, to the millisecond."""
    a = e['attributes']; d = a['attributes']; return a['timestamp'][:23], d.get('n') if 'n' in d else a['message'] if 'message' in a else (d.get('did'), d.get('time_us'))
iso = lambda t: datetime.datetime.fromtimestamp(t // 10 ** 9, UTC).strftime('%Y-%m-%dT%H:%M:%S') + f'.{t % 10 ** 9:09d}Z'
def mark_of(l): return iso(l.ts)[:23], l.f['@n'] if '@n' in l.f else l.f['message'] if 'message' in l.f else (l.f.get('@did'), l.f.get('@time_us'))

wrong, asked, way, server = [], 0, '', None
def check(what, got, want):
    global asked; asked += 1
    if got == want: return
    wrong.append(what); at = ''
    if isinstance(got, list): n = next((i for i, (a, b) in enumerate(zip(got, want)) if a != b), min(len(got), len(want))); at, got, want = f' at {n} of {len(want)}', got[n:n + 2], want[n:n + 2]
    print(f'WRONG {way} {what}{at}: {str(got)[:300]} and Python says {str(want)[:300]}', flush=True)
def check_lines(what, got, want, all_of_last):
    """Imported lines keep their place in the file. Of lines that were sent, those of the same millisecond can come in any order."""
    if way != 'imported':
        if want and len(got) == len(want): got = [x for x in got if x[0] != want[-1][0]] + [x for x in got if x[0] == want[-1][0] and x not in all_of_last]; want = [x for x in want if x[0] != want[-1][0]]
        place = lambda xs: [x for _, same in itertools.groupby(xs, lambda x: x[0]) for x in sorted(same, key=str)]; got, want = place(got), place(want)
    check(what, got, want)
def total(q, **more): b = ask('/api/v2/logs/analytics/aggregate', {'filter': {'query': q, **ALL, **more}})['data']['buckets']; return b[0]['computes']['c0'] if b else 0

def start(*options):
    global server
    said, t = work + '/said-' + way.split()[0], time.time()
    server = subprocess.Popen([bin, *options, '--data', work + '/' + way.split()[0], '--port', str(port), '--keep', '0'], env={**os.environ, 'BLOODSAW_KEY': KEY, 'BLOODSAW_SEND_KEY': 'off'}, stdout=subprocess.DEVNULL, stderr=open(said, 'w'))
    while time.time() - t < 60:
        try: urllib.request.urlopen(f'http://127.0.0.1:{port}/health'); break
        except OSError:
            if server.poll() is not None: break
            time.sleep(.05)
    if time.time() - t > 5 or server.poll() is not None: print(f'The server {"ended with " + str(server.poll()) if server.poll() is not None else "needed " + str(round(time.time() - t)) + " seconds to start"} ({way}): {open(said).read()[-900:]}', flush=True)

def read_all():
    """Every line with every field, as `bloodsaw find` writes them, next to what Python makes of the raw line."""
    same = lambda v: {k: same(x) for k, x in v.items()} if isinstance(v, dict) else [same(x) for x in v] if isinstance(v, list) else int(v) if isinstance(v, float) and v.is_integer() else v # 1e3 is 1000.
    plain = lambda v: json.dumps(same(v), sort_keys=True, ensure_ascii=False) if not isinstance(v, str) else v
    out = subprocess.run([bin, 'find', '', '--from', 'all', '--to', 'now+1d', '--lines', '10000000', '--json', '--data', work + '/' + way.split()[0]], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, check=True).stdout.decode().splitlines()
    got = [(o['ts'][:23], sorted((k, plain(v)) for k, v in o['fields'])) for o in map(json.loads, out)]
    want = [(iso(lines[i].ts)[:23], sorted((k, plain(v)) for k, v in lines[i].f.items())) for i in reversed(order)]
    if way != 'imported': got.sort(); want.sort()
    check('every field of every line', got, want)

exact = lambda xs, p: (lambda s, at: s[int(at)] + (s[min(int(at) + 1, len(s) - 1)] - s[int(at)]) * (at - int(at)))(sorted(xs), p * (len(xs) - 1))
def ask_all():
    for q, _ in questions:
        hits = fits[q]; check(f'the number of lines for {q!r}', total(q), len(hits)); want = [mark_of(lines[i]) for i in hits[:40]]
        check_lines(f'the newest lines for {q!r}', [mark(e) for e in ask('/api/v2/logs/events/search', {'filter': {'query': q, **ALL}, 'page': {'limit': 40}})['data']], want, [m for i in hits if (m := mark_of(lines[i]))[0] == want[-1][0]] if want else [])
    # Page after page, to the end, in both directions.
    for sort, step in (('-timestamp', 1), ('timestamp', -1)):
        out, after = [], None
        while True:
            r = ask('/api/v2/logs/events/search', {'filter': {'query': 'status:error', **ALL}, 'sort': sort, 'page': {'limit': 700, **({'cursor': after} if after else {})}}); out += [mark(e) for e in r['data']]; after = r['meta'].get('page', {}).get('after')
            if not after: break
        want = [mark_of(lines[i]) for i in fits['status:error'][::step]]; check_lines(f'all pages, sorted by {sort}', out, want, [m for m in want if m[0] == want[-1][0]])
    # Groups, steps of time, and what can be worked out.
    for q, by in (('', ['status']), ('', ['service']), ('status:error', ['@http.status_code']), ('', ['@http.method', 'status']), ('', ['@tags']), ('', ['@usr.id']), ('user', ['host', '@level']), ('', ['@commit.collection']), ('', ['@commit.record.langs']), ('', ['filename', 'status'])):
        want = collections.Counter()
        for i in fits[q]:
            sets = [list(dict.fromkeys(say(x) for x in flat(lines[i].f[b]))) if b in lines[i].f else [] for b in by]
            for combo in itertools.product(*sets): want[combo] += 1
        check(f'{q!r} by {by}', {tuple(say(b['by'][k]) for k in by): b['computes']['c0'] for b in groups(q, by)}, dict(want))
    for q, where, field in (('', '', '@duration'), ('status:error', 'status:error', '@duration'), ('@http.method:GET', 'method GET', '@http.status_code'), ('', '', '@network.bytes_written')):
        texts = [x for i in fits[where] for x in deep(lines[i], field)]; xs = [n for x in texts if (n := number(x)) is not None]
        want = dict(sum=math.fsum(xs), avg=statistics.fmean(xs), min=min(xs), max=max(xs), median=exact(xs, .5), pc75=exact(xs, .75), pc99=exact(xs, .99), cardinality=len({say(x) for x in texts}))
        got = groups(q, [], [{'aggregation': k, 'metric': field} for k in want])[0]['computes']
        for n, k in enumerate(want): check(f'{k} of {field} for {q!r}', math.isclose(got[f'c{n}'], want[k], rel_tol=1e-9, abs_tol=1e-6) or (got[f'c{n}'], want[k]), True)
    for q, step in (('', '1m'), ('status:error', '5s'), ('user', '1h'), ('exception', '1d')):
        ns = {'s': 1, 'm': 60, 'h': 3600, 'd': 86400}[step[-1]] * int(step[:-1]) * 10 ** 9; want = collections.Counter(lines[i].ts // ns for i in fits[q])
        got = ask('/api/v2/logs/analytics/aggregate', {'filter': {'query': q, **ALL}, 'compute': [{'aggregation': 'count', 'type': 'timeseries', 'interval': step}]})['data']['buckets']
        check(f'{q!r} every {step}', {int(datetime.datetime.strptime(x['time'][:19], '%Y-%m-%dT%H:%M:%S').replace(tzinfo=UTC).timestamp()) * 10 ** 9 // ns: x['value'] for x in (got[0]['computes']['c0'] if got else [])}, dict(want))
    # A part of the time, to the nanosecond.
    for a, z in ((1000, 90), (len(order) - 5, 40_000), (30_000, 29_999)):
        lo, hi = lines[order[a]].ts, lines[order[z]].ts; check(f'lines between {iso(lo)} and {iso(hi)}', total('', **{'from': iso(lo), 'to': iso(hi)}), sum(lo <= l.ts <= hi for l in lines))
    # Every line has one pattern, and the search of a pattern finds its lines.
    v = ask('/api/view', {'query': '', **ALL, 'patterns': True})
    if v['different'] <= 200: check('lines in patterns, together', sum(p['count'] for p in v['patterns']) + v['silent'], len(lines))
    for p in v['patterns'][:40]: check(f'the search {p["search"][:60]}', ask('/api/view', {'query': p['search'], **ALL})['total'] >= p['count'], True)

def imported():
    global way; way = 'imported'
    for n in files: subprocess.run([bin, 'import', f'{work}/{n}', *(['--time-field', 'time_us'] if n == 'bluesky.json' else []), '--data', work + '/imported'], check=True, stderr=subprocess.DEVNULL)
    read_all(); start(); ask_all(); server.send_signal(signal.SIGTERM); server.wait()
def sent():
    global way; way = 'sent'; start(); parts, at = [], 0
    for n, raw in files.items():
        # A line without a time takes that of the line before it, so every part starts with one that has a time.
        i = 0
        while i < len(raw):
            z = min(i + random.choice([1, 10, 300, 2000]), len(raw))
            while z < len(raw) and not lines[at + z].timed: z += 1
            parts.append((f'/lines?file={n}' + ('&time_field=time_us' if n == 'bluesky.json' else ''), '\n'.join(raw[i:z]).encode())); i = z
        at += len(raw)
    with concurrent.futures.ThreadPoolExecutor(8) as crew: list(crew.map(lambda p: post(*p), parts))
    ask_all()
    read_all(); server.kill(); server.wait(); way = 'sent and killed'; start(); ask_all(); server.send_signal(signal.SIGTERM); server.wait(); read_all()

# Both ways at the same time, the first one in a process of its own.
child = os.fork(); port += not child
try: (sent if child else imported)(); done = True
except BaseException: done = False; traceback.print_exc()
finally:
    if server: server.kill(); server.wait()
if not child: json.dump([asked, len(wrong)], open(work + '/imported.json', 'w')); sys.stdout.flush(); os._exit(not done)
done = not os.waitpid(child, 0)[1] and done; a, w = json.load(open(work + '/imported.json')); shutil.rmtree(work)
print(f'{len(lines):,} lines, {asked + a} questions, {len(wrong) + w} wrong. Python needed {took:.0f} s for its answers.' + ('' if done else ' IT STOPPED HALFWAY.'))
sys.exit(not done or len(wrong) + w > 0)
