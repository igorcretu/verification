"""Plots waveforms of the Memory Arbiter from a VCD file (needs matplotlib).

    python tools/plot_waves.py <vcd file> <output directory>

The VCD is produced by the testbench when the simulator is run with VCD output instead of FST:
    make cl_marb_minimal_test FST=-vcd          (the file is sim_build/mem_arb_wrapper.fst, but it is a VCD)

Writes three figures: the complete run and one zoom for each burst where all three clients request at the same
time (static priority first, dynamic priority second). The rows "priority list" are the internal priority list
of the arbiter: entry 0 is the client with the highest priority.
"""
import os
import sys

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402


def read_vcd(path):
    """Returns {full name: (width, [(time_ns, value string), ...])}"""
    ids = {}
    scope = []
    signals = {}
    t = 0
    with open(path, encoding="utf-8", errors="replace") as f:
        header = True
        for line in f:
            line = line.strip()
            if header:
                if line.startswith("$scope"):
                    scope.append(line.split()[2])
                elif line.startswith("$upscope"):
                    scope.pop()
                elif line.startswith("$var"):
                    parts = line.split()
                    width, ident, name = int(parts[2]), parts[3], parts[4]
                    full = ".".join(scope + [name])
                    ids.setdefault(ident, []).append(full)
                    signals.setdefault(full, (width, []))
                elif line.startswith("$enddefinitions"):
                    header = False
                continue
            if not line or line[0] in "$":
                continue
            if line[0] == "#":
                t = int(line[1:]) / 1000.0  # ps -> ns
            elif line[0] == "b":
                value, ident = line[1:].split()
                for full in ids.get(ident, []):
                    signals[full][1].append((t, value))
            else:
                value, ident = line[0], line[1:]
                for full in ids.get(ident, []):
                    signals[full][1].append((t, value))
    return signals


def value_at(sig, t):
    last = None
    for ts, v in sig[1]:
        if ts > t:
            break
        last = v
    return last


def to_int(v):
    try:
        return int(v, 2)
    except (TypeError, ValueError):
        return None


def draw_bit(ax, sig, t0, t1, color="tab:blue"):
    xs, ys = [t0], [to_int(value_at(sig, t0)) or 0]
    for ts, v in sig[1]:
        if t0 < ts <= t1:
            xs.append(ts)
            ys.append(to_int(v) if to_int(v) is not None else 0)
    xs.append(t1)
    ys.append(ys[-1])
    ax.step(xs, ys, where="post", color=color, linewidth=1.3)
    ax.set_ylim(-0.3, 1.5)
    ax.set_yticks([])


def draw_bus(ax, sig, t0, t1, fmt="{:02x}", color="tab:green"):
    changes = [(t0, value_at(sig, t0))] + [(ts, v) for ts, v in sig[1] if t0 < ts <= t1]
    for i, (ts, v) in enumerate(changes):
        te = changes[i + 1][0] if i + 1 < len(changes) else t1
        n = to_int(v)
        text = "x" if n is None else fmt.format(n)
        ax.fill_between([ts, te], 0, 1, facecolor="white", edgecolor=color, linewidth=1.0)
        if te - ts > (t1 - t0) / 70:
            ax.text((ts + te) / 2, 0.5, text, ha="center", va="center", fontsize=7)
    ax.set_ylim(-0.1, 1.1)
    ax.set_yticks([])


def plot(signals, t0, t1, title, path):
    top = "mem_arb_wrapper."
    core = top + "mem_arb_i."

    def s(name):
        return signals[name]

    rows = [
        ("rst", "bit", top + "rst"),
        ("APB sel", "bit", top + "conf_sel"),
        ("APB wr", "bit", top + "conf_wr"),
        ("ctrl reg", "bus", core + "ctrl_reg"),
        ("CIF0 wr", "bit", top + "c0_wr"),
        ("CIF0 ack", "bit", top + "c0_ack"),
        ("CIF1 wr", "bit", top + "c1_wr"),
        ("CIF1 ack", "bit", top + "c1_ack"),
        ("CIF2 wr", "bit", top + "c2_wr"),
        ("CIF2 ack", "bit", top + "c2_ack"),
        ("priority list [0]", "bus1", core + "prio_list0"),
        ("priority list [1]", "bus1", core + "prio_list1"),
        ("priority list [2]", "bus1", core + "prio_list2"),
        ("MIF wr", "bit", top + "m_wr"),
        ("MIF rd", "bit", top + "m_rd"),
        ("MIF ack", "bit", top + "m_ack"),
        ("MIF addr", "bus", top + "m_addr"),
        ("CRC valid", "bit", top + "crc_valid"),
        ("CRC data", "bus", top + "crc_data"),
    ]
    rows = [r for r in rows if r[2] in signals]

    fig, axes = plt.subplots(len(rows), 1, figsize=(13, 0.42 * len(rows) + 1.0), sharex=True)
    for ax, (label, kind, name) in zip(axes, rows):
        sig = s(name)
        color = "tab:red" if "ack" in label else "tab:blue"
        if kind == "bit":
            draw_bit(ax, sig, t0, t1, color)
        elif kind == "bus1":
            draw_bus(ax, sig, t0, t1, fmt="CIF{}", color="tab:purple")
        else:
            draw_bus(ax, sig, t0, t1, fmt="{:02x}" if "ctrl" not in label else "{:x}")
        ax.set_ylabel(label, rotation=0, ha="right", va="center", fontsize=8)
        for side in ("top", "right"):
            ax.spines[side].set_visible(False)
    axes[-1].set_xlim(t0, t1)
    axes[-1].set_xlabel("time [ns]")
    fig.suptitle(title, fontsize=11)
    fig.tight_layout(rect=(0, 0, 1, 0.97))
    fig.savefig(path, dpi=130)
    plt.close(fig)
    print("wrote", path)


def bursts(signals):
    """Time windows where all three clients request at the same time"""
    top = "mem_arb_wrapper."
    times = sorted({ts for n in ("c0_wr", "c1_wr", "c2_wr") for ts, _ in signals[top + n][1]})
    out, start = [], None
    for ts in times:
        n = sum(1 for c in "012" if value_at(signals[top + f"c{c}_wr"], ts) == "1")
        if n == 3 and start is None:
            start = ts
        if start is not None and n < 3 and ts > start:
            out.append((start, ts))
            start = None
    return out


def main():
    vcd, out = sys.argv[1], sys.argv[2]
    os.makedirs(out, exist_ok=True)
    signals = read_vcd(vcd)
    end = max(ts for _, (_, ch) in signals.items() for ts, _ in ch)
    plot(signals, 0, end, "cl_marb_minimal_test: complete run", os.path.join(out, "wave_minimal_full.png"))
    found = bursts(signals)
    names = ["static priority (expected order CIF0, CIF1, CIF2)", "dynamic priority 10/200/100 (expected order CIF1, CIF2, CIF0)"]
    files = ["wave_static_burst.png", "wave_dynamic_burst.png"]
    for (b0, b1), name, fn in zip(found[:2], names, files):
        plot(signals, max(0, b0 - 8), min(end, b1 + 34), f"All three clients request at the same time: {name}", os.path.join(out, fn))


if __name__ == "__main__":
    main()
