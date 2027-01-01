"""Sends the same lines to Bloodsaw, VictoriaLogs, Elasticsearch and Loki, and asks them the same questions:

python3 bench/rivals.py prepare hdfs FILE WORK [most lines]    cut a file into requests. Also: spark, thunderbird, bluesky
python3 bench/rivals.py run SYSTEM hdfs WORK PROGRAM           bloodsaw, victorialogs, elasticsearch or loki
python3 bench/rivals.py table hdfs WORK                        put the results side by side

Every system gets the format that it likes best, from eight connections, with 5,000 lines in a request. Bloodsaw and
VictoriaLogs get exactly the same bytes."""
import concurrent.futures, datetime, glob, gzip, http.client, json, multiprocessing, os, re, shutil, signal, statistics, subprocess, sys, tarfile, threading, time, urllib.parse, urllib.request

CONNECTIONS, BATCH = 8, 5000
BLOCK, IP = '-1608999687919862906', '10.251.43.21'

# ---------------------------------------------------------------------------------------------------------
# The lines

def hdfs(line):
    # 081109 203518 143 INFO dfs.DataNode$DataXceiver: Receiving block blk_-1608999687919862906 src: ...
    p = line.split(' ', 5)
    return {'@timestamp': f'20{p[0][:2]}-{p[0][2:4]}-{p[0][4:6]}T{p[1][:2]}:{p[1][2:4]}:{p[1][4:6]}Z', 'service': 'hdfs', 'level': p[3], 'logger': p[4].rstrip(':'), 'message': line}
def spark(line):
    # 17/06/09 20:10:40 INFO executor.CoarseGrainedExecutorBackend: Registered signal handlers
    m = re.match(r'(\d\d)/(\d\d)/(\d\d) (\d\d:\d\d:\d\d) (\w+) ([^ :]+):', line)
    if m: spark.last = f'20{m[1]}-{m[2]}-{m[3]}T{m[4]}Z', m[5], m[6]
    return {'@timestamp': spark.last[0], 'service': 'spark', 'level': spark.last[1], 'logger': spark.last[2], 'message': line}
