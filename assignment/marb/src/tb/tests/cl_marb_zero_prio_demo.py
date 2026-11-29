import cocotb
import pyuvm
from cocotb.triggers import ClockCycles, with_timeout

from cl_marb_common import MarbMode
from cl_marb_tb_base_seq import cl_marb_tb_base_seq
from cl_marb_tb_base_test import cl_marb_tb_base_test
from uvc.sdt import AccessType


@pyuvm.test()
class cl_marb_zero_prio_demo(cl_marb_tb_base_test):
    """Demonstrates BUG-1: a client with the dynamic priority 0 is dropped from the priority list.

    The priorities (0, 40, 0) are written correctly and the DUT has sorted them, but the sorting state
    machine of the DUT only inserts a client when its priority is larger than the cleared value 0. CIF2 has
    the priority 0, so the priority list becomes [CIF1, CIF0, CIF0] and CIF2 is never selected: the arbiter
    selects CIF0, which does not request, and puts X on the MIF address. The request of CIF2 is never served.

    The test is expected to FAIL (SDT protocol checker PR2 on the MIF and the timing checker). The name of
    this file does not match cl_marb_*_test.py, so it is not part of the regression. Run it with
        make cl_marb_zero_prio_demo
    """

    def __init__(self, name = "cl_marb_zero_prio_demo", parent = None):
        super().__init__(name, parent)

    async def run_phase(self):
        self.raise_objection()
        await super().run_phase()

        seq = cl_marb_tb_base_seq.create(name = "cl_marb_tb_base_seq")
        seq.cfg = self.marb_tb_env.cfg
        seq.sequencer = self.marb_tb_env.virtual_sequencer
        seq.start_mif_responder()

        # Valid configuration: priorities written while disabled, sorted, then enabled in dynamic mode
        await seq.configure(enabled = True, mode = MarbMode.DYNAMIC, prios = [0, 40, 0])
        await ClockCycles(cocotb.top.clk, 10)

        # Only CIF2 (priority 0) requests
        try:
            await with_timeout(seq.cif_request(2, AccessType.WR, addr = 0x20, data = 0x5A), 2, "us")
            self.logger.info("CIF2 was served")
        except Exception as exc:  # the timeout of with_timeout
            self.logger.error(f"CIF2 was not served within 2 us ({type(exc).__name__})")

        seq.stop_mif_responder()
        self.drop_objection()
