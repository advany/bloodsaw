# How we measured

On 31 December 2026, on one machine: an Apple M1 Max with 10 cores and 64 GB of memory. Every system got the same lines over HTTP, from eight connections with 5,000 lines in a request, in the format that it likes best. Bloodsaw and VictoriaLogs got exactly the same bytes. [`rivals.py`](rivals.py) does all of it.

Others were at work on the machine too. While we measured, the others were quiet, but not silent. That only ever makes things slower, so taking lines in is the best of three runs for Bloodsaw and VictoriaLogs, and one run for the other two. An answer is the middle one of ten.

## Plain logs

HDFS_v1 from [Loghub](https://github.com/logpai/loghub): 11,175,629 lines of a Hadoop file system, 1.57 GB. Each line went in as it is, with its time, and with its level and its logger as fields.

| | Bloodsaw | VictoriaLogs 1.57.0 | Elasticsearch 9.6.0 | Loki 3.7.11 |
|---|---:|---:|---:|---:|
HDFS

## JSON

JSON

## A billion lines

BILLION

## Is it right?

RIGHT

## Do it yourself

DO
