# <img align="absmiddle" width="40" alt="" src="web/icon.svg"> Bloodsaw

> It saws through logs. A home for the logs of your servers that is one program and a 2.5 MB download. Written in [Blood](https://blood-lang.org), and 100% open source.

- Keep the Datadog Agent, Filebeat, Fluent Bit or whatever sends your logs now. Only change where it sends them.
- Find a word in a billion lines before you let go of the key.
- Search as you do in Datadog.
- See the ten kinds of lines behind a million of them.
- Get called when something goes wrong.

[![Watch the film: $5,400 a month at Datadog, $107 with Bloodsaw](docs/play.jpg)](https://advany.github.io/bloodsaw/)

> Ask your agent what went wrong last night. [Connect it](docs/ai-agents.md), and it finds:

- "Checkouts failed from 02:31 to 03:13, because release 4.7.0 keeps its connections to the database."

> It's 100% yours.

- One program and one folder, on your own machine. Nothing is sent anywhere else.
- A full disk or a crash never hurts the app that sends the lines.

<picture><source media="(prefers-color-scheme: dark)" srcset="docs/lines-dark.png"><img src="docs/lines.png" alt="The lines of a made-up company, with errors in red on the teeth of a saw"></picture>

<picture><source media="(prefers-color-scheme: dark)" srcset="docs/patterns-dark.png"><img src="docs/patterns.png" alt="Lines that look alike, together, with how often each kind came"></picture>

## Install

```bash
curl -fsSL https://raw.githubusercontent.com/advany/bloodsaw/main/install.sh | sh
./bloodsaw demo
```

Midnight Grocer, a made-up shop, has a bad night. The demo makes up almost a million lines in a second, and its page shows what went wrong. To keep your own logs, run `./bloodsaw`, and [send them](docs/senders.md).

It runs on Macs with Apple silicon and macOS 15, and on Linux with glibc 2.34, such as Ubuntu 22.04 and Debian 12, or newer. For real servers, follow the [server guide](docs/server.md).

> **Bloodsaw is new.** Version 0.1.0 came out on 1 January 2027, and Blood itself is still in early development. Nobody from outside has checked its security yet. Let your senders [send to both](docs/senders.md#datadog-agent) for a while, and keep secrets out of your logs.

## What it takes

The same 11 million lines of a Hadoop file system, in four homes for logs on the same machine:

| | Bloodsaw | VictoriaLogs | Elasticsearch | Loki |
| --- | ---: | ---: | ---: | ---: |
| Lines a second, until you can find them | **3.2 million** | 2.4 million | 220,000 | 620,000 |
| On disk, of 1.57 GB | **75 MB** | 181 MB | 397 MB | 271 MB |
| Memory when nothing happens | **9 MB** | 16 MB | 4.8 GB | 1.1 GB |
| Ten questions, all together | **0.05 s** | 0.63 s | 0.44 s | 29 s |

In a billion lines, it counts a common word in 67 ms and finds an id in 42 ms. They take 5.8 GB, and were 142 GB.

**Where others win:** Elasticsearch keeps a list of all words. So it finds a word with a star, such as `16089*`, six times faster, and counts the lines with a certain address four times faster. In JSON events, VictoriaLogs counts groups and people up to twice as fast, Elasticsearch finds who came first more than twice as fast, and both can go on working with the results. Elasticsearch, Loki and VictoriaLogs also grow over many machines, and Bloodsaw doesn't. [How we measured](bench/README.md)

## What it costs

100 GB of logs a day, in lines of 1 KB, are 3 billion lines a month. At [Datadog's list price](https://www.datadoghq.com/pricing/list/) that is **$5,400 a month** with a contract for a year: $0.10 for each GB, and $1.70 for each million lines that you can search for 15 days.

Here, 15 days of that take 70 GB of disk if your logs are like those of a file system, and 360 GB if they are JSON full of ids and texts that people wrote. That fits on one server with 8 cores, 64 GB of memory and two disks of 512 GB, for **€101 a month** without VAT, and €49 once, [at Hetzner](https://www.hetzner.com/dedicated-rootserver/ax42/). Taking 100 GB a day needs less than a hundredth of it.

The difference is that you run it yourself, and that there is no second machine that takes over.

## Send what you already have

| | What you change |
| --- | --- |
| [Datadog Agent](docs/senders.md#datadog-agent) | Four lines under `logs_config` in `datadog.yaml` |
| [OpenTelemetry](docs/senders.md#opentelemetry) | `logs_endpoint` |
| [Filebeat, Logstash, and others for Elasticsearch](docs/senders.md#elasticsearch-for-filebeat-fluent-bit-vector-and-logstash) | `hosts` |
| [Promtail, Alloy, and others for Loki](docs/senders.md#loki-for-promtail-alloy-fluent-bit-and-vector) | `url` |
| [Docker, and others for Splunk](docs/senders.md#splunk-hec-for-docker-vector-and-fluent-bit) | `splunk-url` |
| [Syslog](docs/senders.md#syslog) | The address |
| [Files](docs/senders.md#files-and-anything-else) | Nothing: `--follow app.log` |

We tested each of these with the program itself, and not with requests that we made up.

## What it has, and what Datadog has

| | Bloodsaw | Datadog Logs |
| --- | --- | --- |
| Search language | 🩸&nbsp;The same, and `pattern:` | Also calculated fields |
| Lines as they come in, and a chart over time | 🩸&nbsp;Supported | Yes |
| Filters with counts | 🩸&nbsp;Supported | Yes |
| Lines that look alike, together | 🩸&nbsp;Supported | Yes |
| Alerts that call a webhook | 🩸&nbsp;Supported | Yes, and also for what is unusual or missing |
| Tools for agents (MCP) | 🩸&nbsp;Supported | Yes |
| API to search and count | 🩸&nbsp;The same addresses | Yes |
| Every line can be searched | 🩸&nbsp;Always | Only the ones that you pay an index for |
| Rules of your own to cut lines into fields | No. It knows JSON, logfmt and the access logs of nginx and Apache | Yes, with a library of them |
| Hiding secrets in lines | No | Yes |
| Dashboards, metrics and traces beside the logs | No | Yes |
| More people, with roles | No. There is one key | Yes |
| More than one machine | No | Yes |

[All that a search can do](docs/search.md)

## Others

Other programs in Blood keep logs too, and do things that Bloodsaw doesn't. [Devour](https://github.com/fahmiirsyadk/devour) also has traces, metrics, uptime checks and a screen for the terminal, hides secrets, and needs 16 MB of memory. It takes nearly all the formats in the list above, Datadog's too, and can go on working with the results of a question. It has no index for words, so a search for a rare one goes through all lines of that time, and it has no page yet. [Crimson](https://github.com/knevan/crimson) does much of the same, and Grafana can read from it. Bloodsaw only does logs, and is for the big piles.

## Docs

- [Send your lines](docs/senders.md)
- [Search](docs/search.md)
- [Alerts](docs/alerts.md)
- [Connect an AI agent](docs/ai-agents.md)
- [Run Bloodsaw on a server](docs/server.md)
- [Use the API](docs/api.md)
- [See how Bloodsaw works](docs/how-it-works.md)
- [Build Bloodsaw yourself](docs/build.md)
- [How we measured](bench/README.md)

## License

[MIT](LICENSE). What others made is in [`THIRD-PARTY-NOTICES.md`](THIRD-PARTY-NOTICES.md). Bloodsaw isn't made by Datadog.
