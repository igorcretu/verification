"""Combines the SDT transaction of the MIF and the sSDT transaction of the CRC interface."""

from pyuvm import uvm_analysis_port, uvm_component, uvm_tlm_analysis_fifo

from cl_marb_seq_item import cl_marb_seq_item


class cl_marb_mif_crc_connector(uvm_component):
    """The DUT broadcasts the checksum on the CRC interface in the acknowledge phase of the MIF.
    The connector merges both observations into one cl_marb_seq_item."""

    def __init__(self, name = "mif_crc_connector", parent = None):
        super().__init__(name, parent)

        # Fifos for connecting to the UVC analysis ports
        self.mif_fifo = None
        self.crc_fifo = None

        # Analysis port broadcasting the combined transaction
        self.ap = None

        # Widths of the SDT interface, set by the environment from the configuration
        self.addr_width = 8
        self.data_width = 8

    def build_phase(self):
        super().build_phase()

        self.mif_fifo = uvm_tlm_analysis_fifo(
            name   = "mif_fifo",
            parent = self,
        )
        self.crc_fifo = uvm_tlm_analysis_fifo(
            name   = "crc_fifo",
            parent = self,
        )
        self.ap = uvm_analysis_port("ap", self)

    async def run_phase(self):
        await super().run_phase()

        while True:
            mif_item = await self.mif_fifo.get()
            crc_item = await self.crc_fifo.get()

            item = cl_marb_seq_item(
                "mif_crc_item",
                addr_width = self.addr_width,
                data_width = self.data_width,
            )
            item.access = mif_item.access
            item.addr   = mif_item.addr
            item.data   = mif_item.data
            item.crc    = crc_item.data

            self.logger.debug(f"Connector sends {item}")
            self.ap.write(item)
