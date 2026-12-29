#!/usr/bin/env python3
"""Compress the first N phonemes in each encoding with the simple context-mixing
model (cm_sep) and lpaq1 (lpaq_sep). Prints bits per phoneme and writes
results_small_models.json.

Encodings: NEFS 1.0.1, UTF-8 IPA, and random one-byte codes (random.Random(100+k)).
usage: python3 run_small_models.py [corpus_dir]
"""
import json, os, random, statistics as st, subprocess, sys, tempfile

D = sys.argv[1] if len(sys.argv) > 1 else "corpus"
meta = json.load(open(f"{D}/meta.json"))
tok = open(f"{D}/nefs.bin", "rb").read()
SEP = meta["word_sep"]
alpha = sorted(set(tok))
ipa_of = {b: meta["alphabet"][hex(b)] for b in alpha}
SIZES = [1_000, 3_000, 10_000, 30_000, 100_000, 300_000, 1_000_000, 10_000_000]
here = os.path.dirname(os.path.abspath(__file__))

def compress(data, sep):
    with tempfile.TemporaryDirectory() as t:
        fn = f"{t}/in"; open(fn, "wb").write(data)
        out = subprocess.run([f"{here}/cm_sep", f"{here}/ascii.tree", fn, "0", str(sep)],
                             capture_output=True, text=True, check=True).stdout
        simple = float(out.split("bits=")[1].split()[0])
        subprocess.run([f"{here}/lpaq_sep", "c", "7", f"{here}/ascii.tree", fn, fn + ".l"], capture_output=True,
                       check=True, env=dict(os.environ, LPAQ_SEP=str(sep)))
        lpaq = (os.path.getsize(fn + ".l") - 4) * 8
    return simple, lpaq

res = {}
for n in SIZES:
    t = tok[:n]
    r = {"nefs": compress(t, SEP), "ipa": compress("".join(ipa_of[b] for b in t).encode(), 0x20)}
    seeds = 10 if n <= 300_000 else 3
    for k in range(seeds):
        vals = random.Random(100 + k).sample(range(256), len(alpha))
        p = dict(zip(alpha, vals))
        r[f"rand{k}"] = compress(bytes(p[x] for x in t), p[SEP])
    res[n] = {e: [v[0] / n, v[1] / n] for e, v in r.items()}
    for m, name in ((0, "simple"), (1, "lpaq1")):
        rs = [v[m] for e, v in res[n].items() if e.startswith("rand")]
        ne, ip, mu, sd = res[n]["nefs"][m], res[n]["ipa"][m], st.mean(rs), st.stdev(rs)
        print(f"{n:>9} {name:6s} nefs {ne:.3f}  ipa {ip:.3f}  random {mu:.3f}±{sd:.3f} (best {min(rs):.3f})"
              f"  NEFS vs random {100*(mu-ne)/mu:+.2f}%  vs IPA {100*(ip-ne)/ip:+.2f}%", flush=True)
json.dump(res, open(os.path.join(here, "results_small_models.json"), "w"), indent=1)
