"""Lets the real senders send, each as it comes from its maker, and checks that every line arrives once, with its fields:
python3 bench/senders.py ./bloodsaw [only these, with commas]
Needs Docker. The settings below are those that the page Set up shows."""
import datetime, json, os, shutil, signal, subprocess, sys, tempfile, threading, time, urllib.request

bin, only, port, slog = sys.argv[1], set(filter(None, (sys.argv[2:] or [''])[0].split(','))), int(os.environ.get('PORT', 7731)), int(os.environ.get('SYSLOG', 7732))
work = tempfile.mkdtemp(prefix='senders-', dir=os.environ.get('TMP_IN')); os.makedirs(work + '/logs'); os.makedirs(work + '/conf')
HOST, N, KEY, SEND = 'host.docker.internal', 200, 'key_senders', 'send_senders'
IMAGES = dict(agent='datadog/agent:7', otel='otel/opentelemetry-collector-contrib:latest', filebeat='docker.elastic.co/beats/filebeat:9.2.3', fluent='fluent/fluent-bit:latest', vector='timberio/vector:latest-debian', promtail='grafana/promtail:latest', alloy='grafana/alloy:latest', logstash='docker.elastic.co/logstash/logstash:9.2.3', debian='debian:12-slim', relay='alpine/socat:latest')

def lines(name):
    """Half JSON, half text. Every line says which one it is."""
    for i in range(N):
        if i % 2: yield json.dumps({'level': 'error' if i % 10 == 1 else 'info', 'msg': f'order {i} of sender {name} done', 'order': i, 'took_ms': i / 4, 'card': {'ok': i % 3 == 0}})
        else: yield f'2026-12-31 10:00:00 {"WARN" if i % 10 == 0 else "INFO"} order {i} of sender {name} done in {i}ms'

def ask(path, body=None):
    r = urllib.request.Request(f'http://127.0.0.1:{port}{path}', json.dumps(body).encode() if body else None, {'Authorization': 'Bearer ' + KEY})
    return json.load(urllib.request.urlopen(r))
def found(name):
    out, after = [], ''
    while True:
        r = ask('/api/v2/logs/events/search', {'filter': {'query': f'"of sender {name}"', 'from': 'now-3650d', 'to': 'now+1d'}, 'page': {'limit': 1000, **({'cursor': after} if after else {})}})
        out += [e['attributes'] for e in r['data']]; after = r['meta'].get('page', {}).get('after')
        if not after: return out

def conf(name, text): open(f'{work}/conf/{name}', 'w').write(text); return f'{work}/conf/{name}'
running, crew = [], []
def start(name, image, args, before):
    full = f'bloodsaw-{os.getpid()}-{name}'; running.append(full)
    r = subprocess.run(['docker', 'run', '-d', '--name', full, '-v', f'{work}/logs:/logs:ro', *before, image, *args], capture_output=True, text=True)
    if r.returncode: print(f'     {name} does not start: {r.stderr.strip()[:300]}')
def docker(name, image, *args, before=()): crew.append(threading.Thread(target=start, args=(name, image, args, before))); crew[-1].start()

# Who sends, in which way, and what else has to be true of its lines.
senders, on = {}, lambda *names: not only or any(n in only for n in names)
def sender(name, how, service=None, **more):
    if on(name): senders[name] = (how, service, more); open(f'{work}/logs/{name}.log', 'w').writelines(l + '\n' for l in lines(name))

sender('agent', 'Datadog Agent 7', 'web', source='nodejs', host='agent-host', tags={'env:test', 'team:blue'})
sender('otelproto', 'OpenTelemetry Collector, Protobuf', 'shop'); sender('oteljson', 'OpenTelemetry Collector, JSON and zstd', 'shop')
sender('filebeat', 'Filebeat 9.2')
for n, h in dict(fluentes='Elasticsearch', fluentloki='Loki', fluentsplunk='Splunk', fluentdatadog='Datadog', fluentotel='OpenTelemetry').items(): sender(n, f'Fluent Bit as for {h}')
for n, h in dict(vectores='Elasticsearch', vectorloki='Loki', vectorsplunk='Splunk', vectordatadog='Datadog').items(): sender(n, f'Vector as for {h}')
sender('promtail', 'Promtail'); sender('alloy', 'Grafana Alloy'); sender('logstash', 'Logstash 9.2'); sender('dockersplunk', 'Docker’s log driver for Splunk'); sender('dockersyslog', 'Docker’s log driver for syslog, TCP')
sender('loggertcp', 'logger, RFC 5424 over TCP', 'myapp'); sender('loggerudp', 'logger, RFC 3164 over UDP', 'myapp', may_lose=6, now=True); sender('curl', 'curl with a file', 'web')
sender('follow', 'Bloodsaw itself, --follow')

