# How Bloodsaw works

One program takes in the lines, keeps them, finds them again, and draws the page.

- **Every line is cut in two.** Programs write the same sentences over and over, with other numbers in them. So `Served block blk_38865 to /10.251.43.21` is kept as the sentence `Served block blk_* to /*`, once, and a column for each star. Names stay in the sentence. Everything with a digit goes in a column.
- **Every field is a column.** Values that come back often are kept once, with a small number for each line that says which one. Numbers that go up slowly, ids, hashes and times each have their own way to take little room, and [zstd](https://facebook.github.io/zstd/) squeezes what is left.
- **Most of it is never read.** 60,000 lines are a block. Each block has notes: a Bloom filter that knows which words are in it, and never misses one. A search for a word reads 32 bytes of notes for each block, and skips the block if the word isn't there. The notes also know how ids begin, for a search such as `5b8ef*`. In a block with the word, it looks at the few hundred sentences first, and then only at the columns that the word can be in.
- **Counting is cheaper than reading.** A block knows how many lines have which status, service or level, so these counts need no lines at all.
- **A crash loses nothing.** A request goes into a log on the disk before the sender hears "yes". Once a second the log is put on the disk for good, so only a power cut can take the last second. [`crash.py`](../bench/crash.py) kills the program over and over while lines pour in, and looks for every single one. [`crash.blood`](../src/crash.blood) stops it at every step of its work on a simulated disk, cuts the power, and lets the disk fail.
- **A request goes in whole or not at all.** That is also so when it is killed in the middle, or when the disk is full.
- **A full disk loses nothing either.** Bloodsaw always keeps 16 MB apart to pack what it took. macOS can also take bytes for which there is no room in the end, and drop them later. So on a Mac with less than 4 GB free, a request has to be on the disk for good before the sender hears "yes". A block only takes the place of its log after it could be read back. [`full.py`](../bench/full.py) fills disks to the last byte while lines pour in.
- **Damage doesn't spread.** Everything on the disk has a checksum. If a block is damaged, answers have everything else, and say how many lines are missing.
- **Senders never wait for questions.** Lines and questions have threads of their own. Questions share the cores among each other.
- **It has no parts to install.** The page, the font and the icons are inside the program.

## What is in the folder

| | |
| --- | --- |
| `days/2026-12-31/03.saw` | The blocks of a day, one after another. They never change once they are written |
| `logs/03-17.log` | The newest lines, as they came in, until they become a block |
| `follow` | How far each `--follow` file was read |
| `syslog-zones.json` | In which time zone the hosts are whose syslog doesn't say it |
| `settings.json` | Your keys, your alerts and your saved searches |
| `lock` | Shows that the folder is in use |

A table in memory becomes a block when it has 60,000 lines, or 128 MB of requests, or after an hour. With few lines, a table that gets nothing for a minute also becomes one, if it has 10,000 lines.

## Where to start in the code

The code is in [`src`](../src), about 14,000 lines with its tests.

- [`intake.blood`](../src/intake.blood) reads what senders send, and [`draft.blood`](../src/draft.blood) finds the fields, the time and the status in a line.
- [`table.blood`](../src/table.blood) keeps the newest lines in memory, and [`store.blood`](../src/store.blood) the logs and the files.
- [`block.blood`](../src/block.blood) packs a table, [`holes.blood`](../src/holes.blood) everything with a digit in it, and [`notes.blood`](../src/notes.blood) says what a block has.
- [`words.blood`](../src/words.blood) knows what a word is, and [`search.blood`](../src/search.blood) reads a search.
- [`match.blood`](../src/match.blood) finds the lines in a block, and [`engine.blood`](../src/engine.blood) answers questions.
- [`front.blood`](../src/front.blood) has the addresses, [`api.blood`](../src/api.blood) speaks Datadog's API, and [`mcp.blood`](../src/mcp.blood) talks to agents.
- [`demo.blood`](../src/demo.blood) makes up Midnight Grocer.

The idea to cut lines into sentences and columns comes from [CLP](https://www.usenix.org/conference/osdi21/presentation/rodrigues) and [LogGrep](https://dl.acm.org/doi/10.1145/3552326.3567484).
