import cocotb
import pyuvm
from cocotb.handle import Force, Release
from cocotb.triggers import ClockCycles
from cocotb.types import LogicArray

from cl_marb_tb_base_test import cl_marb_tb_base_test


@pyuvm.test()
class cl_marb_neg_test(cl_marb_tb_base_test):
    """Negative test of two checkers which no other test exercises.

    1. ARB8 of the timing checker (a request must not be aborted): CIF2 requests and withdraws the request before
       it is acknowledged. The arbiter stays disabled so that the request has no effect on the DUT.
    2. PR3 of the sSDT checker of the CRC interface (data must be 0 when valid is low): the crc_data output of the
       DUT is forced to a non-zero value while crc_valid is low.

    Both violations must be reported. The checker results are reset at the end, as the violations are intended."""

    def __init__(self, name = "cl_marb_neg_test", parent = None):
        super().__init__(name, parent)

    async def run_phase(self):
        self.raise_objection()
        await super().run_phase()

        dut            = cocotb.top
        env            = self.marb_tb_env
        timing_checker = env.timing_checker
        ssdt_check     = env.assert_check_ssdt

        await ClockCycles(dut.clk, 3)

        # ARB8: request of CIF2 is withdrawn before the acknowledge
        assert timing_checker.failures["ARB8"] == 0, "Unexpected ARB8 failure"
        dut.c2_wr.value      = 1
        dut.c2_addr.value    = 0x44
        dut.c2_wr_data.value = 0x55
        await ClockCycles(dut.clk, 3)
        dut.c2_wr.value      = 0
        dut.c2_addr.value    = LogicArray("X" * 8)
        dut.c2_wr_data.value = LogicArray("X" * 8)
        await ClockCycles(dut.clk, 3)
        assert timing_checker.failures["ARB8"] > 0, "ARB8 violation was not detected"

        # sSDT PR3: data of the CRC interface is not 0 while valid is low
        assert ssdt_check.passed, "Unexpected sSDT failure"
        dut.crc_data.value = Force(0x5A)
        await ClockCycles(dut.clk, 3)
        dut.crc_data.value = Release()
        await ClockCycles(dut.clk, 2)
        assert not ssdt_check.passed, "sSDT PR3 violation was not detected"

        # Reset the results as the violations are intended
        ssdt_check.passed = True
        timing_checker.passed = True
        for requirement in timing_checker.failures:
            timing_checker.failures[requirement] = 0

        self.drop_objection()
