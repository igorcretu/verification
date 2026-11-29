# 02207 Verification of Digital Systems - Memory Arbiter assignment

**Group:** [names and student numbers]

**Who did what:** [list the tasks (A1-A8) and who did them]

> Items marked **[FILL]** need results from your own simulation runs (waveforms, coverage numbers, pass/fail).
> Everything else is written from the code and can be checked against the repository. Remove this note and keep the report within 15 pages.

## 1 Verification strategy

The Memory Arbiter (MARB) is verified with a coverage driven constrained random testbench (PyUVM, cocotb, pyvsc, simulator Icarus).

* **Stimulus:** one SDT producer agent per client interface (CIF0-2) and an SDT consumer agent on the memory interface (MIF) that acknowledges the requests. The APB interface is driven through the register functions of the virtual sequencer. Tests are directed (minimal, priority sweep) and random.
* **Checking** is done on three levels. Protocol checkers (SDT, sSDT, APB) on all interfaces. A transaction level reference model and scoreboard check the data path and the CRC8. A pin level timing checker checks the arbitration, which has only a temporal effect and can not be seen on transaction level.
* **Coverage:** the UVC covergroups, a register covergroup (control and dynamic priority register) and a parameter covergroup. Coverage and checkers are mapped to the requirements in the verification plan (section 2).

```
 test --> top vseq (cl_marb_tb_base_seq and subclasses)       cfg (cl_marb_tb_config)
              |
        virtual sequencer --- write_ctrl_reg / write_dprio_reg / read_*  --> reg_model
          |      |      |      |        |
        APB    SDT    SDT    SDT      SDT consumer
        agent  CIF0   CIF1   CIF2     agent (MIF, acknowledges)       sSDT agent (CRC, passive)
          |      |      |      |        |                                  |
          +------+------+------+--- DUT (mem_arb_wrapper) ----------------+
                 |  monitors (analysis ports)                              |
   CIF0-2 ap --> ref model (CRC8) ---------------------------+            |
   MIF ap  --> MIF-CRC connector <------------------------------------ CRC ap
                       |  (cl_marb_seq_item)                  |
                       +-------------> scoreboard <-----------+
   checkers: SDT x4 (CIF0-2, MIF), sSDT (CRC), APB, timing checker (ARB1-8, uses reg_model)
```

[FILL: replace with the updated `mem_arb_tb_diagram.drawio` exported as an image]

## 2 A1 Verification plan

The plan (28 entries) is in `assignment/marb_svp.csv`. It maps every design requirement DR01-DR14, the register behaviour and the SDT/sSDT protocol requirements to coverage and a checker that exists in the testbench.

<!-- SVP_TABLE -->

**How did you choose the verification priority?** The priority follows what a violation does to the system. *High:* the requirement decides whether data reaches the memory correctly or the system keeps working: arbitration (DR04-DR10), the data path and CRC (DR03, DR13, DR14), the register interface and the protocols (DR11, DR12, SDT1-3, PR1-3), because a protocol violation corrupts or hangs the interface and everything else relies on it. *Medium:* requirements that are covered implicitly by every test or only have an indirect effect (DR02 clock, APB response). *Low:* requirements that do not change the behaviour of the default design (parameters, which are a bonus task). Requirements that need a lot of effort for little extra confidence (reset in the middle of traffic) are listed as known gaps instead of being hidden.

## 3 A2 Integration of the UVCs

**UVC configuration options.**

| UVC | Option | Default | Changed? |
|---|---|---|---|
| SDT | `ADDR_WIDTH`, `DATA_WIDTH` | 1 | Yes, 8 (read from the DUT parameters in A8). The width also sets the sequence item widths through a factory override |
| SDT | `driver` (PRODUCER / CONSUMER) | None | Yes, PRODUCER for CIF0-2, CONSUMER for the MIF |
| SDT | `is_active`, `vif` | ACTIVE, None | `vif` is set by the base test |
| SDT | `num_consumer_seq` | None (infinite) | No, the consumer response sequence runs until the test stops it |
| SDT | `enable_transaction_coverage`, `enable_delay_coverage`, `seq_item_override`, `rd_data_no_ack_value` | True, True, DEFAULT, 'X' | No |
| sSDT | `driver_type`, `is_active`, `vif`, `DATA_WIDTH` | None, ACTIVE, None, 8 | Passive CRC agent, only the monitor and coverage are used |

