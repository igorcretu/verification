from pyuvm import uvm_active_passive_enum, uvm_object

from uvc import sdt, ssdt
from uvc.apb import cl_apb_config
from uvc.sdt import cl_sdt_config
from uvc.ssdt import cl_ssdt_config


class cl_marb_tb_config(uvm_object):
    def __init__(self, name = "cl_marb_tb_config"):
        super().__init__(name)

        self.apb_cfg             = cl_apb_config.create("apb_cfg")

        # Client interfaces (CIF0-2) are SDT producers driving the DUT
        self.sdt_cif0_cfg        = cl_sdt_config.create("sdt_cif0_cfg")
        self.sdt_cif1_cfg        = cl_sdt_config.create("sdt_cif1_cfg")
        self.sdt_cif2_cfg        = cl_sdt_config.create("sdt_cif2_cfg")

        # Memory interface (MIF) is an SDT consumer, the TB acknowledges the DUT's requests
        self.sdt_mif_cfg         = cl_sdt_config.create("sdt_mif_cfg")

        # CRC interface is an sSDT interface only observed by the TB
        self.ssdt_crc_cfg        = cl_ssdt_config.create("ssdt_crc_cfg")

        for cif_cfg in self.cif_cfgs:
            cif_cfg.is_active = uvm_active_passive_enum.UVM_ACTIVE
            cif_cfg.driver    = sdt.DriverType.PRODUCER

        self.sdt_mif_cfg.is_active = uvm_active_passive_enum.UVM_ACTIVE
        self.sdt_mif_cfg.driver    = sdt.DriverType.CONSUMER

        # Passive agent: only the monitor and coverage are needed, nothing is driven
        self.ssdt_crc_cfg.is_active   = uvm_active_passive_enum.UVM_PASSIVE
        self.ssdt_crc_cfg.driver_type = ssdt.DriverType.CONSUMER

        # The SDT UVC defaults to a width of 1. The widths are set to the DUT default, and are
        # updated by the base test from the parameters of the DUT.
        self.set_widths(addr_width = 8, data_width = 8)
        self.ssdt_crc_cfg.DATA_WIDTH = 8

        # Delay to avoid a hazard when updating the dynamic priority
        self.dprio_reg_write_delay = 6

    def set_widths(self, addr_width, data_width):
        """Sets the width of the SDT interfaces, the DUT parameters ADDR_WIDTH and DATA_WIDTH"""
        self.addr_width = addr_width
        self.data_width = data_width
        for sdt_cfg in (*self.cif_cfgs, self.sdt_mif_cfg):
            sdt_cfg.ADDR_WIDTH = addr_width
            sdt_cfg.DATA_WIDTH = data_width

    @property
    def cif_cfgs(self):
        """The three client interface configurations, index == CIF number"""
        return (self.sdt_cif0_cfg, self.sdt_cif1_cfg, self.sdt_cif2_cfg)
