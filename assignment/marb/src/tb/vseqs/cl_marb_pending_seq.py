import cocotb
from cocotb.triggers import ClockCycles, Combine

from cl_marb_common import MarbMode
from cl_marb_tb_base_seq import cl_marb_tb_base_seq
from uvc.sdt import AccessType


class cl_marb_pending_seq(cl_marb_tb_base_seq):
    """Requests which are issued while the arbiter is disabled.

    A request can not be aborted (DR15): it has to stay pending while the arbiter is disabled (nothing
    is acknowledged, DR06) and has to be completed with an acknowledge when the arbiter is enabled. This
    is done in static and in dynamic mode. The timing checker checks that the requests are not aborted (ARB8),
    that the MIF is not accessed while disabled (ARB5) and the order of the arbitration (ARB1).
    """

    def __init__(self, name = "cl_marb_pending_seq"):
        super().__init__(name)

    async def pending_requests(self, mode, prios):
        dut = cocotb.top

        await self.configure(enabled = False, mode = mode, prios = prios)

        tasks = [
            self.cif_request(cif, AccessType.WR, addr = 0x60 + cif, data = 0xE0 + cif)
            for cif in range(3)
        ]

        # Nothing is acknowledged while the arbiter is disabled
        await ClockCycles(dut.clk, 20)
        assert not any(task.done() for task in tasks), "A request was acknowledged while the arbiter was disabled"

        # Enable the arbiter, the pending requests have to be completed
        await self.sequencer.write_ctrl_reg(enabled = True, mode = mode)
        await Combine(*tasks)
        await self.check_registers()
        self.sample_register_coverage()

    async def body(self):
        await super().body()

        self.start_mif_responder()

        await self.pending_requests(MarbMode.STATIC, prios = None)
        await self.pending_requests(MarbMode.DYNAMIC, prios = [40, 10, 90])

        await ClockCycles(cocotb.top.clk, 5)
        self.stop_mif_responder()