**Sequences provided.** SDT: `cl_sdt_single_seq` (one item, with delay), `cl_sdt_single_zd_seq` (zero delay), `cl_sdt_count_seq` (random number of random items) and `cl_sdt_consumer_rsp_seq` (the consumer side: random responses and ack delays). sSDT: `cl_ssdt_basic_seq` (sends the item as is) and `cl_ssdt_default_seq` (randomizes the item).

**Integration.** (1) `cl_marb_tb_config` holds one configuration object per UVC. (2) The base test creates the SDT and sSDT interfaces, sets the widths, assigns them to the configurations and connects them to the `c0_*`, `c1_*`, `c2_*`, `m_*` and `crc_*` pins. (3) The environment creates the agents and gives each its configuration through the ConfigDB, plus the driver queues. (4) The agent sequencers are connected to the virtual sequencer. The minimal test (`cl_marb_minimal_test`) writes and reads through CIF0 and CIF1 in static and dynamic mode, and lets all three clients request at the same time to show the priority order.

[FILL: updated testbench diagram]

[FILL: waveform plots of `cl_marb_minimal_test`: a write and a read, static mode (expected service order CIF0, CIF1, CIF2 for simultaneous requests) and dynamic mode with priorities 10/200/100 (expected order CIF1, CIF2, CIF0)]

## 4 A3 Coverage

[FILL: "A3: Basic UVC coverage" - coverage report of the minimal test]

**Is the coverage provided by the UVCs sufficient for the verification plan?** No. The SDT covergroups cover what a transaction looks like on one interface (access type, address and data ranges, delay) and the sSDT covergroup covers three data bins. They know nothing about the arbiter: which register configuration was active, which clients requested at the same time, which client won, or the CRC value distribution. DR04-DR09 need information about the configuration and the arbitration.

**Which additional coverpoints are needed?** Register configuration (implemented below). Arbitration scenarios: the set of simultaneously requesting clients (7 non-empty sets) crossed with the priority order and the served client; ties between priorities; transitions static to dynamic and back; priority change while traffic has just finished; MIF ack delay while several clients wait; CRC value bins.

**Register coverage** (`covergroup_marb_reg`): `cp_enable`, `cp_mode` (guard enable == 1), `cp_prio0/1/2` (guard enable == 1 and dynamic mode, bins min, low, mid, high, max) and `cross_enable_mode`. The covergroup is instantiated in the base sequence and sampled once per register configuration after the stimuli (`sample_register_coverage`).

[FILL: "A3: Basic register coverage"]

**Why sample after the stimuli?** The register model is updated when a register write has finished, and in dynamic mode the DUT needs 6 cycles to sort the priorities. A configuration only counts as covered if it was applied and the traffic under it completed without hanging. Sampling before the stimuli would credit configurations that never ran or that stopped the test, and the coverage would not show what the checkers had a chance to verify.

**What additional testcases are needed?** A test with the arbiter disabled in both modes, one with static mode, and dynamic configurations that visit all priority value ranges for each client. `cl_marb_prio_sweep_test` does this (also all six strict orderings and ties).

**Is it possible to close the cross coverage?** Not completely. `cp_mode` is only sampled when enable == 1, so the two cross bins with enable == 0 (disabled/static, disabled/dynamic) can never be hit. The reachable maximum is 2 of 4 bins (50 %). The cross should be restricted to the enabled case (or the guard on `cp_mode` removed) to make it closable.

## 5 A4 Fully random test

`cl_marb_random_seq` (pyvsc `randobj`) runs a random number of register configurations. Each configuration randomizes enable, mode, the three priorities and the number of transactions per client (`cl_marb_random_cfg`), applies it with the design rules (disable, write priorities, wait for the sort, enable), lets the three clients send random SDT transactions concurrently (`cl_sdt_count_seq`) and samples the register coverage. The amount of stimuli is scaled with `MARB_NUM_CONFIGS` and `MARB_MAX_TRANS`.

[FILL: "A4 Coverage"; run with different transaction counts, e.g. MARB_NUM_CONFIGS = 5, 20, 100]

**Which aspects can and should be randomized?** Register configuration (enable, mode, priorities), number of transactions per client, access type, address, data, delay before a request, the MIF ack delay, the overlap of requests between the clients, and the clock period and reset length (already random in the base test). **Not** randomized without control: things the requirements make illegal or undefined: changing the priorities or the mode while enabled (DR06), enabling in dynamic mode before the sort has finished (DR07) and traffic while the arbiter is disabled (it is only completed after enabling, see `cl_marb_pending_test`). They are excluded by the constraint `c_traffic` and by `configure()`, and could be added as negative tests.

