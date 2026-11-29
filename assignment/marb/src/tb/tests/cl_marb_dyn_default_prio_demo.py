import cocotb
import pyuvm
from cocotb.triggers import ClockCycles, with_timeout

from cl_marb_common import MarbMode
from cl_marb_tb_base_seq import cl_marb_tb_base_seq
from cl_marb_tb_base_test import cl_marb_tb_base_test
from uvc.sdt import AccessType


@pyuvm.test()
class cl_marb_dyn_default_prio_demo(cl_marb_tb_base_test):
    """Demonstrates a finding of the verification: dynamic mode without writing the priorities.

    The design requirements say that the default priority of all clients is 0 and that clients with
    the same priority are served in the order CIF0, CIF1, CIF2 (DR09). In the RTL, the priority list
    of the dynamic mode is only loaded by the sorting state machine, which only starts when the dynamic
    priority register is written. After a reset the sorters hold client 0 in every position, so in
    dynamic mode without a register write only client 0 is ever selected.

    Here only CIF1 requests access. The test is expected to FAIL: the timing checker reports that the
    wrong client is acknowledged (and CIF1 is never served).

    The name of this file does not match cl_marb_*_test.py, so it is not part of the regression. Run it with
        make cl_marb_dyn_default_prio_demo
    """

    def __init__(self, name = "cl_marb_dyn_default_prio_demo", parent = None):
        super().__init__(name, parent)

    async def run_phase(self):
        self.raise_objection()
        await super().run_phase()

        seq = cl_marb_tb_base_seq.create(name = "cl_marb_tb_base_seq")
        seq.cfg = self.marb_tb_env.cfg
        seq.sequencer = self.marb_tb_env.virtual_sequencer
        seq.start_mif_responder()

        # Enable dynamic mode without writing the dynamic priority register
        await self.marb_tb_env.virtual_sequencer.write_ctrl_reg(enabled = True, mode = MarbMode.DYNAMIC)
        await ClockCycles(cocotb.top.clk, 10)

        try:
            await with_timeout(seq.cif_request(1, AccessType.WR, addr = 0x20, data = 0x5A), 2, "us")
            self.logger.info("CIF1 was served")
        except Exception as exc:  # the timeout of with_timeout
            self.logger.error(f"CIF1 was not served within 2 us ({type(exc).__name__})")

        seq.stop_mif_responder()
        self.drop_objection()
