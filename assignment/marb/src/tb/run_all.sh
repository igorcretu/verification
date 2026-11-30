#!/usr/bin/env bash
# Runs the complete verification flow and collects everything the report needs in ./results
#
#   cd assignment/marb/src/tb
#   source <repo>/.venv/bin/activate      # the course virtual environment
#   bash run_all.sh                       # about 10-30 minutes, depending on the machine
#
# Output (./results):
#   <name>.log               full simulator output of the run
#   <name>.results.xml       cocotb result file (pass/fail of the test)
#   <name>_cov.txt / .xml    coverage report of the run (txt for the report, xml for pyucis-viewer)
#   waves/<name>.*           waveform of the run (open with surfer / gtkwave)
#   summary.txt              pass/fail table
#
# A failing test does not stop the script. cl_marb_dyn_default_prio_demo is EXPECTED to fail (RTL finding BUG-1).

set -u
cd "$(dirname "$0")"

RESULTS=results
rm -rf "$RESULTS"
mkdir -p "$RESULTS/waves" sim_build

SUMMARY="$RESULTS/summary.txt"
: > "$SUMMARY"

# Versions and configuration of the regression (results have to be reproducible).
# A run is reproduced with the seed of results/summary.txt:  COCOTB_RANDOM_SEED=<seed> make <test> <variables>
# All runs can be repeated with a given seed:  SEED=<seed> bash run_all.sh
if [ -n "${SEED:-}" ]; then export COCOTB_RANDOM_SEED="$SEED"; fi
{
    echo "date:      $(date -u +%Y-%m-%dT%H:%M:%SZ)"
    echo "git:       $(git rev-parse --short HEAD 2>/dev/null || echo unknown)"
    echo "python:    $(python --version 2>&1)"
    echo "simulator: $(iverilog -V 2>/dev/null | head -n 1)"
    pip list 2>/dev/null | grep -iE '^(cocotb|pyuvm|pyvsc|pyucis|pyboolector) '
    echo "fixed seed for all runs (SEED): ${SEED:-none, every run is seeded randomly}"
} > "$RESULTS/versions.txt"