**How can timing, sequence items, priorities, and other values be constrained?** With pyvsc: class constraints (`c_enable`, `c_mode`, `c_prio*`, `c_traffic`), `dist` weights (e.g. 10 % each for priority 0 and 255 so the corners are hit, 90 % of enable), `if_then` implications (disabled implies no traffic), `randomize_with` from a test (`num_configs == 50`), soft constraints (default consumer delay) and non-random knobs (`max_trans`). Timing is constrained through the delay fields: the delay before a request (0-15 ns) and the consumer delay (at most 5 cycles). Priorities can be forced equal (`prio0 == prio1`) to hit ties, or restricted to a range to focus on a bin.

**Which coverpoints are hit, which are not, and why?** [FILL: from the A4 report. Expectation from the code:] `cp_enable` (both bins; disabled is hit by the 10 % weight) and `cp_mode` are hit after a few configurations. The priority bins min and max are hit through the explicit 10 % weights, low, mid and high through the 80 % range. The SDT `cg_fulltrans` cross (2 x 3 x 3 = 18 bins) is hit with enough transactions. Not hit: the cross bins with enable == 0 (unreachable, see A3); the `cg_delays` bins above the configured maximum consumer delay of 5 can only be hit through waiting behind other clients, so `>15` is rarely reached; scenarios needing a specific action (disabled with pending requests, reset during traffic, mode change right after traffic) are not generated by the random sequence.

**What changes when the number of transactions increases?** Coverage rises quickly, then saturates: remaining bins are either unreachable by construction or need targeted stimulus. Rare combinations (corner priorities with ties) and the 18 SDT cross bins fill up, the run time grows roughly linearly, and the result becomes less dependent on the seed. [FILL: numbers for the three runs]

**Which additional tests would be needed to close coverage?** The priority sweep (ties, all orderings), configurations with the arbiter disabled, long MIF delays for the upper delay bins, and tests for the arbitration coverage listed in A3. A restricted cross for the register covergroup.

## 6 A5 SDT and sSDT protocol checkers

`if_sdt_assert_check` (`uvc/sdt/sdt_if_assertions.py`) implements the five SDT protocol requirements PR1-PR5 as five parallel coroutines, in the same style as the provided sSDT checker. It is instantiated for CIF0, CIF1, CIF2 and the MIF; the provided `if_ssdt_assert_check` is instantiated for the CRC interface. Both are started in the environment run phase, and their `passed` flags are asserted in the check phase so that a violation fails the test.

**How does the checker design translate the SDT protocol requirements into assertions?** Each invariant is one coroutine that samples at `RisingEdge(clk)` followed by `ReadOnly()`, so signals are stable and the check is synchronous to the clock. The checks are only active when reset is 0. PR1 (single request): `not (rd == 1 and wr == 1)`. PR2 (address validity): `(rd or wr) -> addr has no X/Z`. PR3 (write data validity): `wr -> wr_data has no X/Z`. PR4 (ack validity): `ack -> (rd or wr)`. PR5 (read data validity): `(ack and rd) -> rd_data has no X/Z`. The implication form is implemented as "evaluate the consequent only when the antecedent holds", so idle values (the producer drives X on addr when idle) do not cause failures. X detection compares each bit of the value string with 0/1. A violation increments a per-requirement counter, prints the time and message and clears `passed`. `cl_marb_sdt_checker_test` forces each violation (PR1-PR4) on CIF1 while the arbiter is disabled and asserts that the right checker reports it. PR5 has no negative test in the simulation, because the SDT monitor would fail on an X read value; the logic of all five checks is also exercised by `tools/sdt_checker_unit_test.py`, which runs without a simulator.

## 7 A6 Reference model and scoreboard

* `cl_marb_seq_item` extends `cl_sdt_seq_item` with an 8 bit `crc` field and its own `__eq__` (access, addr, data and crc), `do_copy` and `__str__`.
* `cl_marb_ref_model` (`uvm_subscriber`) receives the transactions of all three CIF monitors and sends a `cl_marb_seq_item` with the CRC8 (polynomial 0x07, MSB first, over `{addr, data}`) through an analysis port. The function was checked against the CRC-8/SMBUS test vector (`"123456789"` gives `0xF4`) and against the example of the assignment waveform (`{0x01, 0xcb}` gives `0x6a`, `{0xe7, 0xff}` gives `0xdb`).
* `cl_marb_mif_crc_connector` (`uvm_component`) has two `uvm_tlm_analysis_fifo` (MIF and CRC monitors) and an analysis port; it merges one MIF item and one CRC item into a `cl_marb_seq_item`.
* `cl_marb_scb` compares each item of the connector with the next item of the reference model and counts successes and failures; `check_phase` asserts that there are no failures.

