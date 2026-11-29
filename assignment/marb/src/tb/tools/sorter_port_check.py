"""Cycle accurate port of the sorting of priority_sel.sv + single_sort.sv, evidence for BUG-1.

Runs without a simulator:  python tools/sorter_port_check.py
Every priority tuple with a zero (for CIF1/CIF2, or CIF0 together with another zero) gives a priority list which
is not the specified order, tuples without a zero always sort correctly.
"""
import itertools

def sort_list(d, n=3):
    cur = [(0, 0)] * n                 # (val, client) per stage, cleared state
    for count in range(n):             # SORTER_SORT cycles, count = 0..2
        new = (d[count], count)
        old = list(cur)
        for i in range(n):
            prev = new if i == 0 else old[i - 1]
            if new[0] > old[i][0]:
                cur[i] = prev if new[0] > prev[0] else new
    return [c for _, c in cur]

bad = []
for d in itertools.product([0, 1, 5, 40, 255], repeat=3):
    lst = sort_list(d)
    exp = sorted(range(3), key=lambda c: (-d[c], c))
    if lst != exp:
        bad.append((d, lst, exp))
print("tuples tested:", 5**3, " list differs from the specified order:", len(bad))
for d, lst, exp in bad[:12]:
    print(f"  prio={d}  DUT list={lst}  expected={exp}  {'(not a permutation)' if sorted(lst)!=[0,1,2] else ''}")
nz = [(d,l,e) for d,l,e in bad if 0 not in d]
print("failures WITHOUT any zero priority:", len(nz))
for d, lst, exp in nz[:6]:
    print(f"  prio={d} list={lst} expected={exp}")
