"""Sends requests that no program would send, to every address, and looks whether Bloodsaw stays up and says something sensible:
python3 bench/odd.py ./bloodsaw [seconds] [seed]
It changes good requests a little: other values, missing and double fields, cut and damaged bytes, huge numbers, deep lists.
In the end it reads every line back, before and after a restart, because a bad line could also do harm when it is shown."""
import gzip, http.client, json, os, random, shutil, signal, socket, struct, subprocess, sys, tempfile, threading, time, urllib.parse, zlib

bin, seconds, seed = sys.argv[1], float((sys.argv[2:] or [40])[0]), int((sys.argv[3:] or [time.time_ns() % 10 ** 6])[0])
port, KEY = int(os.environ.get('PORT', 17791)), 'key_odd'; work = tempfile.mkdtemp(prefix='odd-', dir=os.environ.get('TMP_IN')); over = threading.Event(); slow = float(os.environ.get('SLOW', 8)); lock = threading.Lock(); seen, trouble, recent = {}, [], []

deep = lambda n, a='[', b=']': a * n + '1' + b * n
NASTY = [0, -1, 1, 2 ** 31, 2 ** 53 + 1, 2 ** 63 - 1, 2 ** 63, 2 ** 64, -2 ** 63, -2 ** 63 - 1, 10 ** 30, 1e308, -1e308, 5e-324, 0.1, -0.0, True, False, None, '', ' ', '\0', '\ufffd', '\ud7ff', '𝕏🩸' * 9, 'é' * 300, 'a' * 70000, '1' * 400, '-', '*', '**', '?', '\\', '"', '\n\n', '{', '{"a":', '[1,2', '{"a":{"b":[{"c":1}]}}', 'NaN', 'Infinity',
         [], {}, [[]], [None], [1, 'a', {'b': [1, {'c': None}]}], {'': ''}, {'a.b': {'c.d': 1}, 'a': {'b.c.d': 2}}, {'message': {'message': {'message': 1}}}, 'now', 'now-1000000d', 'now-100000000w', 'now+99999999999d', 'now-0s', '9999-12-31T23:59:59Z', 'Thu, 31 Dec 9999 10:11:12 GMT', '2600-01-01', '1969-12-31T23:59:59Z', '0001-01-01T00:00:00Z',
         '99999999999.5', '9999999999999999999', '18446744073709551615', '18446744073709551616', '-9223372036854775808', '1e400', '1e-400', '0x10', '00', '-0', '1.', '.5', '1e5', '550e8400-e29b-41d4-a716-446655440000', '550e8400-e29b-41d4-a716-44665544000g', 'f' * 31 + '!', '0' * 64, '10.0.0.256', '::', '::ffff:1.2.3.4', '1:2:3:4:5:6:7:8:9', '20000w', '100000w', '0s', '-5m', '9223372036854775807ms', 'level=info msg="x', '<999>', '<', '<14>1 - - - - - -']
WORDS = ['timeout', 'service:web', '-status:error', '@http.status_code:>=500', '@a.b:[1 TO 2]', '@a:[* TO 5]', '@a:[5 TO 1]', '@a:>1e999', '(', ')', 'AND', 'OR', 'NOT', '-', '"a b"', '"', '*', '**', '?', '@', ':', '@:', 'a:', ':b', '@a:"x', 'CIDR(@ip,10.0.0.0/8)', 'CIDR(@ip,10.0.0.0/99)', 'CIDR(', 'CIDR(@ip,::/0)', 'pattern:"a * b"', 'pattern:"*"', 'pattern:x', '*:x', '*:*', '#calc:1', '\\', '\\*', 'é*', '错误', '550e8400-e29b-41d4-a716-446655440000', '16089*', '*5*', '0*', '@n:1*', '@n:1.0', '@n:<-5', '{a}', '[a TO b]', 'a' * 5000, '(' * 300 + 'a' + ')' * 300, '-' * 300 + 'a', '-(b OR ' * 49 + 'a' + ')' * 49, '-' * 99 + '16*', '(' * 40000 + 'a' + ')' * 40000, '-' * 90000 + 'a', 'NOT ' * 20000 + 'a', '@a:(' * 5000, 'status:500', 'status:>1', 'status:x*', '@n:1e6', '*:1e6', '0000007', '@ref:000*', '@a:(1 OR 2)', '@a:()', 'service:(a -b)', 'status:(error warn)']

