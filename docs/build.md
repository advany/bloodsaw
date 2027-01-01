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
