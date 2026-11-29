import pyuvm
from pyuvm import uvm_factory

from cl_marb_tb_base_seq import cl_marb_tb_base_seq
from cl_marb_tb_base_test import cl_marb_tb_base_test
from vseqs.cl_marb_random_seq import cl_marb_random_seq


@pyuvm.test()
class cl_marb_random_long_test(cl_marb_tb_base_test):
    """Random test with many register configurations and transactions"""

    def __init__(self, name = "cl_marb_random_long_test", parent = None):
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
        virtual_sequence.max_trans = 20
        with virtual_sequence.randomize_with() as seq:
            seq.num_configs == 40

        await virtual_sequence.start(seqr = self.marb_tb_env.virtual_sequencer)

        self.drop_objection()
