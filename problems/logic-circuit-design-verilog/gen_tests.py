#!/usr/bin/env python3
import random
from pathlib import Path

I = 8
O = 4
G = 20000


def generate(seed, outdir):
    rng = random.Random(seed)
    outdir.mkdir(parents=True, exist_ok=True)
    inputs = ["in%d" % i for i in range(I)]
    available = list(inputs)
    gates = []
    types = ["AND", "OR", "XOR", "NAND", "NOR", "NOT"]
    for g in range(G):
        t = rng.choice(types)
        name = "g%d" % g
        if t == "NOT":
            gates.append((t, name, rng.choice(available)))
        else:
            gates.append((t, name, rng.choice(available), rng.choice(available)))
        available.append(name)
    outs = rng.sample(available, O)
    vals = [str(rng.randint(0, 1)) for _ in range(I)]
    p = outdir / "input.txt"
    with p.open("w") as f:
        f.write("%d %d %d\n" % (I, O, G))
        for name in inputs:
            f.write("in %s\n" % name)
        for name in outs:
            f.write("out %s\n" % name)
        for g in gates:
            f.write("gate %s\n" % " ".join(g))
        f.write("vals %s\n" % " ".join(vals))
    return {"input": str(p), "bytes": p.stat().st_size}