def damage(b):
    """Cuts bytes off, doubles some or changes some."""
    b = bytearray(b)
    for _ in range(random.choice([1, 1, 2, 5])):
        if not b: break
        i = random.randrange(len(b)); k = random.randrange(5)
        if k == 0: del b[i:]
        elif k == 1: b[i] = random.randrange(256)
        elif k == 2: b[i] ^= 1 << random.randrange(8)
        elif k == 3: del b[i:i + random.randrange(1, 9)]
        else: b[i:i] = b[i:i + random.randrange(1, 40)]
    return bytes(b)
def odd(v, chance=.12):
    """The same JSON with other values here and there."""
    if random.random() < chance / 2: return random.choice(NASTY)
    if isinstance(v, dict):
        out = {}
        for k, x in v.items():
            if random.random() < chance / 3: continue
            out[random.choice(['', 'message', 'a.b', '@timestamp', k + 'x', 'é', k * 99]) if random.random() < chance / 4 else k] = odd(x, chance)
        return out
    if isinstance(v, list): return [odd(x, chance) for x in v] * (random.choice([0, 1, 1, 1, 1, 3]))
    return random.choice(NASTY) if random.random() < chance else v
def text(v): return json.dumps(v, ensure_ascii=random.random() < .5, separators=random.choice([(',', ':'), (', ', ': ')])).encode('utf8', 'surrogatepass')

doc = lambda: {'timestamp': '2026-12-31T10:11:12.5Z', 'level': 'error', 'message': 'timeout after 5ms for 10.0.0.1:80 ' + str(random.randrange(9999)), 'service': 'web', 'host': 'h1', 'http': {'status_code': 500, 'url': '/a/b?c=1', 'method': 'GET'}, 'n': random.randrange(10 ** 6), 'duration': 1.5, 'tags': ['a', 'b'], 'items': [{'id': 1}, {'id': 2, 'x': {'y': 'z'}}], 'trace_id': 'abcdef0123456789abcdef0123456789', 'network': {'client': {'ip': '10.1.2.3'}}, 'error': {'stack': 'a\n b\n c'}}
attr = lambda k, v: {'key': k, 'value': {'stringValue': v} if isinstance(v, str) else {'intValue': str(v)}}
otlp = lambda: {'resourceLogs': [{'resource': {'attributes': [attr('service.name', 'api'), attr('n', 5)]}, 'scopeLogs': [{'scope': {'name': 'lib'}, 'logRecords': [{'timeUnixNano': '1798711872000000000', 'observedTimeUnixNano': '1798711872000000000', 'severityNumber': 17, 'severityText': 'ERROR', 'body': {'stringValue': 'x'}, 'attributes': [attr('a', 'b'), {'key': 'l', 'value': {'arrayValue': {'values': [{'doubleValue': 1.5}, {'kvlistValue': {'values': [attr('q', 1)]}}]}}}], 'traceId': '5b8efff798038103d269b633813fc60c', 'spanId': 'eee19b7ec3c1b174'}]}]}]}

# Protobuf, as OpenTelemetry and Loki send it
def var(x):
    out = b''
    while True:
        out += bytes([x & 127 | (128 if x > 127 else 0)]); x >>= 7
        if not x: return out
def ld(n, b): b = b.encode() if isinstance(b, str) else b; return var(n << 3 | 2) + var(len(b)) + b
def nested(n):
    """A list in a list, or an object in an object, this deep."""
    v, wrap = ld(1, 'x'), random.choice([lambda v: ld(5, ld(1, v)), lambda v: ld(6, ld(1, ld(1, 'k') + ld(2, v)))])
    for _ in range(n): v = wrap(v)
    return v
