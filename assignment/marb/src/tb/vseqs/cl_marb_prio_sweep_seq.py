import cocotb
from cocotb.triggers import ClockCycles

from cl_marb_common import MarbMode
from cl_marb_tb_base_seq import cl_marb_tb_base_seq

# Priorities (prio0, prio1, prio2) of the dynamic mode configurations.
# The priority 0 is only used for CIF0: the DUT drops a client with the priority 0 from its priority list
# (BUG-1, see cl_marb_zero_prio_demo), except for CIF0 whose entry is the cleared value of the sorters.
PRIO_SWEEP = [
    # All six strict orderings of the clients
    (30, 20, 10), (30, 10, 20), (20, 30, 10), (10, 30, 20), (20, 10, 30), (10, 20, 30),
    # Ties between two or three clients, resolved in the order CIF0, CIF1, CIF2
    (5, 5, 5), (7, 7, 3), (3, 7, 7), (9, 2, 9), (1, 1, 1), (255, 255, 255),
    # Together these configurations visit all value ranges of each priority (min only for CIF0)
    (0, 30, 100), (30, 100, 200), (100, 200, 255), (200, 255, 60), (255, 70, 30),
]


class cl_marb_prio_sweep_seq(cl_marb_tb_base_seq):
    """Directed sequence which covers the register configurations.

    For each configuration all clients request access at the same time, so the arbitration
    order is checked by the timing checker. The register coverage is sampled once per configuration
    after the stimuli.
    """

    def __init__(self, name = "cl_marb_prio_sweep_seq"):
        super().__init__(name)

    async def body(self):
        await super().body()

        self.start_mif_responder()

        # Arbiter disabled, in both modes
        for mode in (MarbMode.STATIC, MarbMode.DYNAMIC):
            await self.configure(enabled = False, mode = mode)
            await ClockCycles(cocotb.top.clk, 5)
            self.sample_register_coverage()

        # Static priority
        await self.configure(enabled = True, mode = MarbMode.STATIC)
        await self.cif_all_write(addrs = [0x11, 0x22, 0x33], datas = [0x01, 0x02, 0x03])
        self.sample_register_coverage()

        # Dynamic priority
        for prios in PRIO_SWEEP:
            await self.configure(enabled = True, mode = MarbMode.DYNAMIC, prios = list(prios))
            await self.cif_all_write(addrs = [0x40, 0x41, 0x42], datas = [0xAA, 0xBB, 0xCC])
            self.sample_register_coverage()

        # Back to static priority, now with the written priorities
        await self.configure(enabled = True, mode = MarbMode.STATIC)
        await self.cif_all_write(addrs = [0x51, 0x52, 0x53], datas = [0x0A, 0x0B, 0x0C])
        self.sample_register_coverage()

        await ClockCycles(cocotb.top.clk, 5)
        self.stop_mif_responder()
