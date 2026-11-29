"""Draws the block diagram of the finished Memory Arbiter testbench (needs matplotlib).

    python tools/plot_tb_diagram.py <output png>
"""
import sys

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch  # noqa: E402

fig, ax = plt.subplots(figsize=(13, 8.2))
ax.set_xlim(0, 16)
ax.set_ylim(0, 10)
ax.axis("off")

COL = {"py": "#dbe9ff", "new": "#fff2b3", "rtl": "#d9f2d9", "chk": "#ffd9d9"}


def box(x, y, w, h, title, sub="", kind="py", fs=8.5):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.02,rounding_size=0.08",
                                facecolor=COL[kind], edgecolor="#333", linewidth=1.2))
    ax.text(x + w / 2, y + h * (0.62 if sub else 0.5), title, ha="center", va="center", fontsize=fs, weight="bold")
    if sub:
        ax.text(x + w / 2, y + h * 0.27, sub, ha="center", va="center", fontsize=6.8, color="#333")
    return (x, y, w, h)


def pt(b, side):
    x, y, w, h = b
    return {"l": (x, y + h / 2), "r": (x + w, y + h / 2), "t": (x + w / 2, y + h), "b": (x + w / 2, y)}[side]


def arrow(a, b, style="-|>", color="#333", ls="-", rad=0.0):
    ax.add_patch(FancyArrowPatch(a, b, arrowstyle=style, mutation_scale=11, color=color, linestyle=ls,
                                 linewidth=1.2, connectionstyle=f"arc3,rad={rad}"))


def elbow(points, color="#a40", head=True):
    """Polyline, optionally ending in an arrow head"""
    xs = [q[0] for q in points]
    ys = [q[1] for q in points]
    ax.plot(xs[:-1], ys[:-1], color=color, linewidth=1.2)
    if head:
        arrow(points[-2], points[-1], color=color)
    else:
        ax.plot(xs[-2:], ys[-2:], color=color, linewidth=1.2)


# --- top
test = box(0.3, 8.6, 3.0, 0.9, "cl_marb_*_test", "(uvm_test, base test: clock, reset, interfaces)")
cfg = box(3.7, 8.6, 3.0, 0.9, "cl_marb_tb_config", "(uvm_object, one config per UVC)")
seq = box(7.1, 8.6, 3.2, 0.9, "top virtual sequence", "(uvm_sequence: configure, stimuli)")
vsq = box(7.1, 7.0, 3.2, 0.95, "virtual sequencer", "write/read_ctrl_reg, write/read_dprio_reg", "new")
reg = box(10.9, 8.6, 3.2, 0.9, "register model", "(enable, mode, prio0-2)")
chk = box(11.0, 7.0, 4.4, 1.0, "checkers (pin level, passive)", "SDT PR1-5 x4 | sSDT PR1-3 | APB | timing checker ARB1-8", "chk")
ax.add_patch(FancyBboxPatch((0.15, 0.2), 15.7, 8.2, boxstyle="round,pad=0.02,rounding_size=0.12",
                            facecolor="none", edgecolor="#777", linestyle="--", linewidth=1.0))
ax.text(0.35, 8.15, "cl_marb_tb_env (uvm_env)", fontsize=8, color="#555", style="italic")

# --- agents
apb = box(0.6, 6.2, 2.7, 0.8, "APB agent", "(provided, producer)")
c0 = box(0.6, 5.0, 2.7, 0.8, "SDT agent CIF0", "producer", "new")
c1 = box(0.6, 3.9, 2.7, 0.8, "SDT agent CIF1", "producer", "new")
c2 = box(0.6, 2.8, 2.7, 0.8, "SDT agent CIF2", "producer", "new")
dut = box(5.6, 3.2, 3.2, 3.0, "Memory Arbiter", "mem_arb_wrapper (SV)\nAPB | CIF0-2 (SDT) | MIF (SDT) | CRC (sSDT)", "rtl", 10)
mif = box(11.2, 5.0, 2.9, 0.8, "SDT agent MIF", "consumer, acknowledges", "new")
crc = box(11.2, 3.9, 2.9, 0.8, "sSDT agent CRC", "passive (monitor only)", "new")

# --- checking
refm = box(0.6, 1.0, 2.9, 0.9, "cl_marb_ref_model", "CRC8 of {addr, data}", "new")
scb = box(6.0, 1.0, 3.0, 0.9, "cl_marb_scb", "compares expected / DUT item", "new")
con = box(11.2, 1.0, 3.2, 0.9, "MIF-CRC connector", "2 x analysis fifo -> cl_marb_seq_item", "new")

# --- sequence and configuration flow
arrow(pt(seq, "b"), pt(vsq, "t"))
arrow(pt(test, "r"), pt(cfg, "l"))
arrow((10.3, 7.75), (11.6, 8.6), style="<|-|>")
for a in (apb, c0, c1, c2):
    arrow(pt(vsq, "l"), pt(a, "r"), color="#2a6")
arrow(pt(vsq, "r"), pt(mif, "t"), color="#2a6", rad=-0.15)

# --- agents <-> DUT
arrow(pt(apb, "r"), (5.6, 5.9), style="<|-|>")
arrow(pt(c0, "r"), (5.6, 5.3), style="<|-|>")
arrow(pt(c1, "r"), (5.6, 4.6), style="<|-|>")
arrow(pt(c2, "r"), (5.6, 3.9), style="<|-|>")
arrow((8.8, 5.4), pt(mif, "l"), style="<|-|>")
arrow((8.8, 4.3), pt(crc, "l"))

# --- analysis ports, drawn in the margins so that nothing crosses
elbow([pt(c0, "l"), (0.4, pt(c0, "l")[1]), (0.4, 1.45), pt(refm, "l")])
elbow([pt(c1, "l"), (0.4, pt(c1, "l")[1])], head=False)
elbow([pt(c2, "l"), (0.4, pt(c2, "l")[1])], head=False)
elbow([pt(mif, "r"), (15.1, pt(mif, "r")[1]), (15.1, 1.6), (14.4, 1.6)])
elbow([pt(crc, "r"), (14.75, pt(crc, "r")[1]), (14.75, 1.3), (14.4, 1.3)])
arrow(pt(refm, "r"), pt(scb, "l"), color="#a40")
arrow(pt(con, "l"), pt(scb, "r"), color="#a40")

# --- checkers observe the DUT interfaces
arrow((12.0, 7.0), (8.8, 6.0), ls=":", color="#a00")

ax.text(0.9, 0.5, "CIF0-2 monitors -> ref model", fontsize=7, color="#a40")
ax.text(6.6, 0.5, "scoreboard compare", fontsize=7, color="#a40")
ax.text(11.3, 0.5, "MIF + CRC monitors -> connector", fontsize=7, color="#a40")

# legend
for i, (k, t) in enumerate([("new", "integrated / new"), ("py", "existing or provided"), ("rtl", "DUT"), ("chk", "checkers")]):
    ax.add_patch(FancyBboxPatch((0.4 + i * 3.5, 9.75), 0.35, 0.2, boxstyle="round,pad=0.01", facecolor=COL[k], edgecolor="#333"))
    ax.text(0.85 + i * 3.5, 9.85, t, fontsize=7.5, va="center")

fig.tight_layout()
fig.savefig(sys.argv[1], dpi=130)
print("wrote", sys.argv[1])
