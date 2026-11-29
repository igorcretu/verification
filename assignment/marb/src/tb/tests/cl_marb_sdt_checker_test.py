import cocotb
import pyuvm
from cocotb.handle import Force, Release
from cocotb.triggers import ClockCycles
from cocotb.types import LogicArray

from cl_marb_tb_base_test import cl_marb_tb_base_test


@pyuvm.test()
class cl_marb_sdt_checker_test(cl_marb_tb_base_test):
    """Verifies that the SDT protocol checkers detect protocol violations.

    The arbiter stays disabled, so the violations on CIF1 have no effect on the DUT. Each
    violation has to be reported by its checker. The checker results are reset at the end,
    as the violations are intended.

    PR5 (rd_data valid during a read ack) is not tested here: the SDT monitor reads rd_data
    when it sees the acknowledge of a request and would fail on an X value."""

    def __init__(self, name = "cl_marb_sdt_checker_test", parent = None):
        super().__init__(name, parent)

    async def run_phase(self):
        self.raise_objection()
        await super().run_phase()

        dut   = cocotb.top
        check = self.marb_tb_env.assert_check_sdt[1]
        x8    = LogicArray("X" * 8)

        await ClockCycles(dut.clk, 3)

        # PR1: rd and wr asserted at the same time (valid address and data)
        dut.c1_rd.value      = 1
        dut.c1_wr.value      = 1
        dut.c1_addr.value    = 0x12
        dut.c1_wr_data.value = 0x34
        await ClockCycles(dut.clk, 3)
        dut.c1_rd.value = 0
        dut.c1_wr.value = 0
        await ClockCycles(dut.clk, 2)
        assert check.failures["PR1"] > 0, "PR1 violation was not detected"
        assert check.failures["PR2"] == 0 and check.failures["PR3"] == 0, "Unexpected PR2/PR3 failure"

        # PR2: read with address X
        dut.c1_rd.value   = 1
        dut.c1_addr.value = x8
        await ClockCycles(dut.clk, 3)
        dut.c1_rd.value = 0
        await ClockCycles(dut.clk, 2)
        assert check.failures["PR2"] > 0, "PR2 violation was not detected"
        assert check.failures["PR3"] == 0, "Unexpected PR3 failure"

        # PR3: write with write data X
        dut.c1_wr.value      = 1
        dut.c1_addr.value    = 0x12
        dut.c1_wr_data.value = x8
        await ClockCycles(dut.clk, 3)
        dut.c1_wr.value = 0
        await ClockCycles(dut.clk, 2)
        assert check.failures["PR3"] > 0, "PR3 violation was not detected"

        # PR4: ack without rd or wr (the ack output of the DUT is forced)
        assert check.failures["PR4"] == 0, "Unexpected PR4 failure"
        dut.c1_ack.value = Force(1)
        await ClockCycles(dut.clk, 3)
        dut.c1_ack.value = Release()
        await ClockCycles(dut.clk, 2)
        assert check.failures["PR4"] > 0, "PR4 violation was not detected"

        # Reset the results as the violations are intended. The forced ack is also seen by the timing checker.
        check.passed = True
        for requirement in check.failures:
            check.failures[requirement] = 0
        timing_checker = self.marb_tb_env.timing_checker
        timing_checker.passed = True
        for requirement in timing_checker.failures:
            timing_checker.failures[requirement] = 0

        self.drop_objection()
