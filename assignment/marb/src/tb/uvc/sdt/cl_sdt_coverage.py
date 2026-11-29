"""SDT-UVC Coverage collector"""

import vsc
from pyuvm import ConfigDB, uvm_subscriber

from .sdt_common import AccessType


class cl_sdt_coverage(uvm_subscriber):
    def __init__(self, name, parent):
        super().__init__(name, parent)

        # Handle to the configuration object
        self.cfg  = None

    def build_phase(self):
        self.logger.info("Start build_phase() -> SDT coverage")
        super().build_phase()

        # Get the configuration object
        self.cfg = ConfigDB().get(self, "", "cfg")

        self.cg_fulltrans = covergroup_fulltrans(
            f"{self.get_full_name()}.cg_fulltrans",
            int(self.cfg.ADDR_WIDTH),
            int(self.cfg.DATA_WIDTH),
        )
        self.cg_delays = covergroup_delays(f"{self.get_full_name()}.cg_delays")

        self.logger.info("End build_phase() -> SDT coverage")

    def write(self, item):
        access = 0 if item.access == AccessType.RD else 1
        addr = item.addr
        data = item.data
        consumer_delay_rdwr1_ack1 = item.consumer_delay_rdwr1_ack1

        if self.cfg.enable_transaction_coverage:
                self.logger.debug(f"Sample fulltrans: access = {access}, addr = {addr}, data = {data}")
                self.cg_fulltrans.sample(access, addr, data)
        if self.cfg.enable_delay_coverage:
            self.logger.debug(f"Sample delay: consumer_delay_rdwr1_ack1 = {consumer_delay_rdwr1_ack1}")
            self.cg_delays.sample(consumer_delay_rdwr1_ack1)


@vsc.covergroup
class covergroup_fulltrans:
    def __init__(self, name, addr_width = 8, data_width = 8):
        self.options.name = name
        self.options.per_instance = True

        self.with_sample(
            access = vsc.bit_t(1),
            addr = vsc.bit_t(addr_width),
            data = vsc.bit_t(data_width))

        # The value range is divided into three bins, [0, 84], [85, 169] and [170, 255] for a width of 8
        addr_max = 2**addr_width - 1
        addr_third = max((addr_max + 1) // 3, 1)
        data_max = 2**data_width - 1
        data_third = max((data_max + 1) // 3, 1)

        self.fulltrans_access = vsc.coverpoint(self.access, bins = {
            "RD" :  vsc.bin(0),
            "WR" :  vsc.bin(1)})

        self.fulltrans_addr = vsc.coverpoint(self.addr, bins = {
            "low"  :  vsc.bin([0, addr_third - 1]),
            "med"  :  vsc.bin([addr_third, 2*addr_third - 1]),
            "high" :  vsc.bin([2*addr_third, addr_max])})

        self.fulltrans_data = vsc.coverpoint(self.data, bins = {
            "low"  :  vsc.bin([0, data_third - 1]),
            "med"  :  vsc.bin([data_third, 2*data_third - 1]),
            "high" :  vsc.bin([2*data_third, data_max])})

        self.fulltrans_cross = vsc.cross(
            [self.fulltrans_access, self.fulltrans_addr, self.fulltrans_data])

@vsc.covergroup
class covergroup_delays:
    def __init__(self, name):
        self.name = name
        self.with_sample(
            cons_delay = vsc.int32_t())

        self.consumer_delay_rdwr1_ack1 = vsc.coverpoint(self.cons_delay, bins = {
            "0"      :  vsc.bin(0),
            "[1,5]"  :  vsc.bin([ 1,  5]),
            "[6,15]" :  vsc.bin([ 6, 15]),
            ">15"    :  vsc.bin([16, 50])})
