"""Functional coverage of the Memory Arbiter register configuration"""

import vsc


@vsc.covergroup
class covergroup_marb_reg:
    """Covergroup for the control and dynamic priority register.

    Sampled once per register configuration, after the stimuli of the configuration is run.
    cp_mode is only sampled when the arbiter is enabled, the priorities only when it is enabled
    in dynamic mode. The guard of the priorities is given by the sample argument dyn_en.
    """

    def __init__(self, name):
        self.options.name = name

        self.with_sample(
            enable = vsc.bit_t(1),
            mode   = vsc.bit_t(2),
            prio0  = vsc.bit_t(8),
            prio1  = vsc.bit_t(8),
            prio2  = vsc.bit_t(8),
            dyn_en = vsc.bit_t(1),
        )

        self.cp_enable = vsc.coverpoint(self.enable, bins = {
            "disabled" : vsc.bin(0),
            "enabled"  : vsc.bin(1),
        })

        self.cp_mode = vsc.coverpoint(self.mode, iff = (self.enable == 1), bins = {
            "static"  : vsc.bin(0),
            "dynamic" : vsc.bin(1),
        })

        self.cp_prio0 = vsc.coverpoint(self.prio0, iff = (self.dyn_en == 1), bins = {
            "min"  : vsc.bin(0),
            "low"  : vsc.bin([1, 63]),
            "mid"  : vsc.bin([64, 191]),
            "high" : vsc.bin([192, 254]),
            "max"  : vsc.bin(255),
        })

        self.cp_prio1 = vsc.coverpoint(self.prio1, iff = (self.dyn_en == 1), bins = {
            "min"  : vsc.bin(0),
            "low"  : vsc.bin([1, 63]),
            "mid"  : vsc.bin([64, 191]),
            "high" : vsc.bin([192, 254]),
            "max"  : vsc.bin(255),
        })

        self.cp_prio2 = vsc.coverpoint(self.prio2, iff = (self.dyn_en == 1), bins = {
            "min"  : vsc.bin(0),
            "low"  : vsc.bin([1, 63]),
            "mid"  : vsc.bin([64, 191]),
            "high" : vsc.bin([192, 254]),
            "max"  : vsc.bin(255),
        })

        self.cross_enable_mode = vsc.cross([self.cp_enable, self.cp_mode])


class cl_marb_reg_coverage:
    """Register coverage, samples the values of the register model.

    Wrapper around the covergroup to derive the guard of the priority coverpoints and to
    handle registers which have not been written yet (reset value 0)."""

    def __init__(self, name = "register_covergroup"):
        self.cg = covergroup_marb_reg(name)

    def sample(self, enable, mode, prio0, prio1, prio2):
        enable = int(bool(enable))
        mode   = int(mode or 0)
        self.cg.sample(
            enable,
            mode,
            int(prio0 or 0),
            int(prio1 or 0),
            int(prio2 or 0),
            int(enable == 1 and mode == 1),
        )

    def sample_reg_model(self, reg_model):
        self.sample(reg_model.enable, reg_model.mode, reg_model.prio0, reg_model.prio1, reg_model.prio2)


@vsc.covergroup
class covergroup_marb_param:
    """Covergroup for the parameters of the DUT, sampled once per simulation.

    The parameters are static in a simulation, so the bins are closed by running the regression with
    different parameter values (make ADDR_WIDTH=<value> DATA_WIDTH=<value> <test>) and merging the coverage."""

    def __init__(self, name):
        self.options.name = name

        self.with_sample(
            addr_width = vsc.bit_t(8),
            data_width = vsc.bit_t(8),
        )

        self.cp_addr_width = vsc.coverpoint(self.addr_width, bins = {
            "small"   : vsc.bin([2, 7]),
            "default" : vsc.bin(8),
            "large"   : vsc.bin([9, 32]),
        })

        self.cp_data_width = vsc.coverpoint(self.data_width, bins = {
            "small"   : vsc.bin([2, 7]),
            "default" : vsc.bin(8),
            "large"   : vsc.bin([9, 32]),
        })

        self.cross_widths = vsc.cross([self.cp_addr_width, self.cp_data_width])


class cl_marb_param_coverage:
    """Parameter coverage, wrapper for the covergroup"""

    def __init__(self, name = "param_covergroup"):
        self.cg = covergroup_marb_param(name)

    def sample(self, addr_width, data_width):
        self.cg.sample(int(addr_width), int(data_width))
