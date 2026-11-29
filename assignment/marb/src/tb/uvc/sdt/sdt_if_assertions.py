""" SDT interface assertions wrapper

Implements the protocol requirements of the SyoSil Data Transfer protocol:

    PR1: Single request requirement: asserting rd and wr at the same time is illegal
    PR2: Address validity requirement: when rd or wr is asserted, then addr must not be X
    PR3: Write data validity requirement: when wr is asserted, then wr_data must not be X
    PR4: Ack validity requirement: when ack is asserted either wr or rd has to be high
    PR5: Read data validity requirement: rd_data must be valid while ack is high during a read request

The checks are sampled synchronously to the rising edge of clk and are only active
while reset is deasserted. The checker works for both the producer and the consumer
side of the protocol as it only observes the signals.
"""

import cocotb
from cocotb.triggers import ReadOnly, RisingEdge
from cocotb.utils import get_sim_time


def _is_known(signal):
    """True if all bits of the signal are 0 or 1 (no X or Z)"""
    return all(bit in "01" for bit in str(signal.value))


def _is_high(signal):
    """True if the (single bit) signal is 1"""
    return str(signal.value) == "1"


class if_sdt_assert_check:

    def __init__(self, vif = None, name = "if_sdt_assert_check"):

        self.name = name

        self.vif = vif

        # Set as false if any assertion fail
        self.passed = True

        # Number of times each assertion failed
        self.failures = {f"PR{i}": 0 for i in range(1, 6)}

    def check_assertions(self):
        """Starts all assertions as parallel coroutines, returns immediately"""
        cocotb.start_soon(self.single_request())
        cocotb.start_soon(self.addr_valid())
        cocotb.start_soon(self.wr_data_valid())
        cocotb.start_soon(self.ack_valid())
        cocotb.start_soon(self.rd_data_valid())

    def _fail(self, requirement, msg):
        self.passed = False
        self.failures[requirement] += 1
        print(f"[{self.name}] {requirement} violated at {get_sim_time('ns')} ns: {msg}")

    async def _sample(self):
        """Waits for the next sample point. Returns True if the sample is outside of reset"""
        await RisingEdge(self.vif.clk)
        await ReadOnly()
        return str(self.vif.rst.value) == "0"

    # PR1: rd and wr must never be asserted at the same time
    async def single_request(self):
        while True:
            if await self._sample() and _is_high(self.vif.rd) and _is_high(self.vif.wr):
                self._fail("PR1", "rd and wr asserted at the same time")

    # PR2: When rd or wr is asserted then addr must not contain X
    async def addr_valid(self):
        while True:
            if await self._sample() and (_is_high(self.vif.rd) or _is_high(self.vif.wr)):
                if not _is_known(self.vif.addr):
                    self._fail("PR2", f"addr was {self.vif.addr.value} while rd/wr was asserted")

    # PR3: When wr is asserted then wr_data must not contain X
    async def wr_data_valid(self):
        while True:
            if await self._sample() and _is_high(self.vif.wr):
                if not _is_known(self.vif.wr_data):
                    self._fail("PR3", f"wr_data was {self.vif.wr_data.value} while wr was asserted")

    # PR4: When ack is asserted either rd or wr has to be high
    async def ack_valid(self):
        while True:
            if await self._sample() and _is_high(self.vif.ack):
                if not (_is_high(self.vif.rd) or _is_high(self.vif.wr)):
                    self._fail("PR4", "ack asserted without rd or wr")

    # PR5: rd_data must not contain X while ack is high during a read
    async def rd_data_valid(self):
        while True:
            if await self._sample() and _is_high(self.vif.ack) and _is_high(self.vif.rd):
                if not _is_known(self.vif.rd_data):
                    self._fail("PR5", f"rd_data was {self.vif.rd_data.value} while ack was asserted in a read")