# run_one <name> <make target> <expected: pass|fail> [make variables...]
run_one() {
    local name="$1" target="$2" expected="$3"
    shift 3
    echo "=== $name ($target $*)"
    # a separate build directory per run, so changed DUT parameters force a recompile
    local simbuild="sim_build_${name}"
    rm -rf "$simbuild"
    mkdir -p "$simbuild"
    make "$target" SIM_BUILD="$simbuild" "$@" > "$RESULTS/$name.log" 2>&1
    local rc=$?

    local status="UNKNOWN"
    local xml="$simbuild/results.xml"
    if [ -f "$xml" ]; then
        cp "$xml" "$RESULTS/$name.results.xml"
        if grep -q "<failure\|<error" "$xml"; then status="FAIL"; else status="PASS"; fi
    elif [ $rc -ne 0 ]; then
        status="ERROR"
    fi

    # coverage reports are written to sim_build/ by the base test (<test class>_<number>_cov.*),
    # copy the ones of this run with the run name
    for ext in txt xml; do
        [ -f "sim_build/${target}_0_cov.$ext" ] && cp "sim_build/${target}_0_cov.$ext" "$RESULTS/${name}_cov.$ext"
    done
    rm -f sim_build/*_cov.txt sim_build/*_cov.xml
    for w in "$simbuild"/*.fst "$simbuild"/*.vcd; do
        [ -f "$w" ] && cp "$w" "$RESULTS/waves/${name}.${w##*.}"
    done

    local verdict
    if [ "$status" = "PASS" ] && [ "$expected" = "pass" ]; then verdict="ok"
    elif [ "$status" = "FAIL" ] && [ "$expected" = "fail" ]; then verdict="ok (expected failure)"
    else verdict="CHECK THE LOG"; fi
    local seed
    seed=$(grep -m1 -oE "Seeding Python random module with [0-9]+" "$RESULTS/$name.log" | grep -oE "[0-9]+$")
    printf "%-34s %-8s expected %-5s -> %-22s seed %s\n" "$name" "$status" "$expected" "$verdict" "${seed:-unknown}" | tee -a "$SUMMARY"
}

# --- Regression (A2, A3, A4, A5, A7, A8)
run_one minimal           cl_marb_minimal_test        pass
run_one prio_sweep        cl_marb_prio_sweep_test     pass
run_one pending           cl_marb_pending_test        pass
run_one sdt_checker       cl_marb_sdt_checker_test    pass
run_one neg_test          cl_marb_neg_test            pass
run_one random            cl_marb_random_test         pass
run_one random_long       cl_marb_random_long_test    pass

# --- A4: experiment with the number of transactions
run_one random_small      cl_marb_random_test         pass MARB_NUM_CONFIGS=2  MARB_MAX_TRANS=3
run_one random_medium     cl_marb_random_test         pass MARB_NUM_CONFIGS=10 MARB_MAX_TRANS=10
run_one random_large      cl_marb_random_test         pass MARB_NUM_CONFIGS=60 MARB_MAX_TRANS=20

# --- A8: DUT parameters, all combinations of the width bins of the parameter coverage (small, default, large)
for a in 4 8 12; do
    for d in 4 8 16; do
        run_one "params_${a}_${d}" cl_marb_random_test pass ADDR_WIDTH=$a DATA_WIDTH=$d MARB_NUM_CONFIGS=6
    done
done

# --- RTL finding BUG-1 (client with dynamic priority 0), expected to fail
run_one dyn_default_prio  cl_marb_dyn_default_prio_demo fail
run_one zero_prio_demo    cl_marb_zero_prio_demo      fail

# --- A8.3: mutated RTL, every checker of the arbitration has to detect its bug
# (the coverage of these runs is not merged, the DUT is broken on purpose)
run_mutant() {
    local name="$1" target="$2" rtl="$3" tag="$4"
    echo "=== $name ($target on $rtl, expecting \"$tag\")"
    local simbuild="sim_build_${name}"
    rm -rf "$simbuild"
    mkdir -p "$simbuild" sim_build
    timeout 300 make "$target" SIM_BUILD="$simbuild" RTL_VERSION="$rtl" > "$RESULTS/$name.log" 2>&1
    rm -f sim_build/*_cov.txt sim_build/*_cov.xml
    local status verdict
    if grep -q "$tag" "$RESULTS/$name.log"; then status="DETECTED"; verdict="ok"; else status="MISSED"; verdict="CHECK THE LOG"; fi
    printf "%-34s %-8s expected %-17s -> %s\n" "$name" "$status" "$tag" "$verdict" | tee -a "$SUMMARY"
}

python tools/make_mutants.py ../rtl .. > "$RESULTS/mutants.log" 2>&1
run_mutant mut_arb1 cl_marb_prio_sweep_test rtl_mut_arb1 "ARB1 violated"
run_mutant mut_arb2 cl_marb_prio_sweep_test rtl_mut_arb2 "ARB2 violated"
run_mutant mut_arb3 cl_marb_prio_sweep_test rtl_mut_arb3 "ARB3 violated"
run_mutant mut_arb4 cl_marb_prio_sweep_test rtl_mut_arb4 "ARB4 violated"
run_mutant mut_arb5 cl_marb_pending_test    rtl_mut_arb5 "ARB5 violated"
run_mutant mut_arb6 cl_marb_minimal_test    rtl_mut_arb6 "ARB6 violated"
run_mutant mut_arb7 cl_marb_minimal_test    rtl_mut_arb7 "ARB7 violated"
run_mutant mut_crc  cl_marb_minimal_test    rtl_mut_crc  "Mismatch: DUT"

# --- Inverse testing of the scoreboard: a wrong reference model has to be caught by the scoreboard
echo "=== ref_fault (cl_marb_minimal_test with a fault in the reference model, expecting \"Mismatch: DUT\")"
rm -rf sim_build_ref_fault; mkdir -p sim_build_ref_fault sim_build
MARB_INJECT_REF_FAULT=1 timeout 300 make cl_marb_minimal_test SIM_BUILD=sim_build_ref_fault > "$RESULTS/ref_fault.log" 2>&1
rm -f sim_build/*_cov.txt sim_build/*_cov.xml
if grep -q "Mismatch: DUT" "$RESULTS/ref_fault.log"; then rf_status="DETECTED"; rf_verdict="ok"; else rf_status="MISSED"; rf_verdict="CHECK THE LOG"; fi
printf "%-34s %-8s expected %-17s -> %s\n" "ref_fault" "$rf_status" "Mismatch: DUT" "$rf_verdict" | tee -a "$SUMMARY"
rm -rf ../rtl_mut_*

# --- Merged coverage (all runs)
if command -v pyucis >/dev/null 2>&1; then
    pyucis merge --out "$RESULTS/merged_cov.xml" "$RESULTS"/*_cov.xml > "$RESULTS/merge.log" 2>&1 \
        && pyucis report --input-format xml --output-format txt --out "$RESULTS/merged_report.txt" "$RESULTS/merged_cov.xml" >> "$RESULTS/merge.log" 2>&1 \
        && echo "merged coverage: $RESULTS/merged_cov.xml, $RESULTS/merged_report.txt (view: pyucis-viewer $RESULTS/merged_cov.xml)" | tee -a "$SUMMARY"
fi

# the simulation builds are only needed during the run
rm -rf sim_build_*

echo
echo "Summary:"
cat "$SUMMARY"
echo
echo "Everything is in $(pwd)/$RESULTS"
