"""Sequence item of the Memory Arbiter: an SDT transaction extended with the CRC8 checksum."""

import vsc

from uvc.sdt import cl_sdt_seq_item


@vsc.randobj
class cl_marb_seq_item(cl_sdt_seq_item):
    """SDT sequence item with an additional field for the CRC8 checksum of {addr, data}"""

    def __init__(self, name = "marb_item", addr_width = 8, data_width = 8):
        super().__init__(name, addr_width = addr_width, data_width = data_width)

        # Checksum of the transaction
        self.crc = vsc.rand_bit_t(8)

    def do_copy(self, rhs):
        super().do_copy(rhs)
        self.crc = rhs.crc

    def __eq__(self, other) -> bool:
        if isinstance(other, cl_marb_seq_item):
            return super().__eq__(other) and self.crc == other.crc
        return False

    def __str__(self) -> str:
        return f"{super().__str__()}, crc = {self.crc}"