follow = f'{work}/logs/follow.log'
if 'follow' in senders: whole = open(follow).read(); open(follow, 'w').close()
server = subprocess.Popen([bin, '--data', work + '/data', '--port', str(port), '--syslog', str(slog), '--keep', '0', *(['--follow', follow] if 'follow' in senders else [])], env={**os.environ, 'BLOODSAW_KEY': KEY, 'BLOODSAW_SEND_KEY': SEND}, stdout=open(work + '/out', 'w'), stderr=subprocess.STDOUT)
try:
    for _ in range(100):
        try: urllib.request.urlopen(f'http://127.0.0.1:{port}/health'); break
        except OSError: time.sleep(.05)
    url = f'http://{HOST}:{port}'
    if 'agent' in senders:
        # Only the lines under logs_config are ours. dd_url keeps the test from sending anything to Datadog.
        yaml = conf('datadog.yaml', f'api_key: 0123456789abcdef0123456789abcdef\nhostname: agent-host\ntags: ["env:test", "team:blue"]\ndd_url: {url}\nlogs_enabled: true\nlogs_config:\n  logs_dd_url: "{HOST}:{port}"\n  api_key: {SEND}\n  use_http: true\n  logs_no_ssl: true\n  expected_tags_duration: 87600h\n')
        what = conf('agent.yaml', 'logs:\n  - type: file\n    path: /logs/agent.log\n    service: web\n    source: nodejs\n    start_position: beginning\n')
        docker('agent', IMAGES['agent'], before=['-v', yaml + ':/etc/datadog-agent/datadog.yaml:ro', '-v', what + ':/etc/datadog-agent/conf.d/orders.d/conf.yaml:ro', '-e', 'DD_API_KEY=0123456789abcdef0123456789abcdef', '-e', 'DD_PROCESS_AGENT_ENABLED=false', '-e', 'DD_APM_ENABLED=false'])
    if on('otelproto', 'oteljson'):
        two = {'otelproto': '', 'oteljson': '\n    encoding: json\n    compression: zstd'}
        docker('otel', IMAGES['otel'], '--config', '/conf.yaml', before=['-v', conf('otel.yaml', 'receivers:\n' + ''.join(f'  filelog/{n}:\n    include: [/logs/{n}.log]\n    start_at: beginning\n    resource:\n      service.name: shop\n' for n in two) + 'exporters:\n' + ''.join(f'  otlphttp/{n}:\n    logs_endpoint: {url}/v1/logs\n    headers:\n      Authorization: Bearer {SEND}{x}\n' for n, x in two.items()) + 'service:\n  pipelines:\n' + ''.join(f'    logs/{n}:\n      receivers: [filelog/{n}]\n      exporters: [otlphttp/{n}]\n' for n in two)) + ':/conf.yaml:ro'])
    if 'filebeat' in senders:
        docker('filebeat', IMAGES['filebeat'], '-e', '--strict.perms=false', before=['--user', 'root', '-v', conf('filebeat.yml', f'filebeat.inputs:\n  - type: filestream\n    id: orders\n    paths: [/logs/filebeat.log]\n    prospector.scanner.fingerprint.enabled: false\n    file_identity.native: ~\noutput.elasticsearch:\n  hosts: ["{url}/elastic"]\n  username: bloodsaw\n  password: {SEND}\nsetup.ilm.enabled: false\nsetup.template.enabled: false\n') + ':/usr/share/filebeat/filebeat.yml:ro'])
    if any(n.startswith('fluent') for n in senders):
        out = dict(fluentes=f'Name es\n    Path /elastic\n    Suppress_Type_Name On\n    HTTP_User bloodsaw\n    HTTP_Passwd {SEND}', fluentloki=f'Name loki\n    labels job=orders\n    drop_single_key raw\n    http_user bloodsaw\n    http_passwd {SEND}', fluentsplunk=f'Name splunk\n    splunk_token {SEND}\n    event_key $log', fluentdatadog=f'Name datadog\n    apikey {SEND}\n    tls Off\n    dd_message_key log', fluentotel=f'Name opentelemetry\n    logs_uri /v1/logs\n    logs_body_key log\n    Header Authorization Bearer {SEND}')
        text = '[SERVICE]\n    Flush 1\n' + ''.join(f'[INPUT]\n    Name tail\n    Path /logs/{n}.log\n    Tag {n}\n    Read_from_Head On\n[OUTPUT]\n    Match {n}\n    Host {HOST}\n    Port {port}\n    {o}\n' for n, o in out.items() if n in senders)
        docker('fluent', IMAGES['fluent'], '-c', '/conf/fluent.conf', before=['-v', conf('fluent.conf', text) + ':/conf/fluent.conf:ro'])
    if any(n.startswith('vector') for n in senders):
        sinks = dict(vectores=f'type = "elasticsearch"\nendpoints = ["{url}/elastic"]\napi_version = "v8"\nhealthcheck.enabled = false\nauth.strategy = "basic"\nauth.user = "bloodsaw"\nauth.password = "{SEND}"', vectorloki=f'type = "loki"\nendpoint = "{url}"\nlabels = {{ job = "orders" }}\nencoding.codec = "text"\nhealthcheck.enabled = false\nauth.strategy = "basic"\nauth.user = "bloodsaw"\nauth.password = "{SEND}"', vectorsplunk=f'type = "splunk_hec_logs"\nendpoint = "{url}"\ndefault_token = "{SEND}"\nencoding.codec = "text"', vectordatadog=f'type = "datadog_logs"\nendpoint = "{url}"\ndefault_api_key = "{SEND}"\nhealthcheck.enabled = false')
        text = 'data_dir = "/tmp"\n' + ''.join(f'[sources.in_{n}]\ntype = "file"\ninclude = ["/logs/{n}.log"]\nread_from = "beginning"\n[sinks.{n}]\ninputs = ["in_{n}"]\n{s}\n' for n, s in sinks.items() if n in senders)
        docker('vector', IMAGES['vector'], '--config', '/conf/vector.toml', before=['-v', conf('vector.toml', text) + ':/conf/vector.toml:ro'])
    if 'promtail' in senders:
        docker('promtail', IMAGES['promtail'], '-config.file=/conf.yaml', before=['-v', conf('promtail.yaml', f'server:\n  disable: true\npositions:\n  filename: /tmp/positions.yaml\nclients:\n  - url: {url}/loki/api/v1/push\n    basic_auth:\n      username: bloodsaw\n      password: {SEND}\nscrape_configs:\n  - job_name: orders\n    static_configs:\n      - labels: {{job: orders, env: test, __path__: /logs/promtail.log}}\n') + ':/conf.yaml:ro'])
    if 'alloy' in senders:
        text = f'local.file_match "orders" {{\n  path_targets = [{{"__path__" = "/logs/alloy.log", "job" = "orders"}}]\n}}\nloki.source.file "orders" {{\n  targets = local.file_match.orders.targets\n  forward_to = [loki.write.saw.receiver]\n}}\nloki.write "saw" {{\n  endpoint {{\n    url = "{url}/loki/api/v1/push"\n    basic_auth {{\n      username = "bloodsaw"\n      password = "{SEND}"\n    }}\n  }}\n}}\n'
        docker('alloy', IMAGES['alloy'], 'run', '--disable-reporting', '--storage.path=/tmp/alloy', '/conf.alloy', before=['-v', conf('conf.alloy', text) + ':/conf.alloy:ro'])
    if 'logstash' in senders:
        text = f'input {{ file {{ path => "/logs/logstash.log" start_position => "beginning" sincedb_path => "/dev/null" }} }}\noutput {{ elasticsearch {{ hosts => ["{url}"] path => "/elastic" user => "bloodsaw" password => "{SEND}" index => "orders" manage_template => false ilm_enabled => false data_stream => false }} }}\n'
        docker('logstash', IMAGES['logstash'], before=['-v', conf('logstash.conf', text) + ':/usr/share/logstash/pipeline/logstash.conf:ro', '-e', 'XPACK_MONITORING_ENABLED=false', '-e', 'LS_JAVA_OPTS=-Xms512m -Xmx512m'])
    # These two are part of Docker itself, which can't reach this machine by its name. A relay next to it can.
    if on('dockersplunk', 'dockersyslog'):
        for p in (port, slog): start(f'relay{p}', IMAGES['relay'], [f'TCP-LISTEN:{p},fork,reuseaddr', f'TCP:{HOST}:{p}'], ['--network', 'host'])
        time.sleep(1)
    if 'dockersplunk' in senders: docker('dockersplunk', IMAGES['debian'], 'cat', '/logs/dockersplunk.log', before=['--log-driver=splunk', '--log-opt', f'splunk-url=http://127.0.0.1:{port}', '--log-opt', f'splunk-token={SEND}', '--log-opt', 'splunk-format=json'])
    if 'dockersyslog' in senders: docker('dockersyslog', IMAGES['debian'], 'cat', '/logs/dockersyslog.log', before=['--log-driver=syslog', '--log-opt', f'syslog-address=tcp://127.0.0.1:{slog}', '--log-opt', 'syslog-format=rfc5424micro', '--log-opt', 'tag=orders'])
    if on('loggertcp', 'loggerudp'): docker('logger', IMAGES['debian'], 'sh', '-c', f'logger -n {HOST} -P {slog} -T --rfc5424 -t myapp -f /logs/loggertcp.log; while IFS= read -r l; do logger -n {HOST} -P {slog} -d --rfc3164 -t myapp -- "$l"; done < /logs/loggerudp.log')
    if 'curl' in senders: subprocess.run(['curl', '-fsS', '-o', '/dev/null', '-H', f'Authorization: Bearer {SEND}', f'http://127.0.0.1:{port}/lines?service=web&ddtags=env:test', '--data-binary', f'@{work}/logs/curl.log'], check=True)
    if 'follow' in senders: open(follow, 'a').write(whole)

    for t in crew: t.join()
    # Everything should be there within a minute or so.
    left, end = set(senders), time.time() + float(os.environ.get('WAIT', 90))
    while left and time.time() < end:
        time.sleep(1); left = {n for n in left if ask('/api/view', {'query': f'"of sender {n}"', 'from': '1', 'to': 'now+1d'})['total'] < N - senders[n][2].get('may_lose', 0)}
    bad = 0
    for name, (how, service, more) in senders.items():
        got, wrong = found(name), []
        text = lambda a: a.get('message', '')
        numbers = sorted(int(text(a).split('order ')[1].split()[0]) for a in got)
        if len(numbers) != len(set(numbers)) or len(numbers) < N - more.get('may_lose', 0): wrong.append(f'{len(got)} lines, {len(set(numbers))} different, of {N}')
        by = {int(text(a).split('order ')[1].split()[0]): a for a in got}
        for i, a in by.items():
            deep = a['attributes']
            if i % 2 and (deep.get('took_ms') != (i / 4 if i % 4 else i // 4) or deep.get('order') != i or deep.get('card') != {'ok': i % 3 == 0}): wrong.append(f'the fields of line {i} are {json.dumps(deep)[:200]}'); break
            want = ('error' if i % 10 == 1 else 'info') if i % 2 else ('warn' if i % 10 == 0 else 'info')
            if a['status'] != want: wrong.append(f'line {i} is {a["status"]} and should be {want}'); break
            if service and a.get('service') != service: wrong.append(f'the service of line {i} is {a.get("service")}'); break
            if 'host' in more and a.get('host') != more['host']: wrong.append(f'the host of line {i} is {a.get("host")}'); break
            if not more.get('tags', set()) <= set(a['tags']): wrong.append(f'the tags of line {i} are {a["tags"]}'); break
            if more.get('now') and abs(datetime.datetime.fromisoformat(a['timestamp'].replace('Z', '+00:00')).timestamp() - time.time()) > 600: wrong.append(f'line {i} says {a["timestamp"]}'); break
        bad += bool(wrong); print(f'{"FAIL" if wrong else "ok  "} {how}: {"; ".join(wrong) if wrong else f"{len(got)} of {N} lines, each once, with their fields"}')
        if wrong and os.environ.get('SHOW'): print('     ', json.dumps(got[:2])[:900])
    sys.exit(bool(bad))
finally:
    if running: subprocess.run(['docker', 'rm', '-f', *running], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL if not os.environ.get('SHOW') else None)
    server.send_signal(signal.SIGTERM); server.wait(); shutil.rmtree(work, ignore_errors=True)
