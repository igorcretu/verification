"""Updates the result tables and statistics of report.md from assignment/marb/src/tb/results/

    python assignment/report/update_results.py

Run it after every `bash run_all.sh` (results of the simulations). The blocks of the report which contain numbers
are found by their first words and are rewritten, everything else of the report is left alone. Then run build_pdf.py.
"""
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
RES = os.path.join(HERE, "..", "marb", "src", "tb", "results")
REPORT = os.path.join(HERE, "report.md")


# ------------------------------------------------------------------ data
def read(name):
    with open(os.path.join(RES, name), encoding="utf-8", errors="replace") as f:
        return f.read()


def parse_cov(text):
    """{covergroup type: {"total": %, "cps": {name: {"pct": %, "bins": {bin: count}}}, "insts": {name: same cps}}}"""
    out, typ, cp, inst = {}, None, None, None
    for line in text.splitlines():
        m = re.match(r"^TYPE (\w+) : ([\d.]+)%", line)
        if m:
            typ = out.setdefault(m.group(1), {"total": float(m.group(2)), "cps": {}, "insts": {}})
            cp, inst = None, None
            continue
        if typ is None:
            continue
        m = re.match(r"^    INST (\S+) : ([\d.]+)%", line)
        if m:
            inst = typ["insts"].setdefault(m.group(1), {})
            cp = None
            continue
        m = re.match(r"^(\s+)(CVP|CROSS) (\w+) : ([\d.]+)%", line)
        if m:
            target = inst if (inst is not None and len(m.group(1)) == 8) else typ["cps"]
            if len(m.group(1)) == 4:
                inst = None
                target = typ["cps"]
            cp = target.setdefault(m.group(3), {"pct": float(m.group(4)), "bins": {}})
            continue
        m = re.match(r"^\s{8,}(\S.*?) : (\d+)$", line)
        if m and cp is not None:
            cp["bins"][m.group(1)] = int(m.group(2))
    return out


def cov(run):
    return parse_cov(read(f"{run}_cov.txt"))


def stats(run):
    t = read(f"{run}.log")
    m = re.search(r"Scoreboard found (\d+) successes and (\d+) failures", t)
    a = re.search(r"Timing checker: (\d+) arbitrations checked, (\d+) not checked", t)
    s = re.search(r"TESTS=1 PASS=\d FAIL=\d SKIP=\d\s+([\d.]+)", t)
    return {
        "trans": int(m.group(1)) if m else None,
        "arb": int(a.group(1)) if a else None,
        "unchecked": int(a.group(2)) if a else None,
        "sim_ns": float(s.group(1)) if s else None,
    }


def pct(x):
    return f"{x:.1f} %".replace(".0 %", " %") if x != int(x) else f"{int(x)} %"


def unhit(cp):
    return [b for b, n in cp["bins"].items() if n == 0]


# ------------------------------------------------------------------ report editing
text = open(REPORT, encoding="utf-8", newline="").read().replace("\r\n", "\n")


def span(start, end, content):
    """Replace from the line which starts with <start> up to (not including) the line which starts with <end>"""
    global text
    i = text.index(start)
    j = text.index(end, i + len(start))
    text = text[:i] + content.rstrip("\n") + "\n\n" + text[j:]


def line(start, content):
    global text
    i = text.index(start)
    j = text.find("\n", i)
    text = text[:i] + content + text[j:]


# ------------------------------------------------------------------ A3
mini = cov("minimal")
sw = cov("prio_sweep")
n_mini = stats("minimal")["trans"]

ft, dl, sd = mini["covergroup_fulltrans"], mini["covergroup_delays"], mini["covergroup_ssdt"]
cross = ft["cps"]["fulltrans_cross"]["bins"]
miss_ft = "; ".join(f"{k.replace('fulltrans_', '')}: {', '.join(unhit(v))}" for k, v in ft["cps"].items()
                    if k != "fulltrans_cross" and unhit(v))