any_number = lambda: random.choice([0, 5, 10 ** 9, 2 ** 31, 2 ** 62, 2 ** 63 - 1, 2 ** 63, 2 ** 64 - 1, 1798711872])
def record(): any = ld(1, 'hello') if random.random() < .8 else nested(random.choice([1, 50, 99, 101, 130, 4000])); return b'\x09' + struct.pack('<Q', 1798711872 * 10 ** 9) + b'\x10\x11' + ld(3, 'WARN') + ld(5, any) + ld(6, ld(1, 'k') + ld(2, ld(5, ld(1, any) + ld(1, b'\x18\x05')))) + ld(9, bytes(range(16))) + ld(10, bytes(8))
otlp_pb = lambda: ld(1, ld(1, ld(1, ld(1, 'service.name') + ld(2, ld(1, 'api')))) + ld(2, ld(1, ld(1, 'lib')) + ld(2, record()) * 3))
loki_pb = lambda: ld(1, ld(1, '{app="web", level="info"}') + ld(2, ld(1, b'\x08' + var(random.choice([1798711872, any_number()])) + b'\x10' + var(random.choice([5, any_number()]))) + ld(2, 'a line') + ld(3, ld(1, 'k') + ld(2, 'v'))) * 2)
def snappy(b): return var(len(b)) + b''.join(bytes([61 << 2]) + struct.pack('<H', len(p) - 1) + p for p in (b[i:i + 60000] for i in range(0, len(b), 60000)))

lines = lambda: b'\n'.join(random.choice([text(odd(doc())), b'2026-12-31 10:11:12 ERROR timeout ' + str(random.randrange(99)).encode(), b'10.0.0.1 - bob [31/Dec/2026:10:11:12 +0000] "GET /a HTTP/1.1" 500 12 "-" "x"', b'level=warn msg="a b" n=5 t=1.5ms', str(random.choice(NASTY)).encode('utf8', 'replace'), b'']) for _ in range(random.randrange(1, 9)))
# Very many values of one tag, or of one field.
word = lambda: ''.join(random.choices('abcdefghijklmnopqrstuvwxyz', k=random.choice([1, 2, 4, 4, 4])))
crowd = lambda: text([{'message': 'x', 'ddtags': ','.join(random.choice('xxxxy') + ':' + word() for _ in range(random.choice([2, 38, 39, 40, 41, 300])))} for _ in range(random.choice([1] * 20 + [30, 2000]))])
again = lambda: b'{"message":"x"' + b''.join(b',"a":"' + word().encode() + b'"' for _ in range(random.choice([2] * 20 + [300, 150000]))) + b'}\n' + b'plain\n'
SENDERS = [('/api/v2/logs', crowd), ('/lines', again), ('/api/v2/logs', lambda: text([{'message': json.dumps(odd(doc())) if random.random() < .5 else 'x', 'ddsource': 'nginx', 'ddtags': 'env:prod,a,b:c:d,,:', 'hostname': 'h', 'service': 's', 'status': 'info', 'timestamp': 1798711872000} for _ in range(random.randrange(1, 4))])), ('/api/v2/logs', lambda: text(odd([{'message': 'x', 'timestamp': 1798711872000, 'ddtags': 'a:b'}]))), ('/v1/logs', lambda: text(odd(otlp(), .06))), ('/v1/logs#pb', otlp_pb),
           ('/_bulk', lambda: b''.join(random.choice([b'{"create":{"_index":"x"}}\n', b'{"index":{}}\n', b'{"delete":{"_id":"1"}}\n', b'{"update":{"_id":"1"}}\n', b'{}\n', b'\n']) + (text(odd(doc())) + b'\n' if random.random() < .95 else b'') for _ in range(4))), ('/elastic/a/b/_bulk', lambda: b'{"create":{}}\n' + text(doc()) + b'\n'), ('/loki/api/v1/push', lambda: text(odd({'streams': [{'stream': {'app': 'web', 'level': 'info'}, 'values': [['1798711872000000000', 'a line'], ['1798711872000000001', '{"a":1}', {'k': 'v'}]]}]}, .08))), ('/loki/api/v1/push#pb', loki_pb),
           ('/services/collector/event', lambda: b''.join(text(odd({'time': 1798711872.5, 'host': 'h', 'source': 's', 'sourcetype': 't', 'index': 'main', 'event': random.choice(['x', doc(), {'line': doc(), 'tag': 't'}]), 'fields': {'a': 'b'}})) for _ in range(3))), ('/services/collector/raw', lines), ('/lines', lines), ('/lines?service=%00&ddtags=,,:&hostname=%F0%9F&time_field=a.b.c', lines), ('/lines?zone=%2B01:00', lines), ('/lines?zone=-14:00&time_field=level', lines), ('/lines?zone=+99:00', lines), ('/lines', lambda: b'\x1f\x8b\x08' + lines()), ('/lines?x=' + 'y' * 40000, lines)]
