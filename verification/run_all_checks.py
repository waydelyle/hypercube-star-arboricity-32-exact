#!/usr/bin/env python3
"""
End-to-end verification suite for hypercube-star-arboricity-32-exact.

Runs five independent verification stages:
1. All 32 canonical quotient witnesses (19 odd + 13 even) verified by BOTH
   the standalone Python verifier and the zero-shared-code compiled C++20 verifier.
2. Explicit full-hypercube Q_n materialization and star-forest checks on
   Q_5 (32V, 80E), Q_6 (64V, 192E), Q_9 (512V, 2,304E), and Q_11 (2,048V, 11,264E).
3. Exact lower bounds, n = 1 separation, KMS (2014) Theorem 1/Theorem 3/Corollary 4
   comparisons, explicit corollary verification on all 2,017 even n in [64, 4096],
   and recomputed product-bound checks (123 displayed-formula wins, 819 product wins).
4. Standalone pure-Python RUP replay of the archived Q_4 (k = 3) UNSAT DRAT proof.
5. 18 hostile negative controls covering schema, graph, star-forest, multigraph,
   and DRAT proof corruptions (all 18 must be strictly rejected).
"""

import copy
import json
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "verification"))

import verify_bounds
import verify_drat_rup
import verify_sa_hypercube


def run_hostile_negative_controls():
    q11_path = ROOT / "witnesses" / "q11_k07.json"
    q6_path = ROOT / "verification" / "calibration_q6_k04.json"
    base_q11 = json.loads(q11_path.read_text(encoding="utf-8"))
    base_q6 = json.loads(q6_path.read_text(encoding="utf-8"))

    controls = []

    # 1. Missing single edge
    c = copy.deepcopy(base_q11)
    c["edges"].pop()
    controls.append(("missing_edge", c))

    # 2. Extra duplicate edge
    c = copy.deepcopy(base_q11)
    c["edges"].append(copy.deepcopy(c["edges"][0]))
    controls.append(("extra_duplicate_edge", c))

    # 3. Same-length duplicate replacement (replace last edge with copy of first)
    c = copy.deepcopy(base_q11)
    c["edges"][-1] = copy.deepcopy(c["edges"][0])
    controls.append(("same_length_duplicate_replace", c))

    # 4. Wrong endpoint XOR
    c = copy.deepcopy(base_q11)
    c["edges"][0]["v"] = (c["edges"][0]["v"] ^ 1) % (1 << c["m"])
    controls.append(("wrong_endpoint_xor", c))

    # 5. Forged generator field in edge record
    c = copy.deepcopy(base_q11)
    c["edges"][0]["gen"] = c["edges"][0]["gen"] ^ 1
    controls.append(("forged_edge_gen", c))

    # 6. Zero generator
    c = copy.deepcopy(base_q11)
    c["generators"][0] = 0
    controls.append(("zero_generator", c))

    # 7. Out-of-range color
    c = copy.deepcopy(base_q11)
    c["edges"][0]["color"] = c["k"]
    controls.append(("out_of_range_color", c))

    # 8. Boolean endpoint (JSON bool instead of int)
    c = copy.deepcopy(base_q11)
    c["edges"][0]["u"] = False
    controls.append(("boolean_endpoint", c))

    # 9. Unused / missing color class (increase k by 1)
    c = copy.deepcopy(base_q11)
    c["k"] = c["k"] + 1
    controls.append(("unused_color_class", c))

    # 10. Forced monochromatic P_4 (0-5-3-4 in color 0, preserving exact edge multiset)
    c = copy.deepcopy(base_q11)
    p4_pairs = {(0, 5), (3, 5), (3, 4)}
    recolored = 0
    for e in c["edges"]:
        a, b = (e["u"], e["v"]) if e["u"] < e["v"] else (e["v"], e["u"])
        if (a, b) in p4_pairs:
            e["color"] = 0
            recolored += 1
    assert recolored == 3
    controls.append(("forced_monochromatic_P4", c))

    # 11. Forced monochromatic C_4 (0-5-3-6-0 in color 0)
    c = copy.deepcopy(base_q11)
    c4_pairs = {(0, 5), (3, 5), (3, 6), (0, 6)}
    recolored = 0
    for e in c["edges"]:
        a, b = (e["u"], e["v"]) if e["u"] < e["v"] else (e["v"], e["u"])
        if (a, b) in c4_pairs:
            e["color"] = 0
            recolored += 1
    assert recolored == 4
    controls.append(("forced_monochromatic_C4", c))

    # 12. Same-color parallel edges in multigraph quotient (Q_6 2K_4 lift)
    c = copy.deepcopy(base_q6)
    target_pair = (c["edges"][0]["u"], c["edges"][0]["v"])
    hit = 0
    for e in c["edges"]:
        if (e["u"], e["v"]) == target_pair or (e["v"], e["u"]) == target_pair:
            e["color"] = 0
            hit += 1
    assert hit >= 2
    controls.append(("same_color_parallel_edges", c))

    # 13. Claimed extra rank (m + 1 so generators do not span F_2^{m+1})
    c = copy.deepcopy(base_q11)
    c["m"] = c["m"] + 1
    controls.append(("deficient_span_extra_rank", c))

    # 14. Negative coordinate index
    c = copy.deepcopy(base_q11)
    c["edges"][0]["coord"] = -1
    controls.append(("negative_coord", c))

    # 15. Self-loop edge
    c = copy.deepcopy(base_q11)
    c["edges"][0]["v"] = c["edges"][0]["u"]
    controls.append(("self_loop", c))

    # 16. Truncated generator list
    c = copy.deepcopy(base_q11)
    c["generators"].pop()
    controls.append(("truncated_generators", c))

    # 17. Swapped coordinate index mismatch
    c = copy.deepcopy(base_q11)
    c["edges"][0]["coord"] = 1
    controls.append(("coord_gen_mismatch", c))

    passed_rejections = 0
    for name, payload in controls:
        ok, reason, _ = verify_sa_hypercube.verify_witness_dict(payload, materialize_full_qn=False)
        if ok:
            raise AssertionError(f"Hostile negative control '{name}' unexpectedly PASSED!")
        passed_rejections += 1

    # 18. Corrupted DRAT proof (replace final empty clause with an invalid non-RUP unit)
    with tempfile.TemporaryDirectory() as td:
        bad_drat = Path(td) / "bad.drat"
        bad_drat.write_text("1 0\n0\n", encoding="utf-8")
        try:
            verify_drat_rup.verify_rup_proof(ROOT / "certificates" / "q4_k3.cnf", bad_drat)
        except ValueError:
            passed_rejections += 1
        else:
            raise AssertionError("Hostile DRAT control unexpectedly PASSED!")

    assert passed_rejections == 18
    print(f"[PASS] Hostile negative controls: {passed_rejections}/18 strictly rejected")
    return passed_rejections


