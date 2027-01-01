# Search

Searches are written as in Datadog, so the ones that you have still work. This page has everything that is there. The rest is refused, with the reason under the search box: a search never means something else than it says.

| You type | You find |
| --- | --- |
| `timeout` | The word, in small or large letters |
| `connection refused` | Both words, anywhere in the line. `AND` in between means the same |
| `"connection refused"` | The two words right behind each other |
| `timeout OR refused` | One of them. Brackets put things together: `(timeout OR refused) checkout` |
| `-debug`, `NOT debug` | Not this |
| `time*`, `*out`, `t?meout` | A star for any letters, a question mark for one letter, or for one sign between two words |
| `service:checkout` | A field. Also `status`, `host`, `source`, `trace_id`, and your own tags, such as `env:prod` |
| `@http.status_code:500` | A field that your program wrote in JSON has an `@` |
| `@http.status_code:>=500` | `>`, `>=`, `<` and `<=` |
| `@http.status_code:[400 TO 499]` | A range, with both ends |
| `@http.url:"/cart/add"`, `@http.url:/cart/*` | The whole value, or a part of it with a star |
| `status:(error OR critical)` | One of these values |
| `@user.id:*`, `-@user.id:*` | Lines that have the field, and lines that don't |
| `CIDR(@network.client.ip,10.0.0.0/8)` | Addresses in a network. Also IPv6, and more than one |
| `*:refused` | A word in any field, and not only in the message |
| `pattern:"GET * took *"` | All lines of this kind. Only Bloodsaw has this one |

## What a word is

A search finds whole words, as in Datadog: `time` doesn't find `timeout`, and `time*` does. A word ends where [Unicode says](https://unicode.org/reports/tr29/#Word_Boundaries) that it ends. `10.0.0.1`, `3,456`, `don't` and `hello_world` are one word. `hello-world` and `version.2` are two, so `"hello-world"` also finds `hello world`. In Chinese, Japanese and Thai, every sign is a word.

Without a field, words are looked up in the message, `@title`, `@error.message` and `@error.stack`.

Large and small letters are the same in words, tags, `service`, `host`, `source` and `status`. They are different in fields with an `@`.

A `\` in front of a sign that means something makes it a normal one: `@http.url:/a\?b=1`.

## What isn't there

Datadog's [calculated fields](https://docs.datadoghq.com/logs/explorer/calculated_fields/) (`#field`), a star in the name of a field, and `index:`. There are no indexes here, because every line can be searched.