question = lambda: ' '.join(random.choice(WORDS) for _ in range(random.choice([0, 1, 1, 2, 3, 6])))
when = lambda: random.choice(['now', 'now-15m', 'now-1d', '1', 'now-30d', 1798711872000, *NASTY])
ASKERS = [('/api/v2/logs/events/search', lambda: {'filter': {'query': question(), 'from': when(), 'to': when()}, 'sort': random.choice(['timestamp', '-timestamp']), 'page': {'limit': random.choice([1, 25, 1000, 0, 1001]), 'cursor': random.choice(['', 'abc', '9be9ya0ryuio-16-1-0', 'zzzzzzzzzzzzzzzz-99-zzzzzzzzzzzzzzzz-zzzzzzzzzzzzzzz'])}}),
          ('/api/v2/logs/analytics/aggregate', lambda: {'filter': {'query': question(), 'from': '1', 'to': 'now+1d'}, 'compute': [{'aggregation': random.choice(['count', 'sum', 'avg', 'min', 'max', 'pc99', 'cardinality', 'x']), 'metric': random.choice(['@n', '@duration', '@http.status_code', 'service', '@items.id', '@nothing', '@a']), 'type': random.choice(['total', 'timeseries']), 'interval': random.choice(['1h', '5m', '1d', '10000d', '20000w', '1', 86400000, '365d'])}], 'group_by': [{'facet': random.choice(['service', 'status', '@n', '@tags', '@items', '@http.url', 'message', '@items.id']), 'limit': random.choice([1, 10, 10000, 0]), 'sort': {'type': random.choice(['measure', 'alphabetical']), 'aggregation': 'count', 'order': random.choice(['asc', 'desc'])}} for _ in range(random.choice([0, 1, 1, 2, 3]))]}),
          ('/api/view', lambda: {'query': question(), 'from': random.choice(['1', 'now-1d']), 'to': 'now+1d', 'lines': random.choice([0, 50, 1000, 10 ** 12]), 'step': random.choice([0, 1000, 3600000, 864000000, 10 ** 15, 9 * 10 ** 12, 1]), 'split': random.choice(['status', 'service', '@n', '']), 'facets': random.sample(['service', '@n', 'message', '@items', '@tags', 'x'], 2), 'patterns': random.random() < .5}),
          ('/mcp', lambda: {'jsonrpc': '2.0', 'id': random.choice([1, 'a', None]), 'method': random.choice(['tools/call', 'tools/list', 'initialize', 'ping', 'x', 'notifications/x']), 'params': {'name': random.choice(['what_changed', 'search_logs', 'count_logs', 'log_patterns', 'log_fields', 'alerts', 'x']), 'arguments': {'query': question(), 'from': random.choice(['now-1h', 'now-30d', '1']), 'to': when(), 'by': ['service', '@n'], 'every': random.choice(['1h', '', '10000d', '99999w']), 'calculate': random.choice(['pc95', 'sum', '']), 'field': '@n', 'limit': random.choice([1, 100, 10 ** 9])}}}),
          ('/api/alerts', lambda: {'name': 'a', 'query': question(), 'more_than': random.choice([1, 0, 2 ** 63]), 'minutes': random.choice([1, 0, 1440, 10 ** 18]), 'webhook': random.choice(['http://127.0.0.1:1/x', 'x', 'https://', 'http://[::1', 'http://127.0.0.1:99999/'])}), ('/api/alerts', lambda: random.choice([{'delete': random.randrange(50)}, {'test': 1}, {'id': 1, 'paused': True}])), ('/api/settings', lambda: {'views': [{'name': 'x', 'query': question()}], 'send_key': random.choice(['', None])})]