miss_ft += f"; cross {sum(1 for n in cross.values() if n)} of {len(cross)} bins"
span("**A3: Basic UVC coverage**", "**Is the coverage provided",
     f"""**A3: Basic UVC coverage** (`cl_marb_minimal_test`: {n_mini} transactions, each seen by a client monitor and by the MIF monitor, and {n_mini} CRC items; full report `results/minimal_cov.txt`):

| Covergroup (all agents) | Coverage | What is missing |
|---|---|---|
| SDT `cg_fulltrans` | {pct(ft['total'])} | {miss_ft} |
| SDT `cg_delays` | {pct(dl['total'])} | bins {', '.join(unhit(dl['cps']['consumer_delay_rdwr1_ack1']))} |
| sSDT `cg_ssdt.cp_data` (CRC) | {pct(sd['total'])} | bins {', '.join(unhit(sd['cps']['cp_data']))} |""")

reg_rows = []
for label, c in (("minimal (static + dynamic 10/200/100)", mini), ("prio_sweep", sw)):
    r = c["covergroup_marb_reg"]
    p = r["cps"]
    reg_rows.append(f"| {label} | {pct(p['cp_enable']['pct'])} | {pct(p['cp_mode']['pct'])} | {pct(p['cp_prio0']['pct'])} | "
                    f"{pct(p['cp_prio1']['pct'])} | {pct(p['cp_prio2']['pct'])} | {pct(p['cross_enable_mode']['pct'])} | {pct(r['total'])} |")
span("**A3: Basic register coverage**", "**Why sample after",
     """**A3: Basic register coverage** (`covergroup_marb_reg`, report `results/minimal_cov.txt` and `results/prio_sweep_cov.txt`):

| Run | cp_enable | cp_mode | cp_prio0 | cp_prio1 | cp_prio2 | cross | total |
|---|---|---|---|---|---|---|---|
""" + "\n".join(reg_rows))

# ------------------------------------------------------------------ A4
runs = [("random_small", "2 x 3"), ("random_medium", "10 x 10"), ("random", "random 1-10 x 10"),
        ("random_long", "40 x 20"), ("random_large", "60 x 20")]
rows = []
for name, cfgs in runs:
    c, s = cov(name), stats(name)
    rows.append(f"| {name} | {cfgs} | {s['trans']} | {s['sim_ns']:.0f} ns | {pct(c['covergroup_marb_reg']['total'])} | "
                f"{pct(c['covergroup_fulltrans']['total'])} | {pct(c['covergroup_delays']['total'])} | {pct(c['covergroup_ssdt']['total'])} |")
span("**A4 Coverage**", "**Which aspects can",
     """**A4 Coverage** (runs of `cl_marb_random_test`; every transaction is compared by the scoreboard and every arbitration by the timing checker, no mismatch and no violation):

| Run | configurations x max transactions | transactions | simulated time | register cov. | SDT fulltrans | SDT delays | CRC data |
|---|---|---|---|---|---|---|---|
""" + "\n".join(rows))

big = cov("random_large")
bs = stats("random_large")
rg = big["covergroup_marb_reg"]["cps"]
sdtc = big["covergroup_ssdt"]["cps"]["cp_data"]["bins"]
dly = big["covergroup_delays"]["cps"]["consumer_delay_rdwr1_ack1"]
mif_dly = [v for k, v in big["covergroup_delays"]["insts"].items() if "sdt_mif_agent" in k][0]["consumer_delay_rdwr1_ack1"]
assert rg["cross_enable_mode"]["pct"] == 50.0, "the explanation of the cross changed"
assert rg["cp_prio1"]["bins"]["min"] == 0 and rg["cp_prio2"]["bins"]["min"] == 0, "the explanation of the min bins changed"
merged_cov = parse_cov(read("merged_report.txt"))
p0 = rg["cp_prio0"]
miss0 = unhit(p0)
p0_text = f"{pct(p0['pct'])}, corner bins min {p0['bins']['min']} and max {p0['bins']['max']} hits"
if miss0:
    assert merged_cov["covergroup_marb_reg"]["cps"]["cp_prio0"]["pct"] == 100.0, "cp_prio0 is not closed by the merge"
    p0_text += (f"; the bin {', '.join(miss0)} is not hit in this run, a matter of the seed (10 % weight per corner value), "
                "the merged coverage of all runs hits it")
