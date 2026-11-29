import cocotb
from cocotb.triggers import ClockCycles, Combine
from pyuvm import uvm_root, uvm_sequence

from cl_marb_common import MarbMode
from cl_marb_coverage import cl_marb_reg_coverage
from uvc.sdt import AccessType, cl_sdt_consumer_rsp_seq, cl_sdt_count_seq, cl_sdt_single_seq


class cl_marb_tb_base_seq(uvm_sequence):
    """Base virtual sequence for the Memory Arbiter TB.

    Gets the configuration from the virtual sequencer and provides helpers for
    configuring the arbiter, driving the client interfaces (CIF0-2), responding on the
    memory interface (MIF) and sampling the register coverage.
    """

    def __init__(self, name = "cl_marb_tb_base_seq"):
        super().__init__(name)

        self.cfg = None

        # Process running the MIF consumer response sequence
        self.mif_rsp_task = None

        # Coverage of the register configuration
        self.register_covergroup = cl_marb_reg_coverage("register_covergroup")

    async def pre_body(self):
        if self.sequencer is not None:
            uvm_root().logger.debug(
                f"{self.get_full_name()} retrieving config from sequencer.",
            )
            self.cfg = self.sequencer.cfg

    # --------------------------------------------------------------------------
    # Register configuration
    # --------------------------------------------------------------------------
    async def configure(self, enabled, mode, prios = None, check = True):
        """Configures the arbiter following the design requirements.

        The dynamic priorities and the mode are only changed while the arbiter is disabled (DR06),
        and the arbiter is not enabled in dynamic mode before the DUT has sorted the priorities (DR07).

        In dynamic mode the priorities are always written, as the DUT only sorts the priorities
        when the dynamic priority register is written.

        Args:
            enabled (bool): Enable the arbiter.
            mode (MarbMode): Arbitration mode.
            prios (list[int]): Priority of CIF0, CIF1 and CIF2, None to keep the current priorities.
            check (bool): Read the registers back and compare them with the written values.
        """
        reg_model = self.sequencer.reg_model

        if prios is None and mode == MarbMode.DYNAMIC:
            prios = [reg_model.prio0 or 0, reg_model.prio1 or 0, reg_model.prio2 or 0]

        # Disable the arbiter in the current mode, the mode is changed when it is disabled
        current_mode = MarbMode(int(reg_model.mode or 0))
        if reg_model.enable:
            await self.sequencer.write_ctrl_reg(enabled = False, mode = current_mode)
        if mode != current_mode:
            await self.sequencer.write_ctrl_reg(enabled = False, mode = mode)
        if prios is not None:
            await self.sequencer.write_dprio_reg(prio0 = prios[0], prio1 = prios[1], prio2 = prios[2])
            await ClockCycles(cocotb.top.clk, self.cfg.dprio_reg_write_delay)
        if enabled:
            await self.sequencer.write_ctrl_reg(enabled = True, mode = mode)

        if check:
            await self.check_registers()

    async def check_registers(self):
        """Reads the registers back and compares them with the values written (register model)"""
        reg_model = self.sequencer.reg_model

        ctrl = int(await self.sequencer.read_ctrl_reg())
        expected_ctrl = int(bool(reg_model.enable)) | (int(reg_model.mode or 0) << 1)
        assert ctrl & 0x7 == expected_ctrl,             f"Control register read {ctrl:#x}, expected {expected_ctrl:#x}"

        if reg_model.prio0 is not None:
            dprio = int(await self.sequencer.read_dprio_reg())
            expected_dprio = reg_model.prio0 | (reg_model.prio1 << 8) | (reg_model.prio2 << 16)
            assert dprio & 0xFFFFFF == expected_dprio,                 f"Dynamic priority register read {dprio:#x}, expected {expected_dprio:#x}"

    def sample_register_coverage(self):
        """Samples the register coverage, run when the stimuli of a register configuration is done"""
        self.register_covergroup.sample_reg_model(self.sequencer.reg_model)

    # --------------------------------------------------------------------------
    # Memory interface
    # --------------------------------------------------------------------------
    def start_mif_responder(self):
        """Starts the sequence which acknowledges the requests on the MIF.

        With the default configuration (num_consumer_seq = None) the sequence
        never ends, call stop_mif_responder() when the stimuli is done."""
        mif_rsp_seq = cl_sdt_consumer_rsp_seq("mif_rsp_seq")
        self.mif_rsp_task = cocotb.start_soon(
            mif_rsp_seq.start(self.sequencer.sdt_consumer_agent_sequencer),
        )

    def stop_mif_responder(self):
        if self.mif_rsp_task is not None:
            self.mif_rsp_task.cancel()
            self.mif_rsp_task = None

    # --------------------------------------------------------------------------
    # Client interfaces
    # --------------------------------------------------------------------------
    def cif_sequencer(self, cif):
        """Returns the sequencer of client interface <cif> (0-2)"""
        return (
            self.sequencer.sdt_producer0_agent_sequencer,
            self.sequencer.sdt_producer1_agent_sequencer,
            self.sequencer.sdt_producer2_agent_sequencer,
        )[cif]

    def cif_request(self, cif, access, addr, data = 0):
        """Returns a task which sends one transaction on client interface <cif>.

        Args:
            cif (int): Client interface 0-2.
            access (AccessType): Read or write.
            addr (int): Address.
            data (int): Write data, ignored for reads.
        """
        seq = cl_sdt_single_seq(f"cif{cif}_{access.name.lower()}_seq")
        seq.s_item.access = int(access)
        seq.s_item.addr   = addr & ((1 << self.cfg.sdt_mif_cfg.ADDR_WIDTH) - 1)
        seq.s_item.data   = data & ((1 << self.cfg.sdt_mif_cfg.DATA_WIDTH) - 1)
        return cocotb.start_soon(seq.start(self.cif_sequencer(cif)))

    async def cif_transaction(self, cif, access, addr, data = 0):
        """Sends one transaction on client interface <cif> and waits for the acknowledge"""
        await self.cif_request(cif, access, addr, data)

    async def cif_all_write(self, addrs, datas):
        """All three client interfaces request a write at the same time.

        Args:
            addrs (list[int]): Address for CIF0, CIF1 and CIF2.
            datas (list[int]): Write data for CIF0, CIF1 and CIF2.
        """
        await Combine(*(
            self.cif_request(cif, AccessType.WR, addrs[cif], datas[cif])
            for cif in range(3)
        ))

    def cif_random_traffic(self, cif, count):
        """Returns a task which sends <count> random transactions on client interface <cif>"""
        seq = cl_sdt_count_seq(f"cif{cif}_count_seq")
        with seq.randomize_with() as it:
            it.count == count
        return cocotb.start_soon(seq.start(self.cif_sequencer(cif)))
