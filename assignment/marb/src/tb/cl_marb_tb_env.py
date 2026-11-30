import cocotb
from pyuvm import ConfigDB, uvm_env

from cl_marb_mif_crc_connector import cl_marb_mif_crc_connector
from cl_marb_multi_ack_checker import cl_marb_multi_ack_checker
from cl_marb_ref_model import cl_marb_ref_model
from cl_marb_scb import cl_marb_scb
from cl_marb_tb_reg_model import cl_marb_tb_reg_model
from cl_marb_timing_checker import cl_marb_timing_checker
from cl_marb_tb_virtual_sequencer import cl_marb_tb_virtual_sequencer
from uvc.apb import cl_apb_agent, if_apb_assert_check
from uvc.sdt import cl_sdt_agent, if_sdt_assert_check
from uvc.ssdt import cl_ssdt_agent, if_ssdt_assert_check


class cl_marb_tb_env(uvm_env):
    def __init__(self, name, parent):
        super().__init__(name, parent)

        # Configuration object handle
        self.cfg = None

        # Virtual sequencer
        self.virtual_sequencer = None

        self.reg_model = None


        self.apb_agent = None

        # SDT agents: three client interface producers and one memory interface consumer
        self.sdt_cif_agents = []
        self.sdt_mif_agent  = None

        # sSDT agent observing the CRC interface
        self.ssdt_crc_agent = None

        # Reference model, connector of the MIF and CRC transactions and scoreboard
        self.ref_model     = None
        self.mif_crc_conn  = None
        self.scoreboard    = None

        # Protocol and timing checkers
        self.assert_check_sdt  = []
        self.assert_check_ssdt = None
        self.timing_checker    = None
        self.multi_ack_checker = None

    def build_phase(self):
        self.logger.info("Start build_phase() -> MARB env")
        super().build_phase()

        # Get the configuration object
        self.cfg = ConfigDB().get(
            context    = self,
            inst_name  = "",
            field_name = "cfg",
        )

        # Create virtual_sequencer and pass handler to cfg
        ConfigDB().set(
            context    = self,
            inst_name  = "virtual_sequencer",
            field_name = "cfg",
            value      = self.cfg,
        )
        self.virtual_sequencer = cl_marb_tb_virtual_sequencer.create(
            name   = "virtual_sequencer",
            parent = self,
        )
        self.reg_model = cl_marb_tb_reg_model("reg_model")


        # Instantiate the APB UVC and pass handler to cfg
        ConfigDB().set(
            context    = self,
            inst_name  = "apb_agent",
            field_name = "cfg",
            value      = self.cfg.apb_cfg,
        )
        self.apb_agent = cl_apb_agent.create(
            parent = self,
            name = "apb_agent",
        )

        # Instantiate the SDT UVCs for the client interfaces (producers)
        self.sdt_cif_agents = []
        for idx, cif_cfg in enumerate(self.cfg.cif_cfgs):
            self.sdt_cif_agents.append(
                self._create_sdt_agent(f"sdt_cif{idx}_agent", cif_cfg),
            )

        # Instantiate the SDT UVC for the memory interface (consumer)
        self.sdt_mif_agent = self._create_sdt_agent("sdt_mif_agent", self.cfg.sdt_mif_cfg)

        # Instantiate the sSDT UVC for the CRC interface and pass handler to cfg
        ConfigDB().set(
            context    = self,
            inst_name  = "ssdt_crc_agent",
            field_name = "cfg",
            value      = self.cfg.ssdt_crc_cfg,
        )
        self.ssdt_crc_agent = cl_ssdt_agent.create(
            name   = "ssdt_crc_agent",
            parent = self,
        )

        # Reference model, scoreboard and the connector combining the MIF and CRC transactions
        self.ref_model = cl_marb_ref_model.create(
            name   = "ref_model",
            parent = self,
        )
        self.ref_model.addr_width = self.cfg.sdt_mif_cfg.ADDR_WIDTH
        self.ref_model.data_width = self.cfg.sdt_mif_cfg.DATA_WIDTH

        self.mif_crc_conn = cl_marb_mif_crc_connector.create(
            name   = "mif_crc_connector",
            parent = self,
        )
        self.mif_crc_conn.addr_width = self.cfg.sdt_mif_cfg.ADDR_WIDTH
        self.mif_crc_conn.data_width = self.cfg.sdt_mif_cfg.DATA_WIDTH

        ConfigDB().set(
            context    = self,
            inst_name  = "scoreboard",
            field_name = "cfg",
            value      = self.cfg,
        )
        self.scoreboard = cl_marb_scb.create(
            name   = "scoreboard",
            parent = self,
        )

        # Assertions checkers

        self.assert_check_apb = if_apb_assert_check(
            vif = self.cfg.apb_cfg.vif,
        )
        self.assert_check_apb.cfg = self.cfg.apb_cfg

        # SDT protocol checkers for the client interfaces and the memory interface
        sdt_cfgs = {
            "cif0": self.cfg.sdt_cif0_cfg,
            "cif1": self.cfg.sdt_cif1_cfg,
            "cif2": self.cfg.sdt_cif2_cfg,
            "mif":  self.cfg.sdt_mif_cfg,
        }
        self.assert_check_sdt = [
            if_sdt_assert_check(vif = sdt_cfg.vif, name = f"if_sdt_assert_check_{name}")
            for name, sdt_cfg in sdt_cfgs.items()
        ]

        # sSDT protocol checker for the CRC interface
        self.assert_check_ssdt = if_ssdt_assert_check(
            vif = self.cfg.ssdt_crc_cfg.vif,
        )

        # Multiple acknowledge checker (A8.2)
        self.multi_ack_checker = cl_marb_multi_ack_checker(
            cif_vifs = [cif_cfg.vif for cif_cfg in self.cfg.cif_cfgs],
        )

        # Timing checker for the arbitration
        self.timing_checker = cl_marb_timing_checker(
            cif_vifs = [cif_cfg.vif for cif_cfg in self.cfg.cif_cfgs],
            mif_vif  = self.cfg.sdt_mif_cfg.vif,
            cfg      = self.cfg,
            crc_vif  = self.cfg.ssdt_crc_cfg.vif,
        )


        self.logger.info("End build_phase() -> MARB env")

    def connect_phase(self):
        self.logger.info("Start connect_phase() -> MARB env")
        super().connect_phase()

        self.virtual_sequencer.apb_agent_sequencer = self.apb_agent.sequencer
        self.virtual_sequencer.reg_model = self.reg_model

        self.virtual_sequencer.sdt_producer0_agent_sequencer = self.sdt_cif_agents[0].sequencer
        self.virtual_sequencer.sdt_producer1_agent_sequencer = self.sdt_cif_agents[1].sequencer
        self.virtual_sequencer.sdt_producer2_agent_sequencer = self.sdt_cif_agents[2].sequencer
        self.virtual_sequencer.sdt_consumer_agent_sequencer  = self.sdt_mif_agent.sequencer

        # The timing checker needs to know the current register configuration
        self.timing_checker.reg_model = self.reg_model

        # The ref. model gets the transactions of all client interfaces
        for cif_agent in self.sdt_cif_agents:
            cif_agent.ap.connect(self.ref_model.analysis_export)

        # MIF and CRC transactions are combined by the connector
        self.sdt_mif_agent.ap.connect(self.mif_crc_conn.mif_fifo.analysis_export)
        self.ssdt_crc_agent.ap.connect(self.mif_crc_conn.crc_fifo.analysis_export)

        # Scoreboard compares the DUT transactions with the expected transactions
        self.mif_crc_conn.ap.connect(self.scoreboard.consumer_fifo.analysis_export)
        self.ref_model.ap.connect(self.scoreboard.ref_fifo.analysis_export)

        self.logger.info("End connect_phase() -> MARB env")

    def _create_sdt_agent(self, name, sdt_cfg):
        """Creates an SDT agent and passes its configuration through the ConfigDB."""
        ConfigDB().set(
            context    = self,
            inst_name  = name,
            field_name = "cfg",
            value      = sdt_cfg,
        )
        return cl_sdt_agent.create(
            name   = name,
            parent = self,
        )

    async def run_phase(self):

        # Start APB IF assertion checker
        cocotb.start_soon(self.assert_check_apb.check_assertions())

        # Start SDT and sSDT IF assertion checkers
        for assert_check in self.assert_check_sdt:
            assert_check.check_assertions()
        cocotb.start_soon(self.assert_check_ssdt.check_assertions())

        # Start multiple acknowledge checker and timing checker
        self.multi_ack_checker.check_assertions()
        self.timing_checker.check_assertions()

    def check_phase(self):
        assert self.assert_check_apb.passed, "APB IF assertions failed"
        for assert_check in self.assert_check_sdt:
            assert assert_check.passed, f"{assert_check.name} failed: {assert_check.failures}"
        assert self.assert_check_ssdt.passed, "sSDT IF assertions of the CRC interface failed"
        assert self.multi_ack_checker.passed, f"Multiple acknowledge checker failed: {self.multi_ack_checker.failures}"
        assert self.timing_checker.passed, f"MARB timing checker failed: {self.timing_checker.failures}"

        self.logger.info(
            f"Timing checker: {self.timing_checker.arbitrations_checked} arbitrations checked, "
            f"{self.timing_checker.arbitrations_unchecked} not checked",
        )
