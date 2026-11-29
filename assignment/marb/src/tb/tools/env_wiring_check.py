"""Builds the UVM hierarchy against a fake DUT and runs build + connect phases (ConfigDB, factory, analysis port wiring). No simulator needed:
    python tools/env_wiring_check.py
"""
"""Builds the UVM hierarchy of the MARB TB against a fake DUT and runs build + connect phases manually."""
import os
import sys
import warnings

warnings.simplefilter("ignore")
TB = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, TB)
os.chdir(TB)

import cocotb  # noqa: E402


class Sig:
    def __init__(self, name, value="0"):
        self.name = name
        self.value = value

    def __len__(self):
        return 8


class FakeDut:
    ADDR_WIDTH = Sig("ADDR_WIDTH", 8)
    DATA_WIDTH = Sig("DATA_WIDTH", 8)

    def __getattr__(self, name):
        sig = Sig(name)
        setattr(self, name, sig)
        return sig


fake = FakeDut()
cocotb.top = fake

from pyuvm import uvm_root  # noqa: E402

import cl_marb_tb_base_test as base  # noqa: E402
from tests import cl_marb_minimal_test as t  # noqa: E402

test_cls = t.cl_marb_minimal_test
# the pyuvm.test() decorator wraps the class; get the plain class
test_cls = getattr(test_cls, "__wrapped__", test_cls)

test = test_cls("uvm_test_top", None)


def walk(comp):
    yield comp
    for child in comp.get_children():
        yield from walk(child)


def phase(fn):
    for c in walk(test):
        getattr(c, fn)()


def build_topdown(comp):
    comp.build_phase()
    for child in list(comp.get_children()):
        build_topdown(child)


build_topdown(test)
names = [c.get_full_name() for c in walk(test)]
print("components:", len(names))
for n in names:
    print("  ", n)
phase("connect_phase")
print("build + connect phases OK")

env = test.marb_tb_env
assert len(env.sdt_cif_agents) == 3
assert env.virtual_sequencer.sdt_producer1_agent_sequencer is env.sdt_cif_agents[1].sequencer
assert env.virtual_sequencer.sdt_consumer_agent_sequencer is env.sdt_mif_agent.sequencer
assert env.timing_checker.reg_model is env.reg_model
for d in (a.driver for a in env.sdt_cif_agents + [env.sdt_mif_agent]):
    assert d.cfg is not None and d.vif is not None
assert env.ssdt_crc_agent.sequencer is None
print("wiring assertions OK")
print("CIF interface widths:", [i.ADDR_WIDTH for i in test.sdt_cif_ifs], "param cov sampled:", test.param_coverage is not None)