GETS = ['/', '/login?key=x&next=//evil', '/login?next=%0d%0aSet-Cookie:x', '/api/line?id=9be9ya0ryuio-16-1-0', '/api/line?id=-', '/api/line?id=1-0-0-18446744073709551615', '/api/line?id=1-18446744073709551615-18446744073709551615-65535', '/api/line?id=zzzzzzzzzzzzz-0-0-0', '/api/fields?from=1&to=now', '/api/fields?from=now-1000000d', '/api/v2/logs/events?filter[query]=a&page[limit]=5&filter[from]=1', '/api/v2/logs/events?page[limit]=x', '/api/v2/logs/events?filter[indexes]=main,&sort=x', '/api/v2/logs/events?filter[query]=%zz&&&=&a', '/api/v2/logs/events?query=x', '/api/status', '/api/alerts', '/_/x/../../../etc/passwd', '/_/%2e%2e/%2e%2e/etc/passwd', '/favicon.ico', '/elastic', '/elastic/_license', '/' + 'a' * 5000, '/%', '/%zz', '/api/', '/mcp', '/health', '/services/collector/health', '/?' + '&' * 3000]

def one(c):
    k = random.random(); h = {}
    if k < .55:
        path, make = random.choice(SENDERS); body = make(); pb = path.endswith('#pb'); path = path.replace('#pb', '')
        if random.random() < .25: body = damage(body)
        if pb: h['Content-Type'] = 'application/x-protobuf'; body = snappy(body) if 'loki' in path else body
        else: h['Content-Type'] = random.choice(['application/json', 'text/plain', 'application/x-ndjson'])
        z = random.random()
        if z < .15 and not (pb and 'loki' in path): body = gzip.compress(body, 1); h['Content-Encoding'] = 'gzip'
        elif z < .2: body = zlib.compress(body, 1); h['Content-Encoding'] = 'deflate'
        elif z < .24: h['Content-Encoding'] = random.choice(['gzip', 'zstd', 'snappy', 'deflate', 'br', 'x'])
        if random.random() < .03: body = damage(body)
        method = 'POST'
    elif k < .93:
        path, make = random.choice(ASKERS); q = make(); body = text(odd(q, .1) if random.random() < .4 else q); method = 'POST'; h['Authorization'] = 'Bearer ' + KEY
        if random.random() < .04: body = random.choice([damage(body), deep(5000).encode(), ('{"filter":' + deep(3000, '{"a":', '}') + '}').encode()])
    else: path, body, method = random.choice(GETS), None, random.choice(['GET', 'GET', 'GET', 'HEAD', 'DELETE', 'OPTIONS', 'PUT']); h['Authorization'] = random.choice(['Bearer ' + KEY, 'Bearer x', 'Basic !!!', 'Splunk '])
    with lock: recent.append((method, path, body)); del recent[:-60]
    t = time.time(); c.request(method, path, body, h); r = c.getresponse(); b = r.read(); took = time.time() - t; at = path.split('?')[0][:40]
    with lock:
        seen[(at, r.status)] = seen.get((at, r.status), 0) + 1
        if r.status >= 500 and r.status != 503: trouble.append((path, r.status, b[:200], (body or b'')[:300]))
        if took > slow: trouble.append((path, 'slow', round(took, 1), (body or b'')[:300]))

def sender():
    c = http.client.HTTPConnection('127.0.0.1', port, timeout=30)
    while not over.is_set():
        try: one(c)
        except (http.client.HTTPException, OSError) as e:
            c.close(); c = http.client.HTTPConnection('127.0.0.1', port, timeout=30)
            if server.poll() is not None: over.set()
