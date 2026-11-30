"""Reference model of the Memory Arbiter.

The model works on transaction level, so it only mirrors the functional transformation
of a transaction which is the calculation of the CRC8 checksum. The arbitration only has
a temporal effect and is checked by the timing checker.
"""

import os

from pyuvm import uvm_analysis_port, uvm_subscriber

from cl_marb_seq_item import cl_marb_seq_item

# CRC-8/SMBUS polynomial: x^8 + x^2 + x + 1
CRC8_POLY = 0x07


def crc8(addr, data, addr_width = 8, data_width = 8):
    """Calculates the CRC8 checksum (polynomial 0x07, initial value 0) of the vector {addr, data}.

    The vector is processed MSB first, same as the CRC module of the DUT.
    """
    value = ((addr & ((1 << addr_width) - 1)) << data_width) | (data & ((1 << data_width) - 1))

    crc = 0
    for bit in range(addr_width + data_width - 1, -1, -1):
        feedback = ((crc >> 7) & 1) ^ ((value >> bit) & 1)
        crc = (crc << 1) & 0xFF
        if feedback:
            crc ^= CRC8_POLY
    return crc


class cl_marb_ref_model(uvm_subscriber):
    """Receives the SDT transactions of the client interfaces and broadcasts the expected
    transaction, which is the received transaction extended with its checksum."""

    def __init__(self, name = "marb_ref_model", parent = None):
        super().__init__(name, parent)

        # Widths of the SDT interface, set by the environment from the configuration
        self.addr_width = 8
        self.data_width = 8

        self.ap = uvm_analysis_port("ap", self)

    def write(self, item):
        # write() of the analysis export from the uvm_subscriber
        self.logger.debug(f"Ref. model received {item}")

        expected = cl_marb_seq_item(
            "ref_model_item",
            addr_width = self.addr_width,
            data_width = self.data_width,
        )
        expected.access = item.access
        expected.addr   = item.addr
        expected.data   = item.data
        expected.crc    = crc8(
            addr       = int(item.addr),
            data       = int(item.data),
            addr_width = self.addr_width,
            data_width = self.data_width,
        )

        # Inverse testing of the scoreboard (course guideline): a wrong reference model has to be caught by the
        # scoreboard. Only used by the test run MARB_INJECT_REF_FAULT=1, see run_all.sh
        if os.getenv("MARB_INJECT_REF_FAULT") == "1":
            expected.crc = expected.crc ^ 0x01

        self.logger.debug(f"Ref. model sends {expected}")
        self.ap.write(expected)
