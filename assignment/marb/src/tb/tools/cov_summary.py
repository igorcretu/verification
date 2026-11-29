import glob
import os
import re
import sys

R = sys.argv[1]
runs = ["minimal", "prio_sweep", "pending", "random_small", "random_medium", "random", "random_large", "random_long", "params_12_16"]
want_types = ["covergroup_marb_reg", "covergroup_marb_param", "covergroup_fulltrans", "covergroup_delays", "covergroup_ssdt"]


def parse(path):
    """TYPE level coverage plus the coverpoints/crosses of the TYPE"""
    out = {}
    cur = None
    for line in open(path, encoding="utf-8", errors="replace"):
        m = re.match(r"^TYPE (\w+) : ([\d.]+)%", line)
        if m:
            cur = m.group(1)
            out[cur] = {"total": float(m.group(2))}
            continue
        if cur and re.match(r"^    (CVP|CROSS) ", line):
            m = re.match(r"^    (CVP|CROSS) (\w+) : ([\d.]+)%", line)
            out[cur][m.group(2)] = float(m.group(3))
        elif cur and line.startswith("    INST"):
            cur = None
    return out


print(f"{'run':14s}" + "".join(f"{t.replace('covergroup_', ''):>14s}" for t in want_types))
for r in runs:
    p = os.path.join(R, f"{r}_cov.txt")
    if not os.path.exists(p):
        print(f"{r:14s} (no coverage file)")
        continue
    d = parse(p)
    print(f"{r:14s}" + "".join(f"{d.get(t, {}).get('total', float('nan')):13.1f}%" for t in want_types))

print("\nregister covergroup details")
for r in runs:
    p = os.path.join(R, f"{r}_cov.txt")
    if not os.path.exists(p):
        continue
    d = parse(p).get("covergroup_marb_reg", {})
    print(f"{r:14s}", {k: v for k, v in d.items() if k != "total"})