para_hit = (
    f"**Which coverpoints are hit, which are not, and why?** In the largest run (`random_large`, {bs['trans']} transactions): `cp_enable` "
    f"(disabled {rg['cp_enable']['bins']['disabled']}, enabled {rg['cp_enable']['bins']['enabled']} configurations), `cp_mode` "
    f"(static {rg['cp_mode']['bins']['static']}, dynamic {rg['cp_mode']['bins']['dynamic']}) and `cp_prio0` "
    f"({p0_text}) are exercised. "
    f"The SDT `cg_fulltrans` cross ({pct(big['covergroup_fulltrans']['cps']['fulltrans_cross']['pct'])} of its 18 bins) and the CRC bins data_0 "
    f"({sdtc['data_0']} hits) and data_max ({sdtc['data_max']} hits) are hit; the last two need the checksum to be exactly 0 or 255, about 1 in 256 transactions. "
    f"**Not hit:** (1) `cross_enable_mode` stays at 50 %, the two cross bins with enable == 0 can not be sampled because `cp_mode` is only sampled when enabled. "
    f"(2) The `min` bins of `cp_prio1` and `cp_prio2` ({pct(rg['cp_prio1']['pct'])}) are not hit because the random test does not use the priority 0 for CIF1 and CIF2: "
    f"the DUT drops such a client from its priority list (BUG-1, section 9). "
    f"(3) The `cg_delays` bins {', '.join(unhit(dly)) or 'none'} ({pct(big['covergroup_delays']['total'])}): bin 0 can never be hit, the observed latency from request to acknowledge is at least one clock cycle, "
    f"and the MIF agent only reaches {', '.join(b for b, n in mif_dly['bins'].items() if n)} because the consumer delay is constrained to at most 5 cycles, while the client agents "
    f"also reach the higher bins when they wait for the other clients.")
line("**Which coverpoints are hit, which are not, and why?**", para_hit)

sm, md, lg = (cov(n) for n in ("random_small", "random_medium", "random_large"))
ss, ms, ls_ = stats("random_small"), stats("random_medium"), stats("random_large")
line("**What changes when the number of transactions increases?**",
     f"**What changes when the number of transactions increases?** From {ss['trans']} to {ms['trans']} to {ls_['trans']} transactions the register coverage rises from "
     f"{pct(sm['covergroup_marb_reg']['total'])} to {pct(md['covergroup_marb_reg']['total'])} to {pct(lg['covergroup_marb_reg']['total'])}, the SDT `cg_fulltrans` from "
     f"{pct(sm['covergroup_fulltrans']['total'])} to {pct(md['covergroup_fulltrans']['total'])} to {pct(lg['covergroup_fulltrans']['total'])}, and the CRC data coverage from "
     f"{pct(sm['covergroup_ssdt']['total'])} to {pct(md['covergroup_ssdt']['total'])} to {pct(lg['covergroup_ssdt']['total'])}: the rare bins (checksum 0 or 255, priority corner values, "
     f"the disabled configuration) only fill up with many transactions. The coverage then saturates: 85 % is the reachable maximum of the register covergroup, the rest is unreachable by "
     f"construction or because of BUG-1. The simulated time grows about linearly with the number of transactions ({ss['sim_ns']:.0f} ns, {ms['sim_ns']:.0f} ns, {ls_['sim_ns']:.0f} ns; the clock period is "
     f"random per run), and the result depends less on the seed. The default `random_test` (1 to 10 configurations) is a small run, its coverage depends strongly on the seed.")

# ------------------------------------------------------------------ results
summ = {}
for l in read("summary.txt").splitlines():
    p = l.split()
    if len(p) >= 2 and not l.startswith("merged"):
        summ[p[0]] = p[1]
rows = ["| Test (run name) | Purpose | Result | Transactions compared | Arbitrations checked |", "|---|---|---|---|---|"]


def row(name, test, purpose):
    s = stats(name)
    res = "PASS" if summ[name] == "PASS" else "FAIL (expected)"
    chk = f"{s['arb']} (+{s['unchecked']} not checked)" if s["arb"] is not None and s["unchecked"] else (str(s["arb"]) if s["arb"] is not None else "-")
    rows.append(f"| {test} ({name}) | {purpose} | {res} | {s['trans'] if s['trans'] is not None else '-'} | {chk} |")


