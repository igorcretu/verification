""" Memory Arbiter timing checker

The arbitration of the Memory Arbiter only has a temporal effect on the transactions. It is
therefore checked on pin level, sampled synchronously to the rising edge of clk. The checker
observes the three client interfaces (CIF0-2) and the memory interface (MIF), and uses the
register model to know the current priority configuration.

Checks:
    ARB1 (DR09): The client served by the MIF is the client with the highest priority of all
                 clients requesting when the arbiter makes its selection. Static mode: CIF0 before
                 CIF1 before CIF2. Dynamic mode: highest priority value first, ties are resolved
                 in the order CIF0, CIF1, CIF2.
    ARB2 (DR08): Two (or more) CIFs are never acknowledged in the same clock cycle.
    ARB3 (DR10): The MIF closes a transaction with an acknowledge of exactly one client, and a
                 client is only acknowledged together with the MIF and while it requests.
    ARB4 (DR03): When the MIF acknowledges, rd, wr, address and write data of the MIF are the
                 ones of the acknowledged client.
    ARB5 (DR06): The MIF is not accessed while the arbiter is disabled.
    ARB6:        The MIF is not accessed when no client requested access.
    ARB7 (DR13): The CRC interface broadcasts the checksum (valid) in the acknowledge cycle of the MIF.
    ARB8 (DR15): A request on a CIF is not aborted: rd, wr and addr stay unchanged until the acknowledge.

The register model is updated by the virtual sequencer when a register write has completed, and
the DUT needs some clock cycles to apply a new configuration (the priorities need to be sorted
before they are used, see dprio_reg_write_delay). The priority check ARB1 is therefore only
performed when the configuration has been stable for long enough.
"""

import cocotb
from cocotb.triggers import ReadOnly, RisingEdge
from cocotb.utils import get_sim_time

from cl_marb_common import MarbMode

NUM_CIFS = 3

# Number of clock cycles the DUT needs to apply a change of the control register
CTRL_SETTLE_CYCLES = 3

# Number of clock cycles to wait before ARB5 is reported, to allow the register model to be updated
ARB5_DELAY_CYCLES = 6


def _bit(signal):
    """Value of a single bit signal as 0 or 1, None if the signal is X or Z"""
    value = str(signal.value)
    return int(value) if value in ("0", "1") else None


