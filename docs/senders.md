# Send your lines

Everything here was tested with the program itself, not with requests that we made up: [`senders.py`](../bench/senders.py) starts each of them in Docker, lets it send 200 lines, and looks whether each line is there once, with its service, host and other fields.

`http://logs:7700` below is your Bloodsaw, and `send_…` its [key to send](server.md#the-two-keys). The page **Set up** shows the same settings with both filled in.

## Datadog Agent

Change these settings in `datadog.yaml`, and nothing else:

```yaml
logs_config:
  logs_dd_url: http://logs:7700
  api_key: send_…
  use_http: true
  expected_tags_duration: 87600h
```

The last one makes the Agent send its own tags with every line. Datadog knows them already, and Bloodsaw doesn't. Your own `api_key`, higher up in the file, stays as it is. To send to both at once, use [`additional_endpoints`](https://docs.datadoghq.com/agent/configuration/dual-shipping/).

Metrics and traces still go to Datadog. Bloodsaw only takes logs.

## With HTTPS in front

Behind a proxy with HTTPS, such as `https://logs.example.com`, a few senders need the port as well, because they have another one in mind:

| | |
| --- | --- |
| Datadog Agent | `logs_dd_url: logs.example.com:443` |
| Filebeat, Logstash | `hosts: ["https://logs.example.com:443/elastic"]` |
| Fluent Bit | `Port 443` and `tls On` |

## OpenTelemetry

```yaml
exporters:
  otlphttp:
    logs_endpoint: http://logs:7700/v1/logs
    headers:
      Authorization: Bearer send_…
```

Protobuf and JSON, with gzip, zstd or nothing. SDKs that send logs by themselves use `OTEL_EXPORTER_OTLP_LOGS_ENDPOINT=http://logs:7700/v1/logs` and `OTEL_EXPORTER_OTLP_LOGS_HEADERS=Authorization=Bearer%20send_…` with `http/protobuf`. gRPC isn't there: use the Collector in between.

## Elasticsearch, for Filebeat, Fluent Bit, Vector and Logstash

Bloodsaw answers as Elasticsearch does, so choose the output for Elasticsearch. For Filebeat:

```yaml
output.elasticsearch:
  hosts: ["http://logs:7700/elastic"]
  username: bloodsaw
  password: send_…
setup.ilm.enabled: false
setup.template.enabled: false
```

Only `create` and `index` in `_bulk` do something. `update` and `delete` are refused, because a line doesn't change any more. The name of the index is in `@elastic.index`.

## Loki, for Promtail, Alloy, Fluent Bit and Vector

```yaml
clients:
  - url: http://logs:7700/loki/api/v1/push
    basic_auth:
      username: bloodsaw
      password: send_…
```

Labels become tags: `app:web`. The labels `service` and `service_name` become the service, and `host`, `hostname` and `node_name` the host.

## Splunk HEC, for Docker, Vector and Fluent Bit

`http://logs:7700/services/collector`, `/services/collector/event` and `/services/collector/raw`. For every container on a machine, in `/etc/docker/daemon.json`:

```json
{
  "log-driver": "splunk",
  "log-opts": { "splunk-url": "http://logs:7700", "splunk-token": "send_…", "splunk-format": "json", "tag": "{{.Name}}" }
}
```

## Syslog

Start Bloodsaw with `--syslog 5514 --public`. It takes RFC 5424 and RFC 3164, over UDP and TCP, with or without the length in front. The program becomes the service.

```
*.* @@logs:5514
```

Without `--public`, only this machine can send. Linux keeps ports below 1024 for root. For 514, add `AmbientCapabilities=CAP_NET_BIND_SERVICE` to the [service](server.md#2-keep-it-running).

RFC 3164 has no time zone. A line that comes in on time shows in which zone its host is, and Bloodsaw remembers that for the lines that come in late. Until it knows, a host is in the zone of Bloodsaw's own machine, or of the variable `TZ`.

There is no key in syslog, and no TLS here. Keep this port inside your own network. Lines over UDP can get lost on the way, and nobody notices.

## Files and anything else

```bash
bloodsaw --follow /var/log/nginx/access.log --source nginx            # new lines of a file, also when it is rotated
bloodsaw import old.log --service web --host web-1                    # a whole file
curl -H "Authorization: Bearer send_…" --data-binary @app.log "http://logs:7700/lines?service=web"
```

`--follow` counts a line once it has its end. After a rotation it looks at the old file until nothing came for a minute, and then its last line counts too.

A line can be text or JSON. In the address of `/lines` you can give `service`, `hostname`, `ddsource`, `ddtags`, `time_field` and `zone`.

## What becomes of a line

- **JSON** becomes fields: `{"http":{"status_code":500}}` is `@http.status_code:500`. This also happens when the JSON is inside the message, as most programs in containers write it.
- **Access logs** of nginx and Apache and **logfmt** (`level=info msg="paid"`) become fields too. Other text stays as it is. There are no rules of your own to cut lines into fields.
- **The service, the host and the trace** are those that the line itself names. If the sender says something else, that stays as `@sender.service` and so on.
- **The time** is the one in the line, if there is one, or else the one that the sender gives. Lines in a file without a time, such as those of a stack trace, get the time of the line before. A time without a zone is UTC. In a file with `--follow` it is the zone of the machine, and `--zone +01:00` says it yourself.
- **The status** is the level in the line: `ERROR`, `[warn]`, `"level":50`. `emergency`, `alert`, `critical`, `error`, `warn`, `notice`, `info`, `debug` and `ok`, as in Datadog. A line that says nothing is `info`. A field `status` that says something else, such as `"status":"shipped"`, stays as `@status`.

A request can have 60,000 lines and 64 MB, or 200 MB after unpacking gzip, zstd, snappy or deflate. One that Bloodsaw can't read is refused as a whole, with the reason. It never takes half of one.
