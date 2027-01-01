# Run Bloodsaw on a server

Bloodsaw is one program that keeps everything in one folder. It needs no database.

## 1. Build it

There is no download yet. [Build it](build.md) on the server, or on another computer with the same system, and copy the one file:

```bash
sudo mv bloodsaw /usr/local/bin/
```

## 2. Keep it running

On Linux with systemd, give it a user and a folder of its own:

```bash
sudo useradd --system --home-dir /var/lib/bloodsaw --create-home bloodsaw
```

Put this in `/etc/systemd/system/bloodsaw.service`:

```ini
[Service]
User=bloodsaw
ExecStart=/usr/local/bin/bloodsaw --data /var/lib/bloodsaw --keep 30
Restart=always

[Install]
WantedBy=multi-user.target
```

Then start it, and read your key:

```bash
sudo systemctl enable --now bloodsaw
journalctl -u bloodsaw
```

## 3. Put HTTPS in front

Bloodsaw only listens to its own machine, on port 7700. With [Caddy](https://caddyserver.com), one line opens it to the world with a certificate:

```bash
caddy reverse-proxy --from logs.yourcompany.com --to localhost:7700
```

Now open `https://logs.yourcompany.com/login?key=key_…` with your key. nginx needs `proxy_set_header Host $host;` and `proxy_set_header X-Forwarded-Proto $scheme;` for that. If the program in front runs on another machine, or your servers send their lines without one, start Bloodsaw with `--public`.

## The two keys

| Starts with | What it is | Where you use it |
| --- | --- | --- |
| `key_` | Your key. It reads everything, so keep it secret | The page, the API and your agent |
| `send_` | The key to send lines. It can't read anything | Your servers |

Bloodsaw makes both the first time, prints them when it starts, and has them on the page **Set up**. To choose them yourself, set `BLOODSAW_KEY` and `BLOODSAW_SEND_KEY`. If nobody else can reach it, `BLOODSAW_SEND_KEY=off` lets everything send without a key.

## Room on the disk

- **`--keep 30`** forgets lines 30 days after they came. That is also what happens if you leave it out. `--keep 0` keeps them all.
- **`--max-size 500`** forgets the oldest days when Bloodsaw needs more than 500 GB.
- **`--free-space 5`** always leaves 5 GB to the rest of the machine. When there is less, the oldest day goes first. If only today is left, Bloodsaw takes no more lines and says so to who sends them, with a request to try again after 30 seconds. Every sender in [the list](senders.md) then keeps its lines and tries again, except those that use UDP. The page says it too, in red. With `--free-space 0`, it goes on until the last 32 MB.

If another program fills the disk to the last byte, nothing that Bloodsaw confirmed gets lost. It starts on a full disk as well, answers questions, and goes on by itself when there is room again.

A day is the day on which lines came in, not the day they were written. So old lines that you import today stay for another 30 days.

## Backups and updates

- **Who can look inside:** only the user that runs it. Logs know a lot, and your key is in the folder too.
- **Backup:** everything is in the folder. Files in `days` never change once they are written, except that today's grow. Copy them whenever you want, and stop Bloodsaw for a moment to also copy `logs`.
- **Update:** put the new program in place of the old one, and restart it. While it restarts, senders wait and try again.
- **After a crash or a `kill -9`,** everything that a sender heard "yes" for is there. After a power cut, the last second can be missing. [How that works](how-it-works.md)

## Every option

| | |
| --- | --- |
| `--data DIR` | The folder. `./bloodsaw-data` if you leave it out, or what `BLOODSAW_DATA` says |
| `--port N` | 7700 if you leave it out, or what `PORT` says |
| `--public` | Accept connections from outside |
| `--keep DAYS`, `--max-size GB`, `--free-space GB` | See above |
| `--syslog N` | Also take syslog on this port, over UDP and TCP |
| `--follow FILE` | Also take the lines that are added to this file. Can be there more than once |
| `--service`, `--source`, `--host`, `--tags` | What to say about the lines of `--follow` and `import` |
| `--time-field NAME` | The field of JSON lines that says when they were written, if Bloodsaw doesn't find it by itself |
| `--zone +01:00` | The time zone of times that don't name theirs. Without it, those of an imported file are in UTC, and those of a followed file in the zone of this machine |

`bloodsaw import FILE…` adds the lines of files while the server is stopped, much faster than over the network. `bloodsaw find "SEARCH"` answers in the terminal, also while the server runs.
