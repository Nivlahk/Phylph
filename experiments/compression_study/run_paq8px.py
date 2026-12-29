#!/usr/bin/env python3
"""Same comparison with paq8px v218 (-8L: level 8 with the LSTM model), the strong
compressor. paq8px detects UTF-8 IPA as text and turns on its English text
models; ipa_bin forces its generic binary mode, the mode NEFS gets, as a control.

Slow (about 1 KB/s): runs two jobs at a time. Writes results_paq8px.json.
usage: python3 run_paq8px.py PATH/TO/paq8px [corpus_dir]
"""
import json, os, random, statistics as st, subprocess, sys, tempfile
from concurrent.futures import ThreadPoolExecutor

PAQ = sys.argv[1]
D = sys.argv[2] if len(sys.argv) > 2 else "corpus"
meta = json.load(open(f"{D}/meta.json"))
tok = open(f"{D}/nefs.bin", "rb").read()
SEP = meta["word_sep"]
alpha = sorted(set(tok))
ipa_of = {b: meta["alphabet"][hex(b)] for b in alpha}
SIZES = [1_000, 3_000, 10_000, 30_000, 100_000, 300_000]

def paq(data, flags):
    with tempfile.TemporaryDirectory() as t:
        open(f"{t}/in", "wb").write(data)
        subprocess.run([PAQ, "-8L", *flags, "in", "out"], cwd=t, capture_output=True, check=True)
        return os.path.getsize(f"{t}/out") * 8

jobs = []
for n in SIZES:
    t = tok[:n]
    ipa = "".join(ipa_of[b] for b in t).encode()
    jobs += [(n, "nefs", t, []), (n, "ipa", ipa, []), (n, "ipa_bin", ipa, ["-forcebinary"])]
    for k in range(5 if n <= 100_000 else 3):
        p = dict(zip(alpha, random.Random(100 + k).sample(range(256), len(alpha))))
        jobs.append((n, f"rand{k}", bytes(p[x] for x in t), []))
with ThreadPoolExecutor(2) as ex:
    bits = list(ex.map(lambda j: paq(j[2], j[3]), jobs))
res = {}
for (n, e, _, _), b in zip(jobs, bits):
    res.setdefault(n, {})[e] = b / n
for n, r in res.items():
    rs = [v for e, v in r.items() if e.startswith("rand")]
    mu = st.mean(rs)
    print(f"{n:>7} paq8px nefs {r['nefs']:.3f}  ipa {r['ipa']:.3f}  ipa_bin {r['ipa_bin']:.3f}  random {mu:.3f}"
          f"±{st.stdev(rs):.3f} (best {min(rs):.3f})  NEFS vs random {100*(mu-r['nefs'])/mu:+.2f}%"
          f"  vs IPA {100*(r['ipa']-r['nefs'])/r['ipa']:+.2f}%  vs IPA-binary {100*(r['ipa_bin']-r['nefs'])/r['ipa_bin']:+.2f}%")
json.dump(res, open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "results_paq8px.json"), "w"), indent=1)
