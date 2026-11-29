"""Runs cl_marb_timing_checker against a cycle based Python port of the arbiter RTL.

Run with plain python (no simulator needed): python tools/timing_checker_model_test.py

Not a replacement for the real simulation: it only checks that the checker logic is consistent
with the timing of the RTL (selection at the first edge with a request, ack one cycle after
the MIF request, etc.) and that it catches a broken arbiter.
"""
import random
import sys
import types

import os

TB = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, TB)


# ---- stubs for cocotb --------------------------------------------------------
class Tick:
    def __await__(self):
        yield


cocotb = types.ModuleType("cocotb")
cocotb.start_soon = lambda c: c
triggers = types.ModuleType("cocotb.triggers")
triggers.RisingEdge = lambda s: Tick()
triggers.ReadOnly = lambda: Tick()
utils = types.ModuleType("cocotb.utils")
utils.get_sim_time = lambda unit="ns": 0
sys.modules.update({"cocotb": cocotb, "cocotb.triggers": triggers, "cocotb.utils": utils})

from cl_marb_timing_checker import cl_marb_timing_checker  # noqa: E402


class Sig:
    def __init__(self, v="0"):
        self.value = v


class Vif:
    def __init__(self):
        self.clk = Sig()
        self.rst = Sig("0")
        for n in ("rd", "wr", "ack"):
            setattr(self, n, Sig("0"))
        self.addr = Sig("00000000")
        self.wr_data = Sig("00000000")


class RegModel:
    enable = None
    mode = None
    prio0 = prio1 = prio2 = None


class Cfg:
    dprio_reg_write_delay = 6


def bits(v, w=8):
    return format(v, f"0{w}b")


class Dut:
    """Port of mem_arb.sv + priority_sel.sv at clock cycle level"""

    def __init__(self, broken=False):
        self.state = 0  # 0 IDLE, 1 ACCESS
        self.sel = 0
        self.en = 0
        self.mode = 0
        self.dprio = [0, 0, 0]
        self.sorted = [0, 0, 0]  # sorters after reset
        self.plist = [0, 1, 2]
        self.sort_left = 0
        self.broken = broken

    def write_ctrl(self, en, mode):
        self.en, self.mode = en, mode

    def write_dprio(self, p):
        self.dprio = list(p)
        self.sort_left = 5  # clear + 3 sort cycles + idle

    def edge(self, req, m_ack):
        """Update at a clock edge with the inputs of the cycle before"""
        # priority selector
        new_list = self.plist
        if self.mode == 1:
            if self.sort_left == 0:
                new_list = list(self.sorted)
        else:
            new_list = [0, 1, 2]
        # sorting state machine (finishes with the sorted list)
        if self.sort_left > 0:
            self.sort_left -= 1
            if self.sort_left == 0:
                self.sorted = sorted(range(3), key=lambda c: (-self.dprio[c], c))
        # arbiter
        plist = self.plist
        if self.broken:
            plist = [2, 1, 0]
        lst = 0
        for c in reversed(plist):
            if req[c]:
                lst = c
        sel_list0 = lst
        if self.state == 0:
            new_sel = sel_list0
            if any(req) and not m_ack and self.en:
                self.state = 1
            self.sel = new_sel
        else:
            if m_ack:
                self.state = 0
        self.plist = new_list


