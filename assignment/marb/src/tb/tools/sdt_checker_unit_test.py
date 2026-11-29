"""Checks if_sdt_assert_check (PR1-PR5) with stepped fake signals. No simulator needed:
    python tools/sdt_checker_unit_test.py
"""
import os
import sys
import types

TB = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, TB)


class Tick:
    def __await__(self):
        yield


tasks = []
cocotb = types.ModuleType("cocotb")
cocotb.start_soon = lambda coro: tasks.append(coro)
triggers = types.ModuleType("cocotb.triggers")
triggers.RisingEdge = lambda s: Tick()
triggers.ReadOnly = lambda: Tick()
utils = types.ModuleType("cocotb.utils")
utils.get_sim_time = lambda unit="ns": 0
sys.modules.update({"cocotb": cocotb, "cocotb.triggers": triggers, "cocotb.utils": utils})

# import the module file directly, the uvc package needs the real cocotb/pyuvm
import importlib.util  # noqa: E402

spec = importlib.util.spec_from_file_location("sdt_if_assertions", os.path.join(TB, "uvc", "sdt", "sdt_if_assertions.py"))
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)


class Sig:
    def __init__(self, v):
        self.value = v


class Vif:
    def __init__(self):
        self.clk = Sig("0")
        self.rst = Sig("0")
        self.rd, self.wr, self.ack = Sig("0"), Sig("0"), Sig("0")
        self.addr, self.wr_data, self.rd_data = Sig("00000000"), Sig("00000000"), Sig("00000000")


def run(cycles):
    """cycles: list of dicts of signal values, one per clock cycle. Returns the checker"""
    tasks.clear()
    vif = Vif()
    chk = mod.if_sdt_assert_check(vif, "unit")
    chk.check_assertions()
    for t in tasks:
        t.send(None)
    for values in cycles:
        for name, value in values.items():
            getattr(vif, name).value = value
        for t in tasks:
            t.send(None)  # RisingEdge
            t.send(None)  # ReadOnly
    return chk


X = "XXXXXXXX"
legal = [
    {"rd": "0", "wr": "0", "addr": X, "wr_data": X, "ack": "0", "rd_data": X},          # idle values of a producer
    {"rd": "1", "wr": "0", "addr": "00000101", "ack": "0"},                              # read request
    {"rd": "1", "ack": "1", "rd_data": "10101010"},                                      # read ack
    {"rd": "0", "ack": "0", "rd_data": X},
    {"wr": "1", "addr": "00000110", "wr_data": "11110000"},                              # write request
    {"wr": "1", "ack": "1"},                                                             # write ack
    {"wr": "0", "ack": "0", "addr": X, "wr_data": X},
]
cases = [
    ("legal traffic, idle X values", legal, set()),
    ("PR1 rd and wr", [{"rd": "1", "wr": "1", "addr": "00000001", "wr_data": "00000001"}], {"PR1"}),
    ("PR2 addr X on read", [{"rd": "1", "wr": "0", "addr": X}], {"PR2"}),
    ("PR3 wr_data X on write", [{"rd": "0", "wr": "1", "addr": "00000001", "wr_data": X}], {"PR3"}),
    ("PR4 ack without request", [{"rd": "0", "wr": "0", "addr": X, "ack": "1"}], {"PR4"}),
    ("PR5 rd_data X on read ack", [{"rd": "1", "wr": "0", "addr": "00000001", "ack": "1", "rd_data": X}], {"PR5"}),
    ("PR5 not checked on write ack", [{"rd": "0", "wr": "1", "addr": "00000001", "wr_data": "00000001", "ack": "1", "rd_data": X}], set()),
    ("reset: nothing checked", [{"rst": "1", "rd": "1", "wr": "1", "addr": X}], set()),
]

bad = 0
for name, cycles, expected in cases:
    chk = run(cycles)
    got = {k for k, v in chk.failures.items() if v}
    ok = got == expected and chk.passed == (not expected)
    bad += not ok
    print(("OK   " if ok else "FAIL ") + f"{name}: failed {sorted(got)}, expected {sorted(expected)}")
print("all ok" if not bad else f"{bad} failed")
sys.exit(1 if bad else 0)
