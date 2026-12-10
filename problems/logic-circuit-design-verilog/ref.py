#!/usr/bin/env python3
import sys

tok = open(sys.argv[1]).read().split()
I = int(tok[0])
O = int(tok[1])
G = int(tok[2])
i = 3
ins = []
for _ in range(I):
    ins.append(tok[i + 1])
    i += 2
outs = []
for _ in range(O):
    outs.append(tok[i + 1])
    i += 2
val = {}
vi = tok.index("vals")
for k, name in enumerate(ins):
    val[name] = int(tok[vi + 1 + k])
for _ in range(G):
    i += 1  # literal "gate"
    t = tok[i]
    name = tok[i + 1]
    i += 2
    if t == "NOT":
        a = tok[i]
        i += 1
        val[name] = 1 - val[a]
    else:
        a = tok[i]
        b = tok[i + 1]
        i += 2
        va = val[a]
        vb = val[b]
        if t == "AND":
            val[name] = va & vb
        elif t == "OR":
            val[name] = va | vb
        elif t == "XOR":
            val[name] = va ^ vb
        elif t == "NAND":
            val[name] = 1 - (va & vb)
        else:
            val[name] = 1 - (va | vb)
sys.stdout.write(" ".join(str(val[o]) for o in outs) + "\n")
