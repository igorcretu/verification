import pyuvm
from pyuvm import uvm_factory

from cl_marb_tb_base_seq import cl_marb_tb_base_seq
from cl_marb_tb_base_test import cl_marb_tb_base_test
from vseqs.cl_marb_minimal_seq import cl_marb_minimal_seq


@pyuvm.test()
class cl_marb_minimal_test(cl_marb_tb_base_test):
    """Minimal test: read and write in both static and dynamic mode"""

    def __init__(self, name = "cl_marb_minimal_test", parent = None):
        super().__init__(name, parent)

    def start_of_simulation_phase(self):
        super().start_of_simulation_phase()
        uvm_factory().set_type_override_by_type(
            original_type = cl_marb_tb_base_seq,
            override_type = cl_marb_minimal_seq,
        )

    async def run_phase(self):
        self.raise_objection()
        await super().run_phase()

        virtual_sequence = cl_marb_tb_base_seq.create(name = "cl_marb_tb_base_seq")
        await virtual_sequence.start(seqr = self.marb_tb_env.virtual_sequencer)

        self.drop_objection()
