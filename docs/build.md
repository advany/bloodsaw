# Build Bloodsaw yourself

You need [Blood](https://blood-lang.org) 0.0.28 and Clang 18 or newer. On a Mac, use the one from Homebrew: `export BLOOD_CC=$(brew --prefix llvm)/bin/clang`.

```bash
blood test
blood build -o bloodsaw --opt 3 --lto full
```

## Check it

```bash
python3 bench/right.py ./bloodsaw    # hundreds of questions, also answered by plain Python. Needs pip install regex
python3 bench/crash.py ./bloodsaw    # kill it while lines pour in, and look for every line that was confirmed
python3 bench/full.py ./bloodsaw     # fill disks to the last byte. On Linux it takes root to mount them
python3 bench/odd.py ./bloodsaw      # requests that no program would send, to every address
python3 bench/senders.py ./bloodsaw  # let the Datadog Agent and the other senders send lines. Needs Docker
```

[How we measured](../bench/README.md) has the comparison with VictoriaLogs, Elasticsearch and Loki, and how to repeat it.

## Change the page

The page is in [`web`](../web). After a change, put it in the program:

```bash
cd tools && npm install && node assets.mjs
```

Then build it again, and let a browser click through it. This needs Chrome:

```bash
node click.mjs ../bloodsaw
```

## The film

[`film`](../film) makes [the film](film.mp4): the sawmill, the pages and the sound. It needs Node, Chrome, ffmpeg, and Python with numpy and scipy, and a Mac for the font Menlo. First take the pictures from a running `bloodsaw demo`, with the key that it shows. Do that between 04:10 and midnight, because the film says at what time the trouble of the last night began:

```bash
(cd tools && npm install) && cd film && npm install
node shoot.mjs http://localhost:7700 key_…
node timing.mjs > timing.json && python3 sound.py
node render.mjs ../docs/film.mp4 5 9
node play.mjs ../docs/play.jpg
```

All numbers that it says are in `numbers.json`, and come from [how we measured](../bench/README.md) and from the demo.