[FILL: updated testbench diagram with the reference model and scoreboard (see the sketch in section 1)]

**What does the reference model do?** It models the function of the arbiter on transaction level: every transaction accepted by a CIF is forwarded unchanged to the MIF with its CRC8. The comparison with the MIF-CRC transaction therefore checks that the address, write data and read data reach the right place and that the CRC is correct.

**What does the reference model not do?** It has no timing and does not model the arbitration: which client is served first, the priorities, the registers and the enable bit, the ack timing, the CRC valid timing. The monitors report a transaction only after the ack, when the arbitration has already happened, so TLM comparison can not check it. It relies on DR08 (one transaction at a time) for the ordering. Arbitration and timing are checked by the timing checker (A7).

## 8 A7 Memory Arbiter timing checker

`cl_marb_timing_checker` observes the three CIF interfaces, the MIF and the CRC interface on pin level and gets the register model in the environment connect phase (the same way the virtual sequencer gets it). It samples every clock cycle at `RisingEdge + ReadOnly`, outside reset.

| ID | Requirement | Assertion |
|---|---|---|
| ARB1 | DR09, DR04, DR05 | The acknowledged CIF is the highest priority one among the clients requesting when the arbiter selected (the cycle before the MIF request starts). Static: CIF0, CIF1, CIF2. Dynamic: highest priority value first, ties by index |
| ARB2 | DR08 | At most one CIF ack per cycle (the multiple acknowledge checker) |
| ARB3 | DR10 | A CIF ack only together with the MIF ack and only for a requesting client; every MIF ack closes with exactly one CIF ack |
| ARB4 | DR03 | At the ack, MIF rd, wr, addr (and wr_data for writes) equal those of the acknowledged CIF |
| ARB5 | DR06 | No MIF access while the register model says disabled |
| ARB6 | | No MIF access when no client requested |
| ARB7 | DR13 | CRC valid equals the MIF ack in every cycle |
| ARB8 | DR15 | A request is not aborted: rd, wr and addr of a CIF stay unchanged until the acknowledge |

**How does the checker design translate the Memory Arbiter requirements into assertions?** The arbiter selects a client at the clock edge where it leaves idle, from the requests and priority list of the cycle before. The checker therefore remembers the request vector of the previous cycle, detects the start of a MIF transaction (rd or wr rising) and computes the expected winner from that vector and the priority order derived from the register model (mode, priorities). At the MIF ack it compares the expected winner with the acknowledged CIF. The register model is updated when a register write completes and the DUT needs time to apply a change, so ARB1 is only evaluated when the configuration has been stable for `CTRL_SETTLE_CYCLES` (3) cycles, and in dynamic mode for `dprio_reg_write_delay + 2` cycles after a priority write. ARB5 is deferred by 6 cycles so that a late register model update does not give a false failure. The number of checked and unchecked arbitrations is reported in the check phase.

**Validation of the checker.** `tools/timing_checker_model_test.py` runs the checker against a cycle based Python port of the arbiter FSM and priority logic: 40 of 40 random runs pass (1065 arbitrations checked in the last run), an arbiter with reversed priorities is detected in 20 of 20 runs, and clients that withdraw requests (DR15) are detected by ARB8 in 20 of 20 runs. This validates the checker logic and the timing assumptions against the RTL, not the RTL itself. Further checks that need no simulator: `tools/pyvsc_unit_check.py` runs the covergroups (including the `iff` guards), constraints, sequence items and the reference model with the real pyvsc/pyuvm libraries, and `tools/env_wiring_check.py` builds the complete UVM hierarchy against a fake DUT (ConfigDB, factory, TLM connections, non-default widths).

## 9 Results

[FILL: table of tests and result (PASS/FAIL) from `make regression` and the merged coverage:]