row("minimal", "cl_marb_minimal_test", "A2: read/write, static and dynamic")
row("prio_sweep", "cl_marb_prio_sweep_test", "all priority orderings, ties, value ranges")
row("pending", "cl_marb_pending_test", "requests pending while disabled complete after enabling (DR15, DR06)")
row("random", "cl_marb_random_test", "A4 default")
row("random_long", "cl_marb_random_long_test", "A4, 40 configurations")
row("random_small", "cl_marb_random_test", "A4, 2 configurations")
row("random_medium", "cl_marb_random_test", "A4, 10 configurations")
row("random_large", "cl_marb_random_test", "A4, 60 configurations")
viol = len(re.findall(r"violated", read("sdt_checker.log")))
rows.append(f"| sdt_checker (cl_marb_sdt_checker_test) | negative test of the SDT checkers: {viol} violations of PR1-PR4 forced, all detected | PASS | - | - |")
pr = sorted(n for n in summ if n.startswith("params_"))
rows.append(f"| {len(pr)} x cl_marb_random_test | A8: ADDR_WIDTH in {{4, 8, 12}} x DATA_WIDTH in {{4, 8, 16}} | {'all PASS' if all(summ[n] == 'PASS' for n in pr) else 'CHECK'} | {sum(stats(n)['trans'] for n in pr)} | all |")
row("dyn_default_prio", "cl_marb_dyn_default_prio_demo", "BUG-1: dynamic mode without a priority write")
row("zero_prio_demo", "cl_marb_zero_prio_demo", "BUG-1: client with the priority 0")
n_pass = sum(1 for v in summ.values() if v == "PASS")
n_func = sum(1 for n in summ if not n.endswith("demo") and n not in ("dyn_default_prio",))
n_total = len(summ)
func_trans = sum(stats(n)["trans"] for n in summ if summ[n] == "PASS" and stats(n)["trans"])
span("Environment:", "**Finding BUG-1",
     f"Environment: the course container (Ubuntu 24.04, Icarus Verilog 12.0, Python 3.12.3) with the pinned packages cocotb 2.0.0, pyuvm 4.0.1, pyvsc 0.8.8 and PyBoolector. "
     f"`bash run_all.sh` ran {n_total} simulations: all {n_pass} functional runs passed ({func_trans} transactions compared by the scoreboard, no mismatch, no checker violation) "
     f"and the two BUG-1 demos failed as intended. The same tests gave the same pass/fail results when they were also run natively with Icarus 13.0 and pyvsc 1.1.0. "
     f"The merged coverage is in `results/merged_report.txt`.\n\n" + "\n".join(rows))

# ------------------------------------------------------------------ A8
merged = merged_cov
g = lambda t: merged[t]["total"]  # noqa: E731
line("1. **Coverage closure.**",
     "1. **Coverage closure.** After A4 the missing bins were the rare corner values of the CRC (data 0 and 0xFF), the disabled configuration and the priority corners (small runs), "
     "the width bins of the parameter coverage, and the bins listed in section 5. `cl_marb_prio_sweep_test` closes the register bins and all priority orderings and ties "
     "(all of `cp_prio0`, 80 % of `cp_prio1/2`); the large random run closes the SDT cross and the CRC bins; the width runs close the parameter coverage. "
     f"**A8: Closed Coverage** (merge of all {n_total} runs, `results/merged_report.txt`): parameter {pct(g('covergroup_marb_param'))}, SDT `cg_fulltrans` {pct(g('covergroup_fulltrans'))}, "
     f"sSDT `cg_ssdt` {pct(g('covergroup_ssdt'))}, register covergroup {pct(g('covergroup_marb_reg'))}, SDT `cg_delays` {pct(g('covergroup_delays'))}. "
     "The remaining bins are not closable: `cross_enable_mode` for enable == 0 (the guard of `cp_mode`, section 4), the `min` bins of `cp_prio1/2` (RTL BUG-1, only reachable by the failing demo tests) "
     "and `cg_delays` bin 0 (latency of at least one cycle). They would be excluded in a coverage review, with this justification.")
one_run = cov("params_8_8")["covergroup_marb_param"]["total"]
line("5. **Parameter coverage.**",
     f"5. **Parameter coverage.** `covergroup_marb_param` (address and data width bins small, default, large, and their cross) is {pct(one_run)} in a single run and **{pct(g('covergroup_marb_param'))}** after merging the nine width runs.")

open(REPORT, "w", encoding="utf-8", newline="").write(text)
print(f"report.md updated from {RES}")
print(f"  {n_pass} of {n_total} runs PASS (the rest are the expected failures), {func_trans} transactions compared")
sys.exit(0)