def run(seed, broken=False, cycles=4000, abort=False):
    rnd = random.Random(seed)
    cif = [Vif() for _ in range(3)]
    mif = Vif()
    reg = RegModel()
    chk = cl_marb_timing_checker(cif, mif, Cfg())
    chk.reg_model = reg
    dut = Dut(broken)

    coro = chk._run()
    coro.send(None)  # to first RisingEdge

    # TB state
    req = [None] * 3  # (access, addr, data)
    cons_delay = 0
    m_ack = 0
    ack_next = False
    pending_regs = []  # (cycle, fn)
    idle_cfg_cycles = 0
    reg_state = {"configured": False}

    def configure(cycle):
        """Disable, write priorities, wait, enable following the DR06/DR07 rules"""
        mode = rnd.choice([0, 1])
        prios = [rnd.randint(0, 3) * rnd.choice([1, 40]) for _ in range(3)]
        en = rnd.random() < 0.9
        t = cycle
        pending_regs.append((t + 1, lambda: dut.write_ctrl(0, mode)))
        pending_regs.append((t + 3, lambda m=mode: (setattr(reg, "enable", False), setattr(reg, "mode", m))))
        pending_regs.append((t + 4, lambda: dut.write_dprio(prios)))
        pending_regs.append((t + 6, lambda p=prios: (setattr(reg, "prio0", p[0]), setattr(reg, "prio1", p[1]), setattr(reg, "prio2", p[2]))))
        t += 6 + 6
        pending_regs.append((t + 1, lambda e=en, m=mode: dut.write_ctrl(int(e), m)))
        pending_regs.append((t + 3, lambda e=en, m=mode: (setattr(reg, "enable", e), setattr(reg, "mode", m))))
        return t + 3, en

    ready_cycle, enabled = configure(0)
    ready_cycle += 1
    served = 0
    for cycle in range(cycles):
        # ---- apply register writes (TB / APB side)
        for item in [p for p in pending_regs if p[0] == cycle]:
            item[1]()
        # ---- DUT outputs (combinational from state and TB inputs of this cycle)
        rd = [0] * 3
        wr = [0] * 3
        for c in range(3):
            if req[c]:
                if req[c][0] == 0:
                    rd[c] = 1
                else:
                    wr[c] = 1
        # DUT output
        m_rd = m_wr = 0
        c_ack = [0, 0, 0]
        m_addr = m_wdata = 0
        if dut.state == 1:
            s = dut.sel
            m_addr = req[s][1] if req[s] else 0
            if req[s] and req[s][0] == 1:
                m_wr = 1
                m_wdata = req[s][2]
            else:
                m_rd = 1
            c_ack[s] = m_ack
        # ---- drive the checker signals
        for c in range(3):
            cif[c].rd.value = str(rd[c])
            cif[c].wr.value = str(wr[c])
            cif[c].ack.value = str(c_ack[c])
            cif[c].addr.value = bits(req[c][1]) if req[c] else "XXXXXXXX"
            cif[c].wr_data.value = bits(req[c][2]) if (req[c] and req[c][0] == 1) else "XXXXXXXX"
        mif.rd.value, mif.wr.value, mif.ack.value = str(m_rd), str(m_wr), str(m_ack)
        mif.addr.value = bits(m_addr)
        mif.wr_data.value = bits(m_wdata)
        # ---- checker samples (RisingEdge, ReadOnly)
        coro.send(None)
        coro.send(None)
        # ---- next cycle inputs: TB reacts to pre-edge values of this cycle
        # DUT edge
        dut.edge([int(r or w) for r, w in zip(rd, wr)], m_ack)
        # mutation: a client withdraws a request before it was acknowledged
        if abort:
            for c in range(3):
                if req[c] is not None and c_ack[c] == 0 and rnd.random() < 0.05:
                    req[c] = None
        # producers: drop request when they saw ack
        for c in range(3):
            if c_ack[c] == 1:
                req[c] = None
                served += 1
        # consumer: acknowledge one cycle after a request was seen, ack lasts a cycle
        new_ack = 0
        if m_ack:
            new_ack = 0
        elif (m_rd or m_wr) and not ack_next:
            if cons_delay > 0:
                cons_delay -= 1
            else:
                new_ack = 1
        m_ack = new_ack
        if (m_rd or m_wr) is False:
            cons_delay = rnd.randint(0, 3)
        # new requests, only once the configuration is done
        if cycle >= ready_cycle and enabled:
            for c in range(3):
                if req[c] is None and rnd.random() < 0.15:
                    req[c] = (rnd.randint(0, 1), rnd.randint(0, 255), rnd.randint(0, 255))
        # occasional reconfiguration when the bus is idle
        if cycle > ready_cycle and all(r is None for r in req) and dut.state == 0 and m_ack == 0 and rnd.random() < 0.02:
            ready_cycle, enabled = configure(cycle + 1)
            ready_cycle += 1
    return chk, served


if __name__ == "__main__":
    bad = 0
    for seed in range(40):
        chk, served = run(seed)
        if not chk.passed:
            bad += 1
            print("seed", seed, "FAILED", chk.failures)
    print(f"correct arbiter: {40 - bad}/40 seeds pass; checked/unchecked arbitrations in last run:",
          chk.arbitrations_checked, chk.arbitrations_unchecked, "served", served)

    detected = 0
    for seed in range(20):
        chk, served = run(seed, broken=True)
        if not chk.passed:
            detected += 1
    print(f"broken arbiter (reversed priority list): detected in {detected}/20 seeds")

    detected = 0
    for seed in range(20):
        chk, served = run(seed, abort=True)
        if chk.failures["ARB8"] > 0:
            detected += 1
    print(f"aborted requests (DR15): ARB8 detected in {detected}/20 seeds")
