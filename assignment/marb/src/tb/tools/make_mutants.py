"""Creates mutated copies of the Memory Arbiter RTL for the verification of the checkers (A8.3).

    python tools/make_mutants.py <rtl dir> <output dir>

Each mutant is a copy of the RTL directory (<output dir>/rtl_mut_<name>) with one deliberate bug. A test run on a
mutant must be failed by the checker it is aimed at. Run a test on a mutant with
    make <test> RTL_VERSION=rtl_mut_<name>
(RTL_VERSION is the name of the RTL directory next to the rtl directory, see the Makefile).

    name   file                    bug                                                    aimed at   test
    arb1   priority_sel.sv         the static priority order is reversed                  ARB1       cl_marb_prio_sweep_test
    arb2   mem_arb.sv              all CIFs are acknowledged                              ARB2       cl_marb_prio_sweep_test
    arb3   mem_arb.sv              the CIF ack does not wait for the MIF ack              ARB3       cl_marb_prio_sweep_test
    arb4   mem_arb.sv              the MIF write data is inverted                         ARB4       cl_marb_prio_sweep_test
    arb5   mem_arb.sv              the MIF is accessed while the arbiter is disabled      ARB5       cl_marb_pending_test
    arb6   mem_arb.sv              the MIF is accessed when no client requests            ARB6       cl_marb_minimal_test
    arb7   mem_arb_wrapper.sv      the CRC is only valid for reads                        ARB7       cl_marb_minimal_test
    crc    crc8.sv                 wrong CRC polynomial (0x09 instead of 0x07)            scoreboard cl_marb_minimal_test
"""
import os
import re
import shutil
import sys

# name: (file, regular expression of the original code, replacement)
MUTANTS = {
    "arb1": ("priority_sel.sv", r"assign client_list_static\[j\]\s*=\s*j;",
             "assign client_list_static[j] = MEM_ARB_CLIENTS_P-1-j;"),
    "arb2": ("mem_arb.sv", r"cif_ack\[cif_select\]\s*=\s*m_ack;",
             "for (int k = 0; k < MEM_ARB_CLIENTS_P; k++) cif_ack[k] = m_ack;"),
    "arb3": ("mem_arb.sv", r"cif_ack\[cif_select\]\s*=\s*m_ack;",
             "cif_ack[cif_select] = 1'b1;"),
    "arb4": ("mem_arb.sv", r"m_wr_data\s*=\s*cif_wr_data\[cif_select\];",
             "m_wr_data = ~cif_wr_data[cif_select];"),
    "arb5": ("mem_arb.sv", r"if \( \|cif_req && !m_ack && ctrl_reg\.en\) begin",
             "if ( |cif_req && !m_ack) begin"),
    "arb6": ("mem_arb.sv", r"if \( \|cif_req && !m_ack && ctrl_reg\.en\) begin",
             "if ( !m_ack && ctrl_reg.en) begin"),
    "arb7": ("mem_arb_wrapper.sv", r"\.valid_in\(m_ack\),",
             ".valid_in(m_ack & ~m_wr),"),
    "crc": ("crc8.sv", r"POLY = 8'h07;", "POLY = 8'h09;"),
}


def main():
    rtl, out = sys.argv[1], sys.argv[2]
    for name, (filename, pattern, replacement) in MUTANTS.items():
        dst = os.path.join(out, f"rtl_mut_{name}")
        if os.path.exists(dst):
            shutil.rmtree(dst)
        shutil.copytree(rtl, dst)
        path = os.path.join(dst, filename)
        with open(path, encoding="utf-8", newline="") as f:
            text = f.read().replace("\r\n", "\n")
        new, count = re.subn(pattern, replacement, text)
        if count != 1:
            sys.exit(f"mutant {name}: expected exactly one match in {filename}, found {count}")
        with open(path, "w", encoding="utf-8", newline="") as f:
            f.write(new)
        print(f"created {dst}: {filename}")


if __name__ == "__main__":
    main()