class cl_marb_timing_checker:

    def __init__(self, cif_vifs, mif_vif, cfg, crc_vif = None, name = "cl_marb_timing_checker"):
        """
        Args:
            cif_vifs (list): SDT interfaces of CIF0, CIF1 and CIF2.
            mif_vif: SDT interface of the MIF.
            cfg: Testbench configuration object.
            crc_vif: sSDT interface of the CRC, ARB7 is not checked if None.
        """
        self.name = name
        self.crc_vif = crc_vif

        self.cif_vifs = cif_vifs
        self.mif_vif  = mif_vif
        self.cfg      = cfg

        # Register model, passed by the environment in the connect phase
        self.reg_model = None

        # Set as false if any assertion fail
        self.passed = True

        # Number of times each assertion failed
        self.failures = {f"ARB{i}": 0 for i in range(1, 9)}

        # Number of MIF transactions where the order of the arbitration was checked and not checked
        self.arbitrations_checked   = 0
        self.arbitrations_unchecked = 0

        self._reset_tracking()

    def _reset_tracking(self):
        self._cycle = 0
        self._last_regs = None
        # Large values, the reset state of the DUT is stable
        self._since_ctrl_change  = 1_000_000
        self._since_dprio_change = 1_000_000
        self._ctrl_change_id = 0
        self._arb5_pending = None
        # Request (rd, wr, addr) of each CIF which was waiting for an acknowledge in the cycle before
        self._pending_requests = [None] * NUM_CIFS

    def check_assertions(self):
        """Starts the checker as a parallel coroutine, returns immediately"""
        cocotb.start_soon(self._run())

    def _fail(self, requirement, msg):
        self.passed = False
        self.failures[requirement] += 1
        print(f"[{self.name}] {requirement} violated at {get_sim_time('ns')} ns: {msg}")

    # --------------------------------------------------------------------------
    # Register configuration
    # --------------------------------------------------------------------------
    def _registers(self):
        """Returns the register configuration (enable, mode, [prio0, prio1, prio2]) of the register model"""
        reg_model = self.reg_model
        if reg_model is None:
            return False, MarbMode.STATIC, [0, 0, 0]
        return (
            bool(reg_model.enable),
            int(reg_model.mode or 0),
            [int(prio or 0) for prio in (reg_model.prio0, reg_model.prio1, reg_model.prio2)],
        )

    def _track_registers(self):
        """Counts the clock cycles since the last change of the control and the dynamic priority register"""
        self._cycle += 1
        self._since_ctrl_change  += 1
        self._since_dprio_change += 1

        enable, mode, prios = self._registers()
        if self._last_regs is not None:
            last_enable, last_mode, last_prios = self._last_regs
            if (enable, mode) != (last_enable, last_mode):
                self._since_ctrl_change = 0
                self._ctrl_change_id += 1
            if prios != last_prios:
                self._since_dprio_change = 0
        self._last_regs = (enable, mode, prios)

    def _ctrl_settled(self):
        return self._since_ctrl_change >= CTRL_SETTLE_CYCLES

    def _priority_settled(self):
        """True if the priority list of the DUT is expected to be updated to the register configuration"""
        _, mode, _ = self._registers()
        if not self._ctrl_settled():
            return False
        if mode == MarbMode.DYNAMIC:
            return self._since_dprio_change >= self.cfg.dprio_reg_write_delay + 2
        return True

    def priority_order(self):
        """Client indexes sorted from the highest to the lowest priority according to the register model"""
        _, mode, prios = self._registers()
        if mode == MarbMode.DYNAMIC:
            return sorted(range(NUM_CIFS), key = lambda cif: (-prios[cif], cif))
        return list(range(NUM_CIFS))

    # --------------------------------------------------------------------------
    # Checker
    # --------------------------------------------------------------------------
    @staticmethod
    def _requesting(vif):
        return _bit(vif.rd) == 1 or _bit(vif.wr) == 1

    async def _run(self):
        prev_req = None
        in_transaction = False
        expected = None

        while True:
            await RisingEdge(self.mif_vif.clk)
            await ReadOnly()

            # The checker is only active outside of reset
            if str(self.mif_vif.rst.value) != "0":
                prev_req = None
                in_transaction = False
                self._reset_tracking()
                continue

            self._track_registers()

            req   = [self._requesting(vif) for vif in self.cif_vifs]
            acks  = [_bit(vif.ack) for vif in self.cif_vifs]
            m_ack = _bit(self.mif_vif.ack)
            m_active = self._requesting(self.mif_vif)

            # ARB2: Only one CIF acknowledged at a time
            if sum(ack == 1 for ack in acks) > 1:
                self._fail("ARB2", f"CIF acknowledges: {acks}")

            # ARB8: A request is held until it is acknowledged, it can not be aborted
            for cif, vif in enumerate(self.cif_vifs):
                request = (str(vif.rd.value), str(vif.wr.value), str(vif.addr.value))
                pending = self._pending_requests[cif]
                if pending is not None and request != pending:
                    self._fail("ARB8", f"request of CIF{cif} changed from {pending} to {request} before the acknowledge")
                self._pending_requests[cif] = request if (req[cif] and acks[cif] != 1) else None

            # ARB7: The checksum is broadcast in the acknowledge cycle of the MIF
            if self.crc_vif is not None:
                crc_valid = _bit(self.crc_vif.valid)
                if crc_valid is not None and m_ack is not None and crc_valid != m_ack:
                    self._fail("ARB7", f"CRC valid is {crc_valid} while the MIF acknowledge is {m_ack}")

            # ARB3: A CIF is only acknowledged together with the MIF and while it requests
            for cif, ack in enumerate(acks):
                if ack == 1 and m_ack != 1:
                    self._fail("ARB3", f"CIF{cif} acknowledged without MIF acknowledge")
                if ack == 1 and not req[cif]:
                    self._fail("ARB3", f"CIF{cif} acknowledged without a request")

            # Start of a MIF transaction: the DUT selected the client at the clock edge before,
            # based on the requests (and priorities) of the cycle before.
            if m_active and not in_transaction:
                in_transaction = True
                expected = self._transaction_start(prev_req)

            # End of the MIF transaction
            if in_transaction and m_ack == 1:
                self._transaction_end(expected, acks)
                in_transaction = False

            # Deferred ARB5, wait until the register model is surely updated
            if self._arb5_pending is not None:
                deadline, change_id = self._arb5_pending
                if self._cycle >= deadline:
                    if change_id == self._ctrl_change_id:
                        self._fail("ARB5", "MIF accessed while the arbiter was disabled")
                    self._arb5_pending = None

            prev_req = req

    def _transaction_start(self, prev_req):
        """Checks the start of a MIF transaction. Returns the client expected to be served or None"""
        if prev_req is None:
            return None

        enable, _, _ = self._registers()

        # ARB6: The arbiter must only access the MIF when a client requests
        if not any(prev_req):
            if self._ctrl_settled():
                self._fail("ARB6", f"MIF accessed without requests, requests were {prev_req}")
            return None

        # ARB5: Not accessing MIF when disabled
        if not enable and self._ctrl_settled() and self._arb5_pending is None:
            self._arb5_pending = (self._cycle + ARB5_DELAY_CYCLES, self._ctrl_change_id)

        # ARB1: Expected client is the requesting client with the highest priority
        if not self._priority_settled():
            self.arbitrations_unchecked += 1
            return None

        self.arbitrations_checked += 1
        order = self.priority_order()
        return next(cif for cif in order if prev_req[cif])

    def _transaction_end(self, expected, acks):
        """Checks the acknowledge of a MIF transaction"""
        served = [cif for cif, ack in enumerate(acks) if ack == 1]

        # ARB3: The MIF acknowledge closes the handshake with exactly one client
        if len(served) == 0:
            self._fail("ARB3", "MIF acknowledged without a CIF acknowledge")
            return

        # ARB1: The right client is served
        if expected is not None and served != [expected]:
            self._fail(
                "ARB1",
                f"CIF{expected} should be served, the acknowledged CIF(s) {served}, "
                f"priority order {self.priority_order()}",
            )

        # ARB4: The MIF shows the transaction of the acknowledged client
        if len(served) == 1:
            cif_vif = self.cif_vifs[served[0]]
            mif_vif = self.mif_vif
            signals = ["rd", "wr", "addr"]
            if _bit(cif_vif.wr) == 1:
                signals.append("wr_data")
            for signal in signals:
                if str(getattr(cif_vif, signal).value) != str(getattr(mif_vif, signal).value):
                    self._fail(
                        "ARB4",
                        f"{signal} of CIF{served[0]} is {getattr(cif_vif, signal).value}, "
                        f"MIF {signal} is {getattr(mif_vif, signal).value}",
                    )
