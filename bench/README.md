# How we measured

On 31 December 2026 and 1 January 2027, on one machine: an Apple M1 Max with 10 cores and 64 GB of memory. Every system got the same lines over HTTP, from eight connections with 5,000 lines in each request, in the format that it likes best. Bloodsaw and VictoriaLogs got exactly the same bytes. [`rivals.py`](rivals.py) does all of it.

Other projects were at work on this machine too. They were quiet while we measured, but never silent. That only makes things slower, so for taking lines in, the best of three runs counts for Bloodsaw and VictoriaLogs. Elasticsearch and Loki had one run. An answer is the middle one of ten.

## Plain logs

HDFS_v1 from [Loghub](https://github.com/logpai/loghub): 11,175,629 lines of a Hadoop file system, 1.57 GB. Each line went in as it is, with its time, its level and its logger beside it.

| | Bloodsaw | VictoriaLogs 1.57.0 | Elasticsearch 9.6.0 | Loki 3.7.11 |
|---|---:|---:|---:|---:|
| Lines a second, until they can be found | **3,220,000** | 2,370,000 | 220,000 | 620,000 |
| Seconds of one core for a million lines | **1.1** | 2.7 | 19.2 | 11.8 |
| On disk | **75 MB** | 181 MB | 397 MB | 271 MB |
| Bytes for a line | **6.7** | 16.2 | 35.5 | 24.3 |
| Memory when nothing happens | **9 MB** | 16 MB | 4.8 GB | 1.1 GB |
| Most memory while taking lines | **228 MB** | 951 MB | 4.9 GB | 3.4 GB |
| Most memory while answering | **44 MB** | 589 MB | 5.0 GB | 2.8 GB |
| Ready after a start | **0.1 s** | **0.1 s** | 17.7 s | 22.9 s |
| The newest 50 lines | **2.0 ms** | 19 ms | 7.3 ms | 32 ms |
| How many lines have a common word, such as `exception` | **1.3 ms** | 76 ms | 2.4 ms | 1,765 ms |
| The newest 50 lines with an id, such as `blk_-1608999687919862906` | **2.9 ms** | 5.0 ms | 9.2 ms | 1,628 ms |
| How many lines have a word that is nowhere | **0.5 ms** | 0.9 ms | 2.4 ms | 1,971 ms |
| How many lines have two words in a row, such as `"received exception"` | **1.3 ms** | 52 ms | 384 ms | 1,882 ms |
| Lines by the hour | **3.7 ms** | 17 ms | 6.2 ms | 4,821 ms |
| Lines by level | **0.6 ms** | **0.6 ms** | 2.5 ms | 2,706 ms |
| The newest 50 lines of a rare level, such as `WARN` | **2.7 ms** | 5.9 ms | 13 ms | 13 ms |
| How many lines have a word that begins with …, such as `16089*` | 14 ms | 246 ms | **2.1 ms** | 12,246 ms |
| Which loggers speak of an address, such as `10.251.43.21` | 26 ms | 210 ms | **6.3 ms** | 1,611 ms |
| All ten | **54 ms** | 633 ms | 436 ms | 28,674 ms |

All four gave the same answers. The one difference is capitals: VictoriaLogs and Loki also tell `exception` from `Exception`, unless you ask them not to.

- **VictoriaLogs** had the service, the level and the logger as its stream, and its files were merged before we looked at their size.
- **Elasticsearch** had 4 GB for Java, its own mode for logs (`logsdb`), the type for messages that takes the least room (`match_only_text`), one shard without copies, and its files were merged into one. This is what the free license gives.
- **Loki** had a stream for each level and connection, and zstd. It shows lines from years ago only after it has put them away, so it was asked to do that at once, and that time counts.

## JSON

The first three million events of [ClickHouse's benchmark for JSON](https://github.com/ClickHouse/ClickBench/tree/main/json): what people did on Bluesky, 1.45 GB, with the five questions of that benchmark. The third one is by the hour here, and by the hour of the day there.

| | Bloodsaw | VictoriaLogs 1.57.0 | Elasticsearch 9.6.0 |
|---|---:|---:|---:|
| Lines a second, until they can be found | **1,470,000** | 650,000 | 90,000 |
| Seconds of one core for a million lines | **4.4** | 10.1 | 41.6 |
| On disk | **344 MB** | 387 MB | 1.2 GB |
| Bytes for a line | **114.7** | 129.0 | 388.8 |
| Memory when nothing happens | **9 MB** | 15 MB | 4.8 GB |
| Most memory while taking lines | **1.2 GB** | 1.3 GB | 5.0 GB |
| Most memory while answering | 548 MB | **239 MB** | 4.9 GB |
| Ready after a start | **0.1 s** | **0.1 s** | 14.6 s |
| Kinds of events | 1.5 ms | **1.2 ms** | 18 ms |
| Kinds of events, with how many different people | 113 ms | **66 ms** | 138 ms |
| Kinds of events by the hour | 6.9 ms | **4.2 ms** | 43 ms |
| The three people who posted first | 94 ms | 64 ms | **39 ms** |
| The three people with the longest activity | can't | 89 ms | **39 ms** |

VictoriaLogs had the kind, the operation and the collection as its stream, and Elasticsearch had its events sorted by them, as in ClickHouse's own scripts. Those are what these questions ask about, so both read less. Bloodsaw knows nothing about the events in advance. It can't answer the last question, because it can't take one result from another.

Elasticsearch doesn't keep a field that is a text in one event and an object in the next one, so two fields got another name for it, as ClickHouse does too.

## A billion lines

[`copies.c`](copies.c) makes 90 copies of the Hadoop log, each with days and ids of its own: 1,005,806,610 lines, 142 GB. Bloodsaw took them from a pipe in three and a half minutes. They take 5.8 GB, and it needs 12 MB of memory when nothing happens.

| | |
|---|---:|
| The newest 50 lines | 2.4 ms |
| How many lines have `exception`: 32 million | 67 ms |
| The newest 50 lines with the id `blk_-1608999687637677321` | 42 ms |
| How many lines have a word that is nowhere | 22 ms |
| How many lines have `"received exception"`: 307,440 | 84 ms |
| Lines by the day | 27 ms |
| How many lines have a word that begins with `16089996876`: 1,345 | 248 ms |

## Whole archives

All of Spark and all of Thunderbird from Loghub, straight from their archives into `bloodsaw import`:

| | Lines | Before | After | Took |
|---|---:|---:|---:|---:|
| Spark, a cluster that works out things | 33,236,604 | 2.9 GB | 62 MB | 4 seconds |
| Thunderbird, a supercomputer | 211,212,192 | 32 GB | 657 MB | 48 seconds |

## Is it right?

- **Answers:** [`right.py`](right.py) asks 1,149 questions about lines from Hadoop, a supercomputer, Bluesky and lines that it makes up, and works them out in plain Python from the raw files as well. It does so after an import, after sending, and after a `kill -9`. It also reads back every field of every line. All of it agrees.
- **Crashes:** [`crash.py`](crash.py) kills Bloodsaw while eight senders pour lines in. After 25 kills in 30 seconds, all 10.4 million lines that were confirmed were there. No request was there for a part. The unit tests in [`crash.blood`](../src/crash.blood) also stop it at every single step of its work on a simulated disk, cut the power, and let the disk fail.
- **A full disk:** [`full.py`](full.py) lets another program take the last byte of a disk while four senders pour lines in, on macOS and on Linux. It then kills Bloodsaw, starts it on the full disk, and makes room again. Every line that was confirmed is there each time. Senders hear that they should try later, and with room again it goes on by itself.
- **Odd requests:** [`odd.py`](odd.py) sends tens of thousands of requests that no program would send, to every address.
- **Real senders:** [`senders.py`](senders.py) starts the Datadog Agent, the OpenTelemetry Collector, Filebeat, Logstash, Fluent Bit, Vector, Promtail, Grafana Alloy, Docker's log drivers and `logger`, each as it comes from its maker, and looks for each of 200 lines with its fields. All of them arrive once. Only syslog over UDP can lose one on the way.

## Do it yourself

The data isn't in this repository. Get HDFS_v1 from Loghub, and `bluesky/file_0001.json.gz` and the next ones as ClickBench says.

```sh
python3 bench/rivals.py prepare hdfs HDFS.log work
python3 bench/rivals.py run bloodsaw hdfs work ./bloodsaw
python3 bench/rivals.py run victorialogs hdfs work ./victoria-logs-prod
python3 bench/rivals.py run elasticsearch hdfs work elasticsearch-9.6.0/bin/elasticsearch
python3 bench/rivals.py run loki hdfs work ./loki
python3 bench/rivals.py table hdfs work

cc -O2 -o copies bench/copies.c && ./copies HDFS.log 90 | ./bloodsaw import -
```
