"""Unit checks of the pyvsc/pyuvm parts of the TB (covergroups, constraints, sequence items, ref model). No simulator needed:
    python tools/pyvsc_unit_check.py
"""
import os
import sys
import traceback
import warnings

warnings.simplefilter("ignore")
TB = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, TB)
os.chdir(TB)

results = []


def check(name):
    def deco(fn):
        try:
            fn()
            results.append((name, "OK", ""))
        except Exception as exc:  # noqa: BLE001
            results.append((name, "FAIL", f"{type(exc).__name__}: {exc}"))
            traceback.print_exc()
        return fn
    return deco


import vsc  # noqa: E402


@check("register covergroup: sample, iff guards, cross")
def _():
    from cl_marb_coverage import cl_marb_reg_coverage
    cov = cl_marb_reg_coverage("reg_cov")
    cg = cov.cg
    cov.sample(False, 0, None, None, None)   # disabled
    c0 = cg.get_coverage()
    cov.sample(True, 0, 5, 6, 7)             # enabled static: prios must NOT be sampled
    cov.sample(True, 1, 0, 30, 255)          # enabled dynamic
    rep = vsc.get_coverage_report(details=True)
    print(rep)
    assert "cp_prio0" in rep and "cross_enable_mode" in rep
    # prios only sampled in the dynamic sample: prio0 only bin "min" hit
    p0 = cg.cp_prio0.get_coverage()
    p1 = cg.cp_prio1.get_coverage()
    assert abs(p0 - 20.0) < 1e-6 and abs(p1 - 20.0) < 1e-6, (p0, p1)
    # cross: only enabled rows reachable, 2 of 4 bins max
    assert cg.cross_enable_mode.get_coverage() <= 50.0 + 1e-6


@check("parameter covergroup")
def _():
    from cl_marb_coverage import cl_marb_param_coverage
    cov = cl_marb_param_coverage("p")
    cov.sample(8, 8)
    cov.sample(12, 16)
    assert cov.cg.get_coverage() > 0


@check("SDT UVC covergroup width aware (8 and 12)")
def _():
    from uvc.sdt.cl_sdt_coverage import covergroup_fulltrans
    g8 = covergroup_fulltrans("g8", 8, 8)
    g8.sample(1, 84, 85)
    g8.sample(0, 170, 255)
    g12 = covergroup_fulltrans("g12", 12, 12)
    g12.sample(1, 4095, 0)
    assert g8.get_coverage() > 0 and g12.get_coverage() > 0


@check("random cfg: constraints and max_trans knob")
def _():
    from vseqs.cl_marb_random_seq import cl_marb_random_cfg
    c = cl_marb_random_cfg()
    seen_dis = seen_dyn = False
    for _ in range(300):
        c.randomize()
        assert int(c.n_cif0) <= 10 and int(c.n_cif1) <= 10 and int(c.n_cif2) <= 10
        if int(c.enable) == 0:
            seen_dis = True
            assert int(c.n_cif0) == int(c.n_cif1) == int(c.n_cif2) == 0
        seen_dyn |= int(c.mode) == 1
    assert seen_dis and seen_dyn
    c.max_trans = 3
    for _ in range(100):
        c.randomize()
        assert int(c.n_cif0) <= 3 and int(c.n_cif1) <= 3 and int(c.n_cif2) <= 3, (int(c.n_cif0), int(c.n_cif1), int(c.n_cif2))


@check("random seq: construct, randomize, randomize_with")
def _():
    from vseqs.cl_marb_random_seq import cl_marb_random_seq
    s = cl_marb_random_seq("rs")
    s.randomize()
    assert 1 <= int(s.num_configs) <= 10
    with s.randomize_with() as it:
        it.num_configs == 40
    assert int(s.num_configs) == 40
    s.max_trans = 20


@check("marb seq item: eq, clone, str")
def _():
    from cl_marb_seq_item import cl_marb_seq_item
    a = cl_marb_seq_item("a")
    a.access, a.addr, a.data, a.crc = 1, 0x12, 0x34, 0x56
    b = a.clone()
    assert a == b, (str(a), str(b))
    b.crc = 0x57
    assert a != b
    print(str(a))


@check("ref model: write -> analysis port item with CRC")
def _():
    from cl_marb_ref_model import cl_marb_ref_model, crc8
    from uvc.sdt import cl_sdt_seq_item
    m = cl_marb_ref_model("rm", None)
    m.addr_width = m.data_width = 8
    got = []
    m.ap.write = lambda item: got.append(item)
    it = cl_sdt_seq_item("i", addr_width=8, data_width=8)
    it.access, it.addr, it.data = 0, 0x01, 0xCB
    m.write(it)
    assert len(got) == 1
    assert int(got[0].crc) == 0x6A == crc8(1, 0xCB), int(got[0].crc)
    assert int(got[0].addr) == 1 and int(got[0].data) == 0xCB


@check("tb config object")
def _():
    from cl_marb_tb_config import cl_marb_tb_config
    cfg = cl_marb_tb_config.create(name="cfg")
    assert cfg.sdt_cif1_cfg.ADDR_WIDTH == 8 and cfg.sdt_mif_cfg.DATA_WIDTH == 8
    cfg.set_widths(12, 16)
    assert cfg.sdt_cif2_cfg.ADDR_WIDTH == 12 and cfg.sdt_mif_cfg.DATA_WIDTH == 16
    assert len(cfg.cif_cfgs) == 3


@check("SDT single seq / count seq: set fields, randomize_with count")
def _():
    from uvc.sdt import AccessType, cl_sdt_count_seq, cl_sdt_single_seq
    from pyuvm import uvm_factory
    from uvc.sdt import cl_sdt_seq_item, sdt_change_width
    uvm_factory().set_type_override_by_type(cl_sdt_seq_item, sdt_change_width(8, 8))
    s = cl_sdt_single_seq("single")
    s.s_item.access = int(AccessType.WR)
    s.s_item.addr = 0x10
    s.s_item.data = 0xA5
    assert int(s.s_item.access) == 1 and int(s.s_item.addr) == 0x10 and int(s.s_item.data) == 0xA5
    c = cl_sdt_count_seq("count")
    with c.randomize_with() as it:
        it.count == 7
    assert int(c.count) == 7


@check("base seq: construct (covergroup instance inside a sequence)")
def _():
    from cl_marb_tb_base_seq import cl_marb_tb_base_seq
    s = cl_marb_tb_base_seq("b")
    assert s.register_covergroup is not None


print()
for name, status, msg in results:
    print(f"{status:5s} {name} {msg}")
print(sum(r[1] == "OK" for r in results), "of", len(results), "ok")
