import cocotb
from cocotb.triggers import ClockCycles

from cl_marb_common import MarbMode
from cl_marb_tb_base_seq import cl_marb_tb_base_seq
from uvc.sdt import AccessType


class cl_marb_minimal_seq(cl_marb_tb_base_seq):
    """Minimal virtual sequence: a read and a write in static and in dynamic mode.

    In both modes it also lets all three clients request at the same time, so the
    order of the MIF transactions in the waveform shows the priority of the clients.
    Expected order: static CIF0 -> CIF1 -> CIF2, dynamic (prio 10, 200, 100) CIF1 -> CIF2 -> CIF0.
    """

    def __init__(self, name = "cl_marb_minimal_seq"):
        super().__init__(name)

    async def body(self):
        await super().body()
        dut = cocotb.top

        self.start_mif_responder()

        # Static priority
        await self.configure(enabled = True, mode = MarbMode.STATIC)

        await self.cif_transaction(0, AccessType.WR, addr = 0x10, data = 0xA5)
        await self.cif_transaction(0, AccessType.RD, addr = 0x10)

        await self.cif_all_write(addrs = [0x01, 0x02, 0x03], datas = [0xA0, 0xB1, 0xC2])
        self.sample_register_coverage()

        # Dynamic priority
        await self.configure(enabled = True, mode = MarbMode.DYNAMIC, prios = [10, 200, 100])

        await self.cif_transaction(1, AccessType.WR, addr = 0x20, data = 0x5A)
        await self.cif_transaction(1, AccessType.RD, addr = 0x20)

        await self.cif_all_write(addrs = [0x04, 0x05, 0x06], datas = [0xD3, 0xE4, 0xF5])
        self.sample_register_coverage()

        # Let the last transaction finish on the CRC interface
        await ClockCycles(dut.clk, 5)

        self.stop_mif_responder()
