import cocotb
import vsc
from cocotb.triggers import ClockCycles, Combine

from cl_marb_common import MarbMode
from cl_marb_tb_base_seq import cl_marb_tb_base_seq


@vsc.randobj
class cl_marb_random_cfg:
    """Random register configuration and the amount of traffic sent in the configuration.

    Everything that is random can be constrained from a test with randomize_with, or by
    extending the constraints, e.g. to focus on a priority range or on an arbitration mode."""

    def __init__(self):
        # Register configuration
        self.enable = vsc.rand_bit_t(1)
        self.mode   = vsc.rand_bit_t(1)
        self.prio0  = vsc.rand_uint8_t()
        self.prio1  = vsc.rand_uint8_t()
        self.prio2  = vsc.rand_uint8_t()

        # Number of transactions sent by each client in the configuration
        self.n_cif0 = vsc.rand_uint8_t()
        self.n_cif1 = vsc.rand_uint8_t()
        self.n_cif2 = vsc.rand_uint8_t()

        # Maximum number of transactions of each client, not random but a knob to scale the test
        self.max_trans = vsc.uint8_t(10)

        # Allow the priority 0 for CIF1 and CIF2, not random. The DUT drops a client with the dynamic
        # priority 0 from its priority list (BUG-1), except for CIF0 whose list entry is the cleared value
        self.allow_zero_prio = vsc.uint8_t(0)

    @vsc.constraint
    def c_enable(self):
        # The arbiter is mostly enabled, as no transactions are served when disabled
        vsc.dist(self.enable, [
            vsc.weight(0, 1),
            vsc.weight(1, 9),
        ])

    @vsc.constraint
    def c_mode(self):
        vsc.dist(self.mode, [
            vsc.weight(0, 4),
            vsc.weight(1, 6),
        ])

    @vsc.constraint
    def c_prio0(self):
        # Corner values with a higher weight than their share of the range
        vsc.dist(self.prio0, [
            vsc.weight(0, 10),
            vsc.weight((1, 254), 80),
            vsc.weight(255, 10),
        ])

    @vsc.constraint
    def c_prio1(self):
        with vsc.if_then(self.allow_zero_prio == 1):
            vsc.dist(self.prio1, [
                vsc.weight(0, 10),
                vsc.weight((1, 254), 80),
                vsc.weight(255, 10),
            ])
        with vsc.else_then:
            vsc.dist(self.prio1, [
                vsc.weight(1, 10),
                vsc.weight((2, 254), 80),
                vsc.weight(255, 10),
            ])

    @vsc.constraint
    def c_prio2(self):
        with vsc.if_then(self.allow_zero_prio == 1):
            vsc.dist(self.prio2, [
                vsc.weight(0, 10),
                vsc.weight((1, 254), 80),
                vsc.weight(255, 10),
            ])
        with vsc.else_then:
            vsc.dist(self.prio2, [
                vsc.weight(1, 10),
                vsc.weight((2, 254), 80),
                vsc.weight(255, 10),
            ])

    @vsc.constraint
    def c_traffic(self):
        self.n_cif0 <= self.max_trans
        self.n_cif1 <= self.max_trans
        self.n_cif2 <= self.max_trans

        # A disabled arbiter does not serve any requests
        with vsc.if_then(self.enable == 0):
            self.n_cif0 == 0
            self.n_cif1 == 0
            self.n_cif2 == 0


@vsc.randobj
class cl_marb_random_seq(cl_marb_tb_base_seq):
    """Fully random virtual sequence.

    Runs a random number of register configurations. In each configuration the clients send
    random SDT transactions (access type, address, data and the delays are random, see the
    constraints of the SDT UVC) concurrently. The register coverage is sampled after the stimuli
    of each configuration.
    """

    def __init__(self, name = "cl_marb_random_seq"):
        super().__init__(name)

        # Number of register configurations
        self.num_configs = vsc.rand_uint32_t()

        # Random register configuration and traffic
        self.reg_cfg = vsc.rand_attr(cl_marb_random_cfg())

        # Scaling of the traffic of each configuration, applied before the first randomization
        self.max_trans = 10

        # Allow the priority 0 for CIF1 and CIF2 (exposes BUG-1 of the DUT)
        self.allow_zero_prio = 0

    @vsc.constraint
    def c_num_configs(self):
        self.num_configs >= 1
        # Soft, so a test can ask for more configurations with randomize_with
        vsc.soft(self.num_configs <= 10)

    async def body(self):
        await super().body()

        self.reg_cfg.max_trans = self.max_trans
        self.reg_cfg.allow_zero_prio = self.allow_zero_prio

        self.start_mif_responder()

        for config in range(int(self.num_configs)):
            self.reg_cfg.randomize()

            enabled = bool(self.reg_cfg.enable)
            mode    = MarbMode(int(self.reg_cfg.mode))
            prios   = [int(self.reg_cfg.prio0), int(self.reg_cfg.prio1), int(self.reg_cfg.prio2)]
            counts  = [int(self.reg_cfg.n_cif0), int(self.reg_cfg.n_cif1), int(self.reg_cfg.n_cif2)]

            self.sequencer.logger.info(
                f"Config {config}: enable={enabled}, mode={mode.name}, prios={prios}, transactions={counts}",
            )

            await self.configure(enabled = enabled, mode = mode, prios = prios)

            if enabled:
                await Combine(*(self.cif_random_traffic(cif, counts[cif]) for cif in range(3)))

            self.sample_register_coverage()

        await ClockCycles(cocotb.top.clk, 5)
        self.stop_mif_responder()