def main():
    print("=== Stage 1: Canonical 32/32 Quotient Witnesses (Python + Independent C++20) ===")
    witness_files = sorted((ROOT / "witnesses").glob("q*_k*.json"))
    assert len(witness_files) == 32, f"Expected 32 witness files, found {len(witness_files)}"

    with tempfile.TemporaryDirectory() as td:
        cpp_bin = Path(td) / "verify_sa_independent"
        subprocess.run(
            ["g++", "-O3", "-std=c++20", str(ROOT / "verification" / "verify_sa_independent.cpp"), "-o", str(cpp_bin)],
            check=True,
        )

        total_edges = 0
        odd_count = 0
        even_count = 0
        for wf in witness_files:
            # Python verifier (full expansion for n <= 14, i.e., Q_11)
            ok, msg, info = verify_sa_hypercube.verify_quotient_witness(wf, materialize_full_qn=True)
            assert ok, f"Python verifier failed on {wf.name}: {msg}"
            total_edges += info["quotient_edges"]
            if info["n"] % 2 == 1:
                odd_count += 1
            else:
                even_count += 1

            # C++20 verifier
            res = subprocess.run([str(cpp_bin), str(wf)], capture_output=True, text=True)
            assert res.returncode == 0, f"C++20 verifier failed on {wf.name}: {res.stderr}"

        print(
            f"[PASS] Canonical witnesses: 32/32 passed in BOTH Python and C++20 "
            f"({odd_count} odd + {even_count} even, {total_edges:,} coordinate-labelled quotient edges)"
        )

        print("\n=== Stage 2: Explicit Full-Hypercube Materializations (Q_5, Q_6, Q_9, Q_11) ===")
        full_targets = [
            (ROOT / "verification" / "calibration_q5_k04.json", 5, 4, 32, 80),
            (ROOT / "verification" / "calibration_q6_k04.json", 6, 4, 64, 192),
            (ROOT / "verification" / "calibration_q9_k06.json", 9, 6, 512, 2304),
            (ROOT / "witnesses" / "q11_k07.json", 11, 7, 2048, 11264),
        ]
        for path, exp_n, exp_k, exp_v, exp_e in full_targets:
            ok, msg, info = verify_sa_hypercube.verify_quotient_witness(path, materialize_full_qn=True)
            assert ok and info["full_expanded"], f"Full expansion failed on {path.name}: {msg}"
            assert (info["n"], info["k"], info["full_vertices"], info["full_edges"]) == (exp_n, exp_k, exp_v, exp_e)
            res = subprocess.run([str(cpp_bin), str(path)], capture_output=True, text=True)
            assert res.returncode == 0, f"C++20 full expansion failed on {path.name}: {res.stderr}"
            print(
                f"[PASS] Full Q_{exp_n} (|V|={exp_v:,}, |E|={exp_e:,}, k={exp_k}): "
                f"edge counts={info['full_color_counts']}"
            )

    print("\n=== Stage 3: Exact Lower Bounds, KMS (2014) Comparisons, and [64, 4096] Product Bounds ===")
    verify_bounds.verify_all()

    print("\n=== Stage 4: Archived Q_4 (k = 3) UNSAT DRAT Proof Replay ===")
    rup_res = verify_drat_rup.verify_rup_proof(
        ROOT / "certificates" / "q4_k3.cnf",
        ROOT / "certificates" / "q4_k3.drat",
        check_q4_encoding=True,
    )
    print(
        f"[PASS] Q_4 (k = 3) UNSAT DRAT proof: {rup_res['vars']} vars, {rup_res['orig_clauses']} clauses, "
        f"{rup_res['additions_verified']:,} additions verified by pure-Python RUP "
        f"(empty clause at line {rup_res['empty_clause_line']:,})"
    )

    print("\n=== Stage 5: Hostile Negative Controls ===")
    run_hostile_negative_controls()

    print("\n[ALL VERIFICATION STAGES PASSED]")


if __name__ == "__main__":
    main()