| Test | Purpose | Result |
|---|---|---|
| cl_marb_minimal_test | A2 minimal | [FILL] |
| cl_marb_prio_sweep_test | all priority configurations | [FILL] |
| cl_marb_random_test | A4 | [FILL] |
| cl_marb_random_long_test | A4, many transactions | [FILL] |
| cl_marb_pending_test | requests pending while disabled complete after enabling (DR15, DR06) | [FILL] |
| cl_marb_sdt_checker_test | negative test of the SDT checkers | [FILL] |
| cl_marb_dyn_default_prio_demo | RTL finding BUG-1, expected to fail | [FILL] |

**Finding BUG-1 (from reading the RTL, confirm with the demo test).** DR09 says the default priority is 0 for all clients and equal priorities are served CIF1, CIF2, CIF3. In `priority_sel.sv` the dynamic priority list is loaded from the sorters, and the sorters are only started by a write to the dynamic priority register (`dprio_wstrb`). After reset the sorters hold client 0 in all positions, so in dynamic mode without a write to the register only client 0 is selected: a request from another client causes an acknowledge to client 0 and the requesting client is never served. The regression always writes the priorities before using dynamic mode. `cl_marb_dyn_default_prio_demo` shows the failure; the timing checker reports it as ARB1/ARB3.

## 10 A8 Additional tasks

1. **Coverage closure.** [FILL: what was missing after A4 and "A8: Closed Coverage"]. Tests: `cl_marb_prio_sweep_test` closes the register bins and priority orderings. Not closable: the enable == 0 cross bins (section 4).
2. **Multiple ACK checker.** ARB2 of the timing checker.
3. **Test the checkers.** The SDT checkers are verified by `cl_marb_sdt_checker_test` (each violation is forced and must be reported). The sSDT checkers are the provided ones. The timing checker is verified against the Python model, including a broken arbiter. **Are all assertions exercised?** Not all: ARB2-ARB8 never fail on the correct RTL; ARB1 and ARB8 are shown to fire (on the Python model). Mutated RTL versions (`make RTL_VERSION=<dir>`) for each assertion would close this, they are not implemented.
4. **Parametrization.** The base test reads `ADDR_WIDTH` and `DATA_WIDTH` from the DUT (`cocotb.top`), sets the widths in the configuration; the SDT coverage bins and the reference model use them. Run with `make ADDR_WIDTH=12 DATA_WIDTH=16 <test>`. [FILL: result for at least one non-default width]
5. **Parameter coverage.** `covergroup_marb_param` (address and data width bins small, default, large, and their cross). Closed by merging runs with different parameters.

## 11 Tricky and special code

* **Sampling alignment in the timing checker** (`cl_marb_timing_checker.py`). The testbench drives its signals right after the clock edge, so at `RisingEdge + ReadOnly` the values of the cycle before are exactly what the DUT sampled at the edge. The arbiter's selection is therefore compared with the request vector of the previous sample, not the current one.
* **Settle guards.** The register model is updated when an APB write returns, the DUT applies it a few cycles earlier or later, and the priority sort takes `dprio_reg_write_delay` cycles. ARB1 is only evaluated when the configuration has been stable for long enough, and ARB5 is deferred, so valid register transitions never give false failures. Unchecked arbitrations are counted and reported.
* **Design-rule-aware stimulus** (`cl_marb_tb_base_seq.configure`): disable in the current mode, change the mode only while disabled, write the priorities, wait for the sort, enable, then read the registers back. In dynamic mode the priorities are always written, because the DUT only starts sorting on a write.
* **Coverage guards** (`cl_marb_coverage.py`): `cp_mode` is guarded by `enable == 1`; the priority coverpoints by an extra sample argument `dyn_en`, derived in a wrapper so the sampling call keeps the signature required by the assignment. The reachable maximum of the cross is explained in section 4.
* **Scalable random test** (`cl_marb_random_seq.py`): the number of configurations is a *soft* constraint, so `randomize_with` from a test can ask for more; the transaction limit is a non-random `vsc.uint8_t` knob that is changed before randomizing.
* **Width independence:** the testbench reads `ADDR_WIDTH` and `DATA_WIDTH` from the DUT; the SDT covergroup bins, reference model and connector use them.

## 12 Known limitations

Reset in the middle of traffic, changing the mode or the priorities while enabled and enabling in dynamic mode before the sort has finished are not stimulated. There is no simulation test for PR5 of the SDT protocol. The CRC width is fixed to 8 bit. The timing checker is validated against a model of the RTL, not against mutated RTL.

## 13 Use of generative AI

[State where, how and when AI tools were used, as required by the DTU rules for the course.]
