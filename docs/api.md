# The API

Bloodsaw answers the questions of [Datadog's API for logs](https://docs.datadoghq.com/api/latest/logs/), so a script only needs another address and key. Give your key as `Authorization: Bearer key_…` or as `DD-APPLICATION-KEY: key_…`.

```bash
curl -s http://localhost:7700/api/v2/logs/events/search -H "Authorization: Bearer $KEY" -d '{
  "filter": {"query": "service:shop status:error", "from": "now-1h", "to": "now"},
  "page": {"limit": 25}
}'

curl -s http://localhost:7700/api/v2/logs/analytics/aggregate -H "Authorization: Bearer $KEY" -d '{
  "filter": {"query": "service:shop", "from": "now-1d"},
  "compute": [{"aggregation": "count"}, {"aggregation": "pc95", "metric": "@duration_ms"}],
  "group_by": [{"facet": "@http.url", "limit": 10}]
}'
```

| Address | What it does |
| --- | --- |
| `POST /api/v2/logs/events/search` | Lines that fit, 1 to 1000 on a page, the newest or the oldest first. `meta.page.after` is the cursor for the next page |
| `GET /api/v2/logs/events` | The same, with `filter[query]`, `filter[from]`, `filter[to]`, `sort`, `page[limit]` and `page[cursor]` in the address |
| `POST /api/v2/logs/analytics/aggregate` | `count`, `cardinality`, `sum`, `avg`, `min`, `max`, `median`, `pc75`, `pc90`, `pc95`, `pc98` and `pc99`, in total or as a timeseries, by any fields |
| `GET /api/v1/validate` | Says that your key is right |

Times are `now`, `now-15m`, ISO 8601, or milliseconds since 1970. A name that Bloodsaw doesn't know is an error, and never left out in silence. Datadog's `histogram` for number fields isn't there, and neither are indexes and storage tiers.

Counts are always exact. `cardinality` is exact up to 200,000 different values, and an estimate above that, mostly within 1%. Percentiles are exact up to 50,000 different numbers, and right to a fortieth of a percent above that.

If a disk damaged a part of the lines, the answer has everything else, and `meta.warnings` says how many lines can't be read.

## In the terminal

```bash
bloodsaw find "status:error" --from now-1h                          # the newest 100 lines, the newest one last
bloodsaw find "service:shop" --from now-1d --by @http.status_code   # count them by a field
bloodsaw find "status:error" --json | jq .                          # an object for each line
```

It reads the folder itself, also while the server runs.
