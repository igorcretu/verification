import os

import pyuvm
from pyuvm import uvm_factory

from cl_marb_tb_base_seq import cl_marb_tb_base_seq
from cl_marb_tb_base_test import cl_marb_tb_base_test
from vseqs.cl_marb_random_seq import cl_marb_random_seq


@pyuvm.test()
class cl_marb_random_test(cl_marb_tb_base_test):
    """Fully random test.

    The amount of stimuli can be scaled from the command line:
        make cl_marb_random_test MARB_NUM_CONFIGS=50 MARB_MAX_TRANS=20
    MARB_NUM_CONFIGS is the number of register configurations, MARB_MAX_TRANS the maximum number
    of transactions sent by each client in a configuration. MARB_ALLOW_ZERO_PRIO=1 also uses the priority 0
    for CIF1 and CIF2, which exposes BUG-1 of the DUT (the test then fails)."""

    def __init__(self, name = "cl_marb_random_test", parent = None):
        super().__init__(name, parent)

    def start_of_simulation_phase(self):
        super().start_of_simulation_phase()
        uvm_factory().set_type_override_by_type(
            original_type = cl_marb_tb_base_seq,
            override_type = cl_marb_random_seq,
        )

    async def run_phase(self):
        self.raise_objection()
        await super().run_phase()

        virtual_sequence = cl_marb_tb_base_seq.create(name = "cl_marb_tb_base_seq")

        if os.getenv("MARB_ALLOW_ZERO_PRIO"):
            virtual_sequence.allow_zero_prio = int(os.getenv("MARB_ALLOW_ZERO_PRIO"))

        if os.getenv("MARB_MAX_TRANS"):
            virtual_sequence.max_trans = int(os.getenv("MARB_MAX_TRANS"))

        if os.getenv("MARB_NUM_CONFIGS"):
            with virtual_sequence.randomize_with() as seq:
                seq.num_configs == int(os.getenv("MARB_NUM_CONFIGS"))
        else:
            virtual_sequence.randomize()

        await virtual_sequence.start(seqr = self.marb_tb_env.virtual_sequencer)

        self.drop_objection()