spark.last = '2017-06-09T00:00:00Z', 'INFO', 'none'
def thunderbird(line):
    # - 1131566461 2005.11.09 dn228 Nov 9 12:01:01 dn228/dn228 crond(pam_unix)[2915]: session closed for user root
    p = line.split(' ', 8); t = datetime.datetime.fromtimestamp(int(p[1]), datetime.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')
    return {'@timestamp': t, 'service': 'thunderbird', 'level': 'INFO' if p[0] == '-' else 'ALERT', 'logger': re.split(r'[\[:(]', p[8] if len(p) > 8 else '-', 1)[0][:40], 'host': p[3], 'message': line}

def lines_of(path):
    if path.endswith(('.tar.gz', '.tgz')):
        with tarfile.open(path, 'r|gz') as t:
            for m in t:
                if m.isfile() and m.name.endswith('.log'): yield from (l.decode('utf8', 'replace').rstrip('\r\n') for l in t.extractfile(m))
    elif os.path.isdir(path):
        for f in sorted(glob.glob(path + '/**/*.log', recursive=True)): yield from (l.rstrip('\r\n') for l in open(f, encoding='utf8', errors='replace', newline='\n'))
    else:
        for f in path.split(','): yield from (l.rstrip('\r\n') for l in (gzip.open(f, 'rt', encoding='utf8') if f.endswith('.gz') else open(f, encoding='utf8', errors='replace', newline='\n')))

def for_elastic(line):
    """Elasticsearch can't keep a field that is sometimes a text and sometimes an object. ClickBench gives the texts another name, and so do we."""
    d = json.loads(line); record = d.get('commit', {}).get('record') or {}
    if isinstance(record.get('subject'), str): record['subject'] = {'value': record['subject']}
    embed = record.get('embed')
    if isinstance(embed, dict) and isinstance(embed.get('images'), dict) and 'data' in embed['images']: embed['images']['data'] = {'value': embed['images']['data']}
    return json.dumps({'@timestamp': d['time_us'] // 1000, **d}, ensure_ascii=False, separators=(',', ':'))

def cut(job):
    n, data, chunk, out = job; dumps = lambda o: json.dumps(o, ensure_ascii=False, separators=(',', ':'))
    if data == 'bluesky': docs = chunk
    else: docs = [globals()[data](l) for l in chunk]
    rows = docs if data == 'bluesky' else [dumps(d) for d in docs]
    open(f'{out}/lines/{n:05d}', 'w').write('\n'.join(rows) + '\n')
    if data in ('hdfs', 'bluesky'): open(f'{out}/bulk/{n:05d}', 'w').write(''.join('{"create":{}}\n' + (r if data != 'bluesky' else for_elastic(r)) + '\n' for r in rows))
    if data == 'hdfs':
        # Loki wants the lines of a stream in the order of time, so every connection has streams of its own.
        streams = {}
        for d in docs: streams.setdefault(d['level'], []).append([str(int(datetime.datetime.strptime(d['@timestamp'], '%Y-%m-%dT%H:%M:%SZ').replace(tzinfo=datetime.timezone.utc).timestamp()) * 10 ** 9), d['message'], {'logger': d['logger']}])
        open(f'{out}/loki/{n:05d}', 'w').write(dumps({'streams': [{'stream': {'service': data, 'level': k, 'part': str(n % CONNECTIONS)}, 'values': v} for k, v in streams.items()]}))
    return len(rows), sum(len(l.encode()) + 1 for l in chunk)

def prepare(data, source, work, most=10 ** 12):
    out = f'{work}/{data}'; [os.makedirs(f'{out}/{k}', exist_ok=True) for k in ('lines', 'bulk', 'loki')]
    def jobs():
        chunk, n, total = [], 0, 0
        for l in lines_of(source):
            if not l or (data == 'hdfs' and l.count(' ') < 5) or (data == 'thunderbird' and l.count(' ') < 7): continue
            chunk.append(l); total += 1
            if len(chunk) == BATCH: yield n, data, chunk, out; chunk = []; n += 1
            if total == most: break
        if chunk: yield n, data, chunk, out
    with multiprocessing.Pool(5) as pool: done = list(pool.imap(cut, jobs(), 4) if data != 'spark' else map(cut, jobs()))
    json.dump({'lines': sum(a for a, _ in done), 'raw': sum(b for _, b in done), 'requests': len(done)}, open(f'{out}/meta.json', 'w')); print(open(f'{out}/meta.json').read())

# ---------------------------------------------------------------------------------------------------------
# The systems

kept = {}
def request(port, method, path, body=None, headers={}, timeout=600):
    """Over a connection that stays open, as a browser does."""
    for again in (True, False):
        c = kept.get(port) or http.client.HTTPConnection('127.0.0.1', port, timeout=timeout); c.timeout = timeout
        try: c.request(method, path, body, headers); r = c.getresponse(); b = r.read(); kept[port] = c; return r.status, b
        except (OSError, http.client.HTTPException):
            c.close(); had = kept.pop(port, None)
            if not had or not again: raise
def ask_json(port, method, path, body=None, headers={}):
    status, b = request(port, method, path, json.dumps(body) if isinstance(body, dict) else body, {'Content-Type': 'application/json', **headers})
    if status >= 300: raise Exception(f'{status} {path}: {b[:500]}')
    return json.loads(b) if b else None

FROM, TO = {'hdfs': ('2008-11-09T00:00:00Z', '2008-11-12T00:00:00Z'), 'spark': ('2015-01-01T00:00:00Z', '2018-01-01T00:00:00Z'), 'thunderbird': ('2005-11-09T00:00:00Z', '2006-12-31T00:00:00Z'), 'bluesky': ('2024-11-21T00:00:00Z', '2024-12-31T00:00:00Z')}, None
WORDS = {'hdfs': dict(common='exception', phrase='received exception', needle='blk_' + BLOCK, prefix='16089', address=IP, level='WARN', step='1h'),
         'spark': dict(common='exception', phrase='driver disassociated', needle='broadcast_4401', prefix='rdd_10*', address='mesos-slave-07', level='ERROR', step='1d'),
         'thunderbird': dict(common='failed', phrase='authentication failure', needle='0x0000010037e3e000', prefix='1131567*', address='10.100.16.250', level='ALERT', step='1h')}
QUESTIONS = ['The newest 50 lines', 'How many lines have a common word', 'The newest 50 lines with an id', 'How many lines have a word that is nowhere', 'How many lines have two words in a row', 'Lines by the hour', 'Lines by level', 'The newest 50 lines of a rare level', 'How many lines have a word that begins with …', 'Which loggers speak of an address']
JSON_QUESTIONS = ['Kinds of events', 'Kinds of events, with how many different people', 'Kinds of events by the hour', 'The three people who posted first', 'The three people with the longest activity']

class Bloodsaw:
    port, path, folder = 7781, '/lines', 'lines'
    def start(s, program, data, home): return [program, '--data', home, '--port', str(s.port), '--keep', '0'] + [], {'BLOODSAW_KEY': 'k', 'BLOODSAW_SEND_KEY': 'off'}
    def ready(s): return request(s.port, 'GET', '/health')[0] == 200
    def begin(s, data): s.path = '/lines?time_field=time_us' if data == 'bluesky' else '/lines'
    def count(s): return ask_json(s.port, 'GET', '/api/status', headers={'Authorization': 'Bearer k'})['lines']
    def settle(s): pass
    def ask(s, data, i):
        w = WORDS.get(data, {}); lo, hi = FROM[data]; f = lambda q: {'query': q, 'from': lo, 'to': hi}
        post = lambda path, body: ask_json(s.port, 'POST', '/api/v2/logs/' + path, body, {'Authorization': 'Bearer k'})
        newest = lambda q: len(post('events/search', {'filter': f(q), 'page': {'limit': 50}})['data'])
        def group(q, by=[], step=None, compute=[{}], sort=None, limit=1000):
            b = post('analytics/aggregate', {'filter': f(q), 'compute': [{'aggregation': 'count', **c, **({'type': 'timeseries', 'interval': step} if step else {})} for c in compute], 'group_by': [{'facet': x, 'limit': limit, **({'sort': sort} if sort else {})} for x in by]})['data']['buckets']; return b
        one = lambda b: b[0]['computes']['c0'] if b else 0
        if data == 'bluesky':
            made = '@kind:commit @commit.operation:create'
            return [lambda: len(group('', ['@commit.collection'])), lambda: len(group(made, ['@commit.collection'], compute=[{}, {'aggregation': 'cardinality', 'metric': '@did'}])),
                    lambda: sum(len(b['computes']['c0']) for b in group(made + ' @commit.collection:(app.bsky.feed.post OR app.bsky.feed.repost OR app.bsky.feed.like)', ['@commit.collection'], '1h')),
                    lambda: len(group(made + ' @commit.collection:app.bsky.feed.post', ['@did'], compute=[{'aggregation': 'min', 'metric': '@time_us'}], sort={'type': 'measure', 'aggregation': 'min', 'metric': '@time_us', 'order': 'asc'}, limit=3)), None][i]
        return [lambda: newest(''), lambda: one(group(w['common'])), lambda: newest(f'"{w["needle"]}"'), lambda: one(group('nosuchword')), lambda: one(group(f'"{w["phrase"]}"')), lambda: len(group('', [], w['step'])[0]['computes']['c0']),
                lambda: len(group('', ['@level'])), lambda: newest(f'@level:{w["level"]}'), lambda: one(group(w['prefix'].rstrip('*') + '*')), lambda: len(group(w['address'], ['@logger']))][i]

class VictoriaLogs:
    port, folder = 9428, 'lines'
    def start(s, program, data, home): return [program, '-storageDataPath=' + home, f'-httpListenAddr=127.0.0.1:{s.port}', '-retentionPeriod=100y', '-search.maxQueryDuration=5m', '-loggerLevel=ERROR'], {}
    def ready(s): return request(s.port, 'GET', '/health')[0] == 200
    def begin(s, data):
        s.path = '/insert/jsonline?' + urllib.parse.urlencode({'_time_field': 'time_us', '_stream_fields': 'kind,commit.collection,commit.operation'} if data == 'bluesky' else {'_time_field': '@timestamp', '_msg_field': 'message', '_stream_fields': 'service,host' if data == 'thunderbird' else 'service,level,logger'})
    def query(s, q, **more):
        status, b = request(s.port, 'POST', '/select/logsql/query', urllib.parse.urlencode({'query': q, **more}), {'Content-Type': 'application/x-www-form-urlencoded'})
        if status != 200: raise Exception(b[:300])
        return [json.loads(l) for l in b.splitlines()]
    def count(s): return int(s.query('* | count() n')[0]['n'])
    def settle(s):
        # Merging goes on by itself after the answer, so this waits until it is done.
        request(s.port, 'GET', '/internal/force_flush'); request(s.port, 'GET', '/internal/force_merge'); quiet = 0
        while quiet < 8: time.sleep(.5); quiet = 0 if any(float(l.split()[-1]) for l in request(s.port, 'GET', '/metrics')[1].decode().splitlines() if l.startswith(('vl_active_merges', 'vl_active_force_merges'))) else quiet + 1
    def ask(s, data, i):
        w = WORDS.get(data, {}); lo, hi = FROM[data]; t = f'_time:[{lo}, {hi}) '
        rows = lambda q, **m: len(s.query(q, **m)); one = lambda q: int(s.query(q)[0]['n'])
        if data == 'bluesky':
            made = '{kind=commit,commit.operation=create}'
            return [lambda: rows('* | by (commit.collection) count() count | sort (count desc)'), lambda: rows(made + ' | by (commit.collection) count() count, count_uniq(did) users | sort (count desc)'),
                    lambda: rows('{kind=commit,commit.operation=create,commit.collection=~"app\\\\.bsky\\\\.feed\\\\.(post|repost|like)"} | by (commit.collection, _time:1h) count() count'),
                    lambda: rows('{kind=commit,commit.operation=create,commit.collection=app.bsky.feed.post} | by (did) min(_time) first_post_ts | first 3 (first_post_ts)'),
                    lambda: rows('{kind=commit,commit.operation=create,commit.collection=app.bsky.feed.post} | by (did) min(_time) tmin, max(_time) tmax | math round((tmax-tmin)/1e6) activity_span | keep did, activity_span | first 3 (activity_span desc)')][i]
        return [lambda: rows(t + '*', limit=50), lambda: one(t + w['common'] + ' | count() n'), lambda: rows(t + f'"{w["needle"]}"', limit=50), lambda: one(t + 'nosuchword | count() n'), lambda: one(t + f'"{w["phrase"]}" | count() n'), lambda: rows(t + f'* | by (_time:{w["step"]}) count() n'),
                lambda: rows(t + '* | by (level) count() n'), lambda: rows(t + ('level:=' + w['level'] if data == 'thunderbird' else '{level="' + w['level'] + '"}'), limit=50), lambda: one(t + w['prefix'].rstrip('*') + '* | count() n'), lambda: rows(t + f'"{w["address"]}" | by (logger) count() n')][i]

class Elasticsearch:
    port, folder, path = 9201, 'bulk', '/logs/_bulk'
    def start(s, program, data, home):
        conf = home + '-conf'; shutil.rmtree(conf, ignore_errors=True); shutil.copytree(os.path.dirname(os.path.dirname(program)) + '/config', conf)
        open(conf + '/elasticsearch.yml', 'w').write(f'path.data: {home}\npath.logs: {home}-logs\nhttp.port: {s.port}\nhttp.host: 127.0.0.1\ndiscovery.type: single-node\nxpack.security.enabled: false\nxpack.ml.enabled: false\ningest.geoip.downloader.enabled: false\ncluster.routing.allocation.disk.threshold_enabled: false\n')
        return [program], {'ES_PATH_CONF': conf, 'ES_JAVA_OPTS': '-Xms4g -Xmx4g'}
    def ready(s): return request(s.port, 'GET', '/_cluster/health?wait_for_status=yellow&timeout=1s')[0] == 200
    def begin(s, data):
        if data == 'bluesky':
            t = {'settings': {'index': {'codec': 'best_compression', 'mapping': {'total_fields': {'limit': 10000}}, 'refresh_interval': '30s', 'number_of_shards': 1, 'number_of_replicas': 0, 'sort': {'field': ['kind', 'commit.operation', 'commit.collection', 'did', 'time_us'], 'order': ['asc'] * 5}}},
                 'mappings': {'dynamic_templates': [{'strings_as_keyword': {'match_mapping_type': 'string', 'mapping': {'ignore_above': 1024, 'type': 'keyword'}}}], 'properties': {'kind': {'type': 'keyword'}, 'commit': {'properties': {'collection': {'type': 'keyword'}, 'operation': {'type': 'keyword'}}}, 'did': {'type': 'keyword'}, 'time_us': {'type': 'long'}, '@timestamp': {'type': 'date'}}}}
        else: t = {'settings': {'index': {'mode': 'logsdb', 'refresh_interval': '30s', 'number_of_shards': 1, 'number_of_replicas': 0}}, 'mappings': {'properties': {'@timestamp': {'type': 'date'}, 'message': {'type': 'match_only_text'}, **{k: {'type': 'keyword'} for k in ('service', 'level', 'logger', 'host')}}}}
        ask_json(s.port, 'PUT', '/logs', t)
    def count(s): request(s.port, 'POST', '/logs/_refresh'); return ask_json(s.port, 'GET', '/logs/_count')['count']
    def settle(s): request(s.port, 'POST', '/logs/_forcemerge?max_num_segments=1', timeout=1800); request(s.port, 'POST', '/logs/_flush')
    def ask(s, data, i):
        w = WORDS.get(data, {}); lo, hi = FROM[data]
        esql = lambda q: len(ask_json(s.port, 'POST', '/_query', {'query': q})['values'])
        if data == 'bluesky':
            made = 'FROM logs | WHERE kind == "commit" AND commit.operation == "create"'
            return [lambda: esql('FROM logs | STATS count = COUNT() BY commit.collection | SORT count DESC'), lambda: esql(made + ' | STATS users = COUNT_DISTINCT(did, 40000), count = COUNT() BY commit.collection | SORT count DESC'),
                    lambda: esql(made + ' AND commit.collection IN ("app.bsky.feed.post", "app.bsky.feed.repost", "app.bsky.feed.like") | STATS count = COUNT() BY commit.collection, h = DATE_TRUNC(1 hour, @timestamp)'),
                    lambda: esql(made + ' AND commit.collection == "app.bsky.feed.post" | STATS first_post_ts = MIN(time_us) BY did | SORT first_post_ts ASC | LIMIT 3'),
                    lambda: esql(made + ' AND commit.collection == "app.bsky.feed.post" | STATS a = MIN(time_us), b = MAX(time_us) BY did | EVAL span = b - a | SORT span DESC | LIMIT 3')][i]
        span = {'range': {'@timestamp': {'gte': lo, 'lt': hi}}}
        def search(q=None, size=0, aggs=None):
            b = {'size': size, 'query': {'bool': {'filter': [span] + ([q] if q else [])}}, 'track_total_hits': size == 0, **({'aggs': {'a': aggs}} if aggs else {}), **({'sort': [{'@timestamp': 'desc'}]} if size else {})}
            r = ask_json(s.port, 'POST', '/logs/_search?request_cache=false', b); return len(r['hits']['hits']) if size else len(r['aggregations']['a']['buckets']) if aggs else r['hits']['total']['value']
        match, phrase, terms = lambda x: {'match': {'message': x}}, lambda x: {'match_phrase': {'message': x}}, lambda x: {'terms': {'field': x, 'size': 1000}}
        return [lambda: search(size=50), lambda: search(match(w['common'])), lambda: search(phrase(w['needle']), 50), lambda: search(match('nosuchword')), lambda: search(phrase(w['phrase'])), lambda: search(aggs={'date_histogram': {'field': '@timestamp', 'fixed_interval': w['step'], 'min_doc_count': 1}}),
                lambda: search(aggs=terms('level')), lambda: search({'term': {'level': w['level']}}, 50), lambda: search({'prefix': {'message': {'value': w['prefix'].rstrip('*')}}}), lambda: search(match(w['address']), aggs=terms('logger'))][i]

class Loki:
    port, folder, path, packed = 3101, 'loki', '/loki/api/v1/push', '/chunks' # Beside it is a log that is not packed, and goes away later.
    def start(s, program, data, home):
        os.makedirs(home, exist_ok=True)
        open(home + '.yaml', 'w').write(f'''auth_enabled: false
server: {{http_listen_port: {s.port}, http_listen_address: 127.0.0.1, grpc_listen_port: 9097, grpc_listen_address: 127.0.0.1, log_level: error, http_server_read_timeout: 600s, http_server_write_timeout: 600s, grpc_server_max_recv_msg_size: 104857600, grpc_server_max_send_msg_size: 104857600}}
common: {{path_prefix: {home}, instance_addr: 127.0.0.1, replication_factor: 1, storage: {{filesystem: {{chunks_directory: {home}/chunks, rules_directory: {home}/rules}}}}, ring: {{kvstore: {{store: inmemory}}}}}}
schema_config: {{configs: [{{from: 2000-01-01, store: tsdb, object_store: filesystem, schema: v13, index: {{prefix: index_, period: 24h}}}}]}}
limits_config: {{reject_old_samples: false, ingestion_rate_mb: 10000, ingestion_burst_size_mb: 10000, per_stream_rate_limit: 10GB, per_stream_rate_limit_burst: 10GB, max_query_length: 0, query_timeout: 10m, allow_structured_metadata: true, volume_enabled: false, max_query_parallelism: 32, split_queries_by_interval: 1h, max_global_streams_per_user: 0, discover_service_name: [], discover_log_levels: false}}
query_range: {{cache_results: false}}
querier: {{query_ingesters_within: 100h}}
analytics: {{reporting_enabled: false}}
ingester: {{chunk_encoding: zstd}}
''')
        return [program, '-config.file=' + home + '.yaml'], {}
    def ready(s): return request(s.port, 'GET', '/ready')[0] == 200
    def begin(s, data): pass
    def after_sending(s): request(s.port, 'POST', '/flush') # Loki shows lines that are older than some hours only when they are put away.
    def metric(s, q, step=None):
        lo, hi = FROM['hdfs']; p = {'query': q, 'start': lo, 'end': hi, 'step': step} if step else {'query': q, 'time': hi}
        return ask_json(s.port, 'GET', f'/loki/api/v1/query{"_range" if step else ""}?' + urllib.parse.urlencode(p))['data']['result']
    def count(s): r = s.metric('sum(count_over_time({service="hdfs"}[3d]))'); return int(r[0]['value'][1]) if r else 0
    def settle(s): request(s.port, 'POST', '/flush'); time.sleep(15)
    def ask(s, data, i):
        w = WORDS[data]; lo, hi = FROM[data]; h = '{service="hdfs"}'
        newest = lambda q: sum(len(x['values']) for x in ask_json(s.port, 'GET', '/loki/api/v1/query_range?' + urllib.parse.urlencode({'query': q, 'start': lo, 'end': hi, 'limit': 50}))['data']['result'])
        n = lambda q: int((s.metric(f'sum(count_over_time({q}[3d]))') or [{'value': [0, 0]}])[0]['value'][1])
        return [lambda: newest(h), lambda: n(h + f' |= "{w["common"]}"'), lambda: newest(h + f' |= "{w["needle"]}"'), lambda: n(h + ' |= "nosuchword"'), lambda: n(h + f' |= "{w["phrase"]}"'), lambda: len(s.metric(f'sum(count_over_time({h}[1h]))', '1h')[0]['values']),
                lambda: len(s.metric(f'sum by (level) (count_over_time({h}[3d]))')), lambda: newest('{service="hdfs",level="WARN"}'), lambda: n(h + ' |= "blk_" |~ "\\\\b' + w['prefix'].rstrip('*') + '"'), lambda: len(s.metric(f'sum by (logger) (count_over_time({h} |= "{w["address"]}"[3d]))'))][i]

SYSTEMS = {'bloodsaw': Bloodsaw, 'victorialogs': VictoriaLogs, 'elasticsearch': Elasticsearch, 'loki': Loki}

# ---------------------------------------------------------------------------------------------------------
# Measuring

def send(job):
    port, path, files = job; c = http.client.HTTPConnection('127.0.0.1', port, timeout=600); bad = 0
    for f in files:
        body = open(f, 'rb').read()
        while True:
            c.request('POST', path, body, {'Content-Type': 'application/json' if '/loki' in f else 'application/x-ndjson'}); r = c.getresponse(); b = r.read()
            if r.status in (429, 503): time.sleep(.05); continue
            break
        if r.status >= 300 or (b'"errors":true' in b[:200]): bad += 1; print(r.status, b[:300], flush=True) if bad < 3 else None
    return bad

def pids(port): return [int(x) for x in subprocess.run(['lsof', '-ti', f'tcp:{port}', '-sTCP:LISTEN'], capture_output=True, text=True).stdout.split()]
def usage(pid):
    o = subprocess.run(['ps', '-o', 'rss=,time=', '-p', str(pid)], capture_output=True, text=True).stdout.split()
    if len(o) < 2: return 0, 0
    t = [float(x) for x in o[1].split(':')]; return int(o[0]) * 1024, sum(x * 60 ** k for k, x in enumerate(reversed(t)))
def disk(path): return int(subprocess.run(['du', '-sk', path], capture_output=True, text=True).stdout.split()[0]) * 1024

def launch(s, program, data, home):
    if pids(s.port): sys.exit(f'Something else uses port {s.port}')
    cmd, env = s.start(os.path.abspath(program), data, home); t = time.time(); p = subprocess.Popen(cmd, env={**os.environ, **env}, stdout=open(home + '.out', 'w'), stderr=subprocess.STDOUT)
    while True:
        try:
            if s.ready(): return p, pids(s.port)[0], time.time() - t
        except OSError: pass
        if p.poll() is not None or time.time() - t > 180: sys.exit(f'It did not start: {open(home + ".out").read()[-1500:]}')
        time.sleep(.02)

def run(name, data, work, program, keep=False):
    s, home, meta = SYSTEMS[name](), f'{work}/{name}-{data}', json.load(open(f'{work}/{data}/meta.json')); shutil.rmtree(home, ignore_errors=True)
    out = {'system': name, 'data': data, **meta, 'load before': os.getloadavg()[0]}; p, pid, _ = launch(s, program, data, home); s.begin(data); peak = [0]; done = threading.Event()
    def watch():
        while not done.is_set(): peak[0] = max(peak[0], usage(pid)[0]); time.sleep(.2)
    watcher = threading.Thread(target=watch); watcher.start(); _, cpu0 = usage(pid)
    try:
        files = sorted(glob.glob(f'{work}/{data}/{s.folder}/*')); [open(f, 'rb').read() for f in files[:0]]; t = time.time()
        with multiprocessing.Pool(CONNECTIONS) as pool: bad = sum(pool.map(send, [(s.port, s.path, files[i::CONNECTIONS]) for i in range(CONNECTIONS)], 1))
        sent = time.time() - t; getattr(s, 'after_sending', lambda: None)()
        n, changed = 0, time.time() # Loki drops lines that are the same in the same second, so it never gets them all.
        while n < meta['lines'] and time.time() - changed < 15:
            if (now := s.count()) != n: n, changed = now, time.time()
            else: time.sleep(.05 if name != 'loki' else 1)
        out.update({'seconds until found': changed - t, 'seconds of sending': sent, 'found': n, 'bad requests': bad, 'cpu seconds for taking': usage(pid)[1] - cpu0}); done.set(); watcher.join(); out['most memory while taking'] = peak[0]
        print({k: round(v, 2) if isinstance(v, float) else v for k, v in out.items()}, flush=True)
        t = time.time(); s.settle(); out['seconds of tidying'] = time.time() - t; time.sleep(2)
        p.send_signal(signal.SIGTERM); p.wait(120)
        while pids(s.port): time.sleep(.1)
        out['disk'] = disk(home + getattr(s, 'packed', '')); p, pid, up = launch(s, program, data, home); out['seconds to start'] = up; time.sleep(10); out['memory at rest'] = usage(pid)[0]; out['questions'] = []; peak[0] = 0; done.clear(); watcher = threading.Thread(target=watch); watcher.start()
        if 'size' in sys.argv:
            # Other programs run on this machine too, and only ever make things slower. So the best of a few runs counts.
            r = json.load(open(f'{work}/{data}-{name}.json'))
            for k in ('disk', 'seconds until found', 'cpu seconds for taking', 'most memory while taking'): r[k] = min(r[k], out[k])
            r['runs'] = r.get('runs', 1) + 1; json.dump(r, open(f'{work}/{data}-{name}.json', 'w'), indent=1); print('on disk', out['disk'], 'best', round(r['seconds until found'], 2), 's'); return
        for i, q in enumerate(JSON_QUESTIONS if data == 'bluesky' else QUESTIONS):
            f = s.ask(data, i)
            if f is None: out['questions'].append(None); continue
            times, end = [], time.time() + 15
            try:
                while len(times) < 11 and (time.time() < end or len(times) < 2): t = time.time(); answer = f(); times.append((time.time() - t) * 1000)
                out['questions'].append({'answer': answer, 'first': times[0], 'median': statistics.median(times[1:]), 'times': len(times)}); print(f'{q}: {answer}, first {times[0]:.1f} ms, then {statistics.median(times[1:]):.1f} ms', flush=True)
            except Exception as e: out['questions'].append({'error': str(e)[:300]}); print(q, 'ERROR', str(e)[:300], flush=True)
        done.set(); watcher.join(); out['most memory while answering'] = peak[0]; out['load after'] = os.getloadavg()[0]
        json.dump(out, open(f'{work}/{data}-{name}.json', 'w'), indent=1); print({k: round(v, 2) if isinstance(v, float) else v for k, v in out.items() if k != 'questions'})
    finally:
        done.set(); p.kill(); p.wait(); [os.kill(x, signal.SIGKILL) for x in pids(s.port)]
        if not keep: [shutil.rmtree(e, ignore_errors=True) for e in (home, home + '-conf', home + '-logs')]

def table(data, work):
    rs = [json.load(open(f'{work}/{data}-{n}.json')) for n in SYSTEMS if os.path.exists(f'{work}/{data}-{n}.json')]; size = lambda b: f'{b / 1e9:.2f} GB' if b > 1e9 else f'{b / 1e6:.0f} MB'
    ms = lambda x: f'{x:.1f}' if x < 10 else f'{x:,.0f}'
    print(f'{rs[0]["lines"]:,} lines, {size(rs[0]["raw"])}\n\n| | ' + ' | '.join(r['system'] for r in rs) + ' |\n|---|' + '---:|' * len(rs))
    for name, f in (('Lines a second until they can be found', lambda r: f'{r["found"] / r["seconds until found"]:,.0f}'), ('CPU seconds to take a million lines', lambda r: f'{r["cpu seconds for taking"] / r["found"] * 1e6:.1f}'), ('On disk', lambda r: size(r['disk'])), ('Bytes for a line', lambda r: f'{r["disk"] / r["found"]:.1f}'), ('Memory at rest', lambda r: size(r['memory at rest'])), ('Most memory while taking lines', lambda r: size(r['most memory while taking'])), ('Most memory while answering', lambda r: size(r['most memory while answering'])), ('Starts in', lambda r: f'{r["seconds to start"]:.1f} s')): print(f'| {name} | ' + ' | '.join(f(r) for r in rs) + ' |')
    for i, q in enumerate(JSON_QUESTIONS if data == 'bluesky' else QUESTIONS): print(f'| {q} | ' + ' | '.join('can\'t' if r['questions'][i] is None else 'error' if 'error' in r['questions'][i] else ms(r['questions'][i]['median']) + ' ms' for r in rs) + ' |')
    print('\nanswers', [[q and q.get('answer') for q in r['questions']] for r in rs], 'load', [(round(r['load before']), round(r['load after'])) for r in rs])

if __name__ == '__main__':
    if sys.argv[1] == 'prepare': prepare(*sys.argv[2:5], *map(int, sys.argv[5:6]))
    elif sys.argv[1] == 'run': run(*sys.argv[2:6], keep='keep' in sys.argv)
    else: table(*sys.argv[2:4])
