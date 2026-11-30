""" Multiple acknowledge checker (A8.2)

Monitors the ack signals of the three client interfaces (CIFs) and checks that only a single CIF is acknowledged
at a time:

    ARB2 (DR08): Two (or more) CIFs are never acknowledged in the same clock cycle.

The check is sampled synchronously to the rising edge of clk and is only active outside of reset.
"""

import cocotb
from cocotb.triggers import ReadOnly, RisingEdge
from cocotb.utils import get_sim_time


class cl_marb_multi_ack_checker:

    def __init__(self, cif_vifs, name = "cl_marb_multi_ack_checker"):
        """
        Args:
            cif_vifs (list): SDT interfaces of CIF0, CIF1 and CIF2.
        """
        self.name = name
        self.cif_vifs = cif_vifs

        # Set as false if the assertion fails
        self.passed = True

        # Number of times the assertion failed
        self.failures = {"ARB2": 0}

        # Number of clock cycles where at least one CIF was acknowledged
        self.acknowledges_seen = 0

    def check_assertions(self):
        """Starts the checker as a parallel coroutine, returns immediately"""
        cocotb.start_soon(self._run())

    async def _run(self):
        while True:
            await RisingEdge(self.cif_vifs[0].clk)
            await ReadOnly()

            if str(self.cif_vifs[0].rst.value) != "0":
                continue

            acks = [str(vif.ack.value) == "1" for vif in self.cif_vifs]
            if any(acks):
                self.acknowledges_seen += 1
            if sum(acks) > 1:
                self.passed = False
                self.failures["ARB2"] += 1
                print(f"[{self.name}] ARB2 violated at {get_sim_time('ns')} ns: more than one CIF acknowledged, acks = {acks}")