def syslog():
    frames = [b'<34>1 2003-10-11T22:14:15.003Z host su 12 ID47 [x@1 a="b\\"c"] hi', b'<34>Oct 11 22:14:15 host su: hi', b'<34>Jan  1 00:00:00 h a: x', b'<34>Dec 31 23:59:60 h a[1]: x', b'<34>2026-12-31 10:11:12.123456789 h a: x', b'5 <1>a', b'99999999999 <1>a', b'<', b'<999999999999>1 x', b'<14>1 9999-12-31T23:59:59Z - - - [ x', b'\0' * 50, 'é𝕏'.encode() * 40]
    u = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    while not over.is_set():
        u.sendto(damage(random.choice(frames)), ('127.0.0.1', port + 1))
        try:
            with socket.create_connection(('127.0.0.1', port + 1), 2) as t: t.sendall(b'\n'.join(damage(random.choice(frames)) for _ in range(5)) + random.choice([b'', b'\n']))
        except OSError: pass
        time.sleep(.002)

with socket.socket() as s:
    if s.connect_ex(('127.0.0.1', port)) == 0: sys.exit(f'Something else answers on port {port}. Choose another one with PORT=')
log = open(work + '.log', 'w+')
def start():
    p = subprocess.Popen([bin, '--data', work, '--port', str(port), '--syslog', str(port + 1), '--keep', '0'], env={**os.environ, 'BLOODSAW_KEY': KEY, 'BLOODSAW_SEND_KEY': 'off'}, stdout=subprocess.DEVNULL, stderr=log)
    for _ in range(400):
        try: http.client.HTTPConnection('127.0.0.1', port, timeout=2).connect(); return p
        except OSError: time.sleep(.02)
    sys.exit('It did not start: ' + open(work + '.log').read()[-2000:])
def read_all():
    """Every line with every field, over the pages of the API."""
    c, n, after = http.client.HTTPConnection('127.0.0.1', port, timeout=60), 0, None
    while True:
        c.request('POST', '/api/v2/logs/events/search', json.dumps({'filter': {'query': '', 'from': '1', 'to': 'now+2d'}, 'page': {'limit': 1000, **({'cursor': after} if after else {})}}), {'Authorization': 'Bearer ' + KEY}); r = c.getresponse(); b = r.read().decode()
        try: d = json.loads(b)
        except ValueError as e: raise ValueError(f'an answer isn’t JSON: … {b[max(0, e.pos - 120):e.pos + 60]!r}')
        n += len(d['data']); after = d['meta'].get('page', {}).get('after')
        if not after: return n

random.seed(seed); server = start(); crew = [threading.Thread(target=sender) for _ in range(8)] + [threading.Thread(target=syslog)]; [t.start() for t in crew]
try:
    over.wait(seconds); over.set(); [t.join() for t in crew]
    alive = server.poll() is None; counts = []
    if alive:
        # Syslog is gathered for a moment before it counts.
        time.sleep(1.5)
        try: counts.append(read_all()); server.send_signal(signal.SIGTERM); code = server.wait(60); server = start(); counts.append(read_all()); alive = code == 0
        except (http.client.HTTPException, OSError, ValueError) as e: alive = False; trouble.append(('reading it all back', repr(e)[:300]))
    statuses = {}; [statuses.__setitem__(s, statuses.get(s, 0) + n) for (_, s), n in seen.items()]
    print(f'seed {seed}: {sum(seen.values()):,} odd requests, answered with {dict(sorted(statuses.items()))}. {"It is still up" if alive and server.poll() is None else "IT STOPPED"}, and has {counts} lines before and after a restart.')
    if not alive or server.poll() is not None: [print('TROUBLE', t) for t in trouble[-3:]]; log.flush(); print(open(work + '.log').read()[:400]); [print(m, p, (b or b'')[:400]) for m, p, b in recent[-12:]]; sys.exit(1)
    if len(set(counts)) != 1: print('Lines are missing after the restart'); sys.exit(1)
    for t in trouble[:12]: print('TROUBLE', t)
    if trouble: sys.exit(1)
finally: over.set(); server.kill(); server.wait(); shutil.rmtree(work, ignore_errors=True); os.remove(work + '.log')
