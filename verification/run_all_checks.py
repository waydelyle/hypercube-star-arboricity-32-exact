#!/usr/bin/env python3
"""
End-to-end verification suite for hypercube-star-arboricity-32-exact.

Runs six independent verification stages:
1. All 32 canonical quotient witnesses (19 odd + 13 even) verified by BOTH
   the standalone Python verifier and the zero-shared-code compiled C++20 verifier.
2. Explicit full-hypercube Q_n materialization and star-forest checks on
   Q_5 (32V, 80E), Q_6 (64V, 192E), Q_9 (512V, 2,304E), and Q_11 (2,048V, 11,264E).
3. Exact lower bounds, n = 1 separation, KMS (2014) Theorem 1/Theorem 3/Corollary 4
   comparisons, explicit corollary verification on all 2,017 even n in [64, 4096],
   recomputed product-bound checks, and strict data/records.csv + dead_end_ledger.csv checks.
4. Standalone pure-Python RUP replay of the archived Q_4 (k = 3) UNSAT DRAT proof
   plus archived drat-trim log validation.
5. Closed-schema .zenodo.json metadata (with ORCID ISO 7064 MOD 11-2 checksum),
   prose validation, figure generator preflight check (--check-only), exact
   directory inventory, immutable release SHA-256 inventory, and SHA256SUMS check.
6. Comprehensive hostile negative controls covering witness schema, graph, star-forest,
   multigraph, DRAT proof, strict UTF-8/LF, strict JSON, Zenodo metadata, prose tamper
   with locally refreshed SHA256SUMS, and surplus file rejection.
"""

import argparse
import copy
import hashlib
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
VERIF_DIR = Path(__file__).resolve().parent
if str(VERIF_DIR) not in sys.path:
    sys.path.insert(0, str(VERIF_DIR))

import verify_bounds
import verify_drat_rup
import verify_sa_hypercube
from verify_sa_hypercube import (
    EXPECTED_SHA256SUMS_ENTRIES,
    _require,
    decode_strict_utf8_lf,
    dump_strict_json,
    load_strict_json,
    parse_strict_json,
    python_subprocess_prefix,
    validate_immutable_inventory,
    validate_orcid_checksum,
    validate_prose_files,
    validate_repo_directory_inventory,
    validate_sha256sums,
    validate_zenodo_metadata,
)


def _copy_repo_for_test(src_root: Path, dst_root: Path) -> None:
    def _ignore(dirpath, names):
        return [n for n in names if n in (".git", "__pycache__")]

    shutil.copytree(src_root, dst_root, ignore=_ignore)


def _refresh_local_sha256sums(repo_dir: Path) -> None:
    lines = []
    for rel in sorted(EXPECTED_SHA256SUMS_ENTRIES):
        h = hashlib.sha256((repo_dir / rel).read_bytes()).hexdigest()
        lines.append(f"{h}  {rel}")
    (repo_dir / "SHA256SUMS").write_bytes(("\n".join(lines) + "\n").encode("utf-8"))


def run_hostile_negative_controls(root: Path = ROOT) -> int:
    root_dir = Path(root).resolve()
    q11_path = root_dir / "witnesses" / "q11_k07.json"
    q6_path = root_dir / "verification" / "calibration_q6_k04.json"
    base_q11 = load_strict_json(q11_path)
    base_q6 = load_strict_json(q6_path)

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
    _require(recolored == 3, f"expected 3 edges recolored for P_4 control, got {recolored}")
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
    _require(recolored == 4, f"expected 4 edges recolored for C_4 control, got {recolored}")
    controls.append(("forced_monochromatic_C4", c))

    # 12. Same-color parallel edges in multigraph quotient (Q_6 2K_4 lift)
    c = copy.deepcopy(base_q6)
    target_pair = (c["edges"][0]["u"], c["edges"][0]["v"])
    hit = 0
    for e in c["edges"]:
        if (e["u"], e["v"]) == target_pair or (e["v"], e["u"]) == target_pair:
            e["color"] = 0
            hit += 1
    _require(hit >= 2, f"expected >=2 parallel edges for Q_6 control, got {hit}")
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

    # 18. Closed-schema extra top-level witness key
    c = copy.deepcopy(base_q11)
    c["unexpected"] = True
    controls.append(("surplus_top_key", c))

    # 19. Closed-schema extra edge key
    c = copy.deepcopy(base_q11)
    c["edges"][0]["unexpected"] = 1
    controls.append(("surplus_edge_key", c))

    passed_rejections = 0
    for name, payload in controls:
        ok, _, _ = verify_sa_hypercube.verify_witness_dict(payload, materialize_full_qn=False)
        _require(not ok, f"Hostile negative control '{name}' unexpectedly PASSED!")
        passed_rejections += 1

    # 20. Corrupted DRAT proof (replace final empty clause with an invalid non-RUP unit)
    with tempfile.TemporaryDirectory() as td:
        td_path = Path(td)
        bad_drat = td_path / "bad.drat"
        bad_drat.write_bytes(b"1 0\n0\n")
        try:
            verify_drat_rup.verify_rup_proof(
                root_dir / "certificates" / "q4_k3.cnf",
                bad_drat,
                check_q4_encoding=True,
                verify_immutable=False,
            )
        except ValueError:
            passed_rejections += 1
        else:
            raise ValueError("Hostile DRAT control unexpectedly PASSED!")

        # 21. Strict JSON controls (-0, -0.0, NaN, overflow, underflow, dup decoded key, NUL, surrogate)
        for jname, raw_json in (
            ("neg_zero_int", '{"x": -0}'),
            ("neg_zero_float", '{"x": -0.0}'),
            ("nan_const", '{"x": NaN}'),
            ("overflow_float", '{"x": 1e400}'),
            ("underflow_float", '{"x": 1e-400}'),
            ("dup_decoded_key", '{"a": 1, "\\u0061": 2}'),
            ("decoded_nul", '{"a": "\\u0000"}'),
            ("unpaired_surrogate", '{"a": "\\ud800"}'),
        ):
            try:
                parse_strict_json(raw_json, label=jname)
            except ValueError:
                passed_rejections += 1
            else:
                raise ValueError(f"Hostile JSON control '{jname}' unexpectedly PASSED!")

        # 22. Strict raw-byte UTF-8 LF-only controls (BOM, CRLF, NUL, U+2028)
        for bname, raw_b in (
            ("bom", b"\xef\xbb\xbfok\n"),
            ("crlf", b"ok\r\n"),
            ("nul", b"o\x00k\n"),
            ("u2028", "ok\u2028\n".encode("utf-8")),
        ):
            try:
                decode_strict_utf8_lf(raw_b, label=bname)
            except ValueError:
                passed_rejections += 1
            else:
                raise ValueError(f"Hostile byte control '{bname}' unexpectedly PASSED!")

        # 23. ORCID MOD 11-2 checksum rejection
        try:
            validate_orcid_checksum("0009-0002-3379-4541")
        except ValueError:
            passed_rejections += 1
        else:
            raise ValueError("Hostile ORCID checksum control unexpectedly PASSED!")

        # 24. Tampered prose with locally refreshed SHA256SUMS + surplus file rejection
        tampered_repo = td_path / "tampered_repo"
        _copy_repo_for_test(root_dir, tampered_repo)
        readme_p = tampered_repo / "README.md"
        readme_p.write_bytes(readme_p.read_bytes() + b"\nTampered note.\n")
        _refresh_local_sha256sums(tampered_repo)
        try:
            validate_immutable_inventory(tampered_repo)
        except ValueError:
            passed_rejections += 1
        else:
            raise ValueError("Hostile tampered README with refreshed SHA256SUMS unexpectedly PASSED!")

        surplus_repo = td_path / "surplus_repo"
        _copy_repo_for_test(root_dir, surplus_repo)
        (surplus_repo / "witnesses" / "q99_k51.json").write_bytes((dump_strict_json(base_q11) + "\n").encode("utf-8"))
        try:
            validate_repo_directory_inventory(surplus_repo)
        except ValueError:
            passed_rejections += 1
        else:
            raise ValueError("Hostile surplus witness file control unexpectedly PASSED!")

    expected_total = 35
    _require(passed_rejections == expected_total, f"expected {expected_total} hostile rejections, got {passed_rejections}")
    print(f"[PASS] Hostile negative controls: {passed_rejections}/{expected_total} strictly rejected")
    return passed_rejections


def run_all_stages(root: Path = ROOT, run_child_selftests: bool = False) -> None:
    root_dir = Path(root).resolve()

    print("=== Stage 1: Canonical 32/32 Quotient Witnesses (Python + Independent C++20) ===")
    expected_witness_names = [f"q{n}_k{verify_bounds.truszczynski_lb(n):02d}.json" for n in verify_bounds.EXPECTED_GAPS]
    witness_files = sorted((root_dir / "witnesses").glob("*.json"))
    actual_names = [wf.name for wf in witness_files]
    _require(
        actual_names == sorted(expected_witness_names),
        f"Witness file set mismatch: got {actual_names}",
    )

    with tempfile.TemporaryDirectory() as td:
        cpp_bin = Path(td) / "verify_sa_independent"
        subprocess.run(
            ["g++", "-O3", "-std=c++20", str(root_dir / "verification" / "verify_sa_independent.cpp"), "-o", str(cpp_bin)],
            check=True,
        )

        total_edges = 0
        odd_count = 0
        even_count = 0
        for wf in witness_files:
            # Python verifier (full expansion for n <= 14, i.e., Q_11)
            ok, msg, info = verify_sa_hypercube.verify_quotient_witness(wf, materialize_full_qn=True)
            _require(ok, f"Python verifier failed on {wf.name}: {msg}")
            expected_name = f"q{info['n']}_k{info['k']:02d}.json"
            _require(wf.name == expected_name, f"Witness filename {wf.name} does not match content ({expected_name})")
            _require(
                info["k"] == verify_bounds.truszczynski_lb(info["n"]),
                f"Witness {wf.name} k={info['k']} != Truszczynski LB",
            )
            total_edges += info["quotient_edges"]
            if info["n"] % 2 == 1:
                odd_count += 1
            else:
                even_count += 1

            # C++20 verifier
            res = subprocess.run([str(cpp_bin), str(wf)], capture_output=True, text=True)
            _require(res.returncode == 0, f"C++20 verifier failed on {wf.name}: {res.stderr}")

        _require(odd_count == 19 and even_count == 13, f"unexpected odd/even split: {odd_count}/{even_count}")
        print(
            f"[PASS] Canonical witnesses: 32/32 passed in BOTH Python and C++20 "
            f"({odd_count} odd + {even_count} even, {total_edges:,} coordinate-labelled quotient edges)"
        )

        print("\n=== Stage 2: Explicit Full-Hypercube Materializations (Q_5, Q_6, Q_9, Q_11) ===")
        full_targets = [
            (root_dir / "verification" / "calibration_q5_k04.json", 5, 4, 32, 80),
            (root_dir / "verification" / "calibration_q6_k04.json", 6, 4, 64, 192),
            (root_dir / "verification" / "calibration_q9_k06.json", 9, 6, 512, 2304),
            (root_dir / "witnesses" / "q11_k07.json", 11, 7, 2048, 11264),
        ]
        for path, exp_n, exp_k, exp_v, exp_e in full_targets:
            ok, msg, info = verify_sa_hypercube.verify_quotient_witness(path, materialize_full_qn=True)
            _require(ok and info["full_expanded"], f"Full expansion failed on {path.name}: {msg}")
            _require(
                (info["n"], info["k"], info["full_vertices"], info["full_edges"]) == (exp_n, exp_k, exp_v, exp_e),
                f"Full expansion dimension mismatch on {path.name}: {info}",
            )
            res = subprocess.run([str(cpp_bin), str(path)], capture_output=True, text=True)
            _require(res.returncode == 0, f"C++20 full expansion failed on {path.name}: {res.stderr}")
            print(
                f"[PASS] Full Q_{exp_n} (|V|={exp_v:,}, |E|={exp_e:,}, k={exp_k}): "
                f"edge counts={info['full_color_counts']}"
            )

    print("\n=== Stage 3: Exact Lower Bounds, KMS (2014) Comparisons, CSVs, and [64, 4096] Product Bounds ===")
    verify_bounds.verify_all(root=root_dir, verify_immutable=True)

    print("\n=== Stage 4: Archived Q_4 (k = 3) UNSAT DRAT Proof Replay ===")
    rup_res = verify_drat_rup.verify_rup_proof(
        root_dir / "certificates" / "q4_k3.cnf",
        root_dir / "certificates" / "q4_k3.drat",
        check_q4_encoding=True,
        verify_immutable=True,
    )
    verify_drat_rup.verify_drat_trim_log(
        root_dir / "certificates" / "q4_k3_drat_trim.log",
        verify_immutable=True,
    )
    print(
        f"[PASS] Q_4 (k = 3) UNSAT DRAT proof: {rup_res['vars']} vars, {rup_res['orig_clauses']} clauses, "
        f"{rup_res['additions_verified']:,} additions verified by pure-Python RUP "
        f"(empty clause at line {rup_res['empty_clause_line']:,}) + drat-trim log verified"
    )

    print("\n=== Stage 5: Metadata, Prose, Figure Preflight, & Immutable Release Inventory ===")
    validate_zenodo_metadata(root_dir / ".zenodo.json")
    print("[PASS] .zenodo.json closed schema & ORCID 0009-0002-3379-4540 (ISO 7064 MOD 11-2) verified")
    validate_prose_files(root_dir)
    print("[PASS] Prose files (README.md, paper/MANUSCRIPT.md, data/sources.md, LICENSE) validated")

    fig_script = root_dir / "figures" / "generate_figure.py"
    fig_res = subprocess.run(
        python_subprocess_prefix() + [str(fig_script), "--root", str(root_dir), "--check-only"],
        capture_output=True,
        text=True,
    )
    _require(fig_res.returncode == 0, f"Figure preflight failed: {fig_res.stderr or fig_res.stdout}")
    print(fig_res.stdout.strip())

    validate_repo_directory_inventory(root_dir)
    validate_immutable_inventory(root_dir)
    sums = validate_sha256sums(root_dir)
    print(f"[PASS] Exact immutable release inventory (49 files) & SHA256SUMS ({len(sums)} files) verified")

    print("\n=== Stage 6: Hostile Negative Controls ===")
    run_hostile_negative_controls(root=root_dir)

    if run_child_selftests:
        print("\n=== Stage 7: Subprocess Component Self-Tests ===")
        child_scripts = [
            root_dir / "verification" / "verify_sa_hypercube.py",
            root_dir / "verification" / "verify_drat_rup.py",
            root_dir / "verification" / "verify_bounds.py",
            root_dir / "figures" / "generate_figure.py",
        ]
        for script in child_scripts:
            proc = subprocess.run(
                python_subprocess_prefix() + [str(script), "--root", str(root_dir), "--selftest"],
                capture_output=True,
                text=True,
            )
            _require(proc.returncode == 0, f"Child selftest failed for {script.name}: {proc.stderr or proc.stdout}")
            print(proc.stdout.strip())

    print("\n[ALL VERIFICATION STAGES PASSED]")


def main() -> int:
    parser = argparse.ArgumentParser(
        description="End-to-end verification suite for hypercube-star-arboricity-32-exact."
    )
    parser.add_argument("root_pos", nargs="?", type=Path, default=None, help="Optional positional repository root directory.")
    parser.add_argument("--root", type=Path, default=None, help="Repository root directory.")
    parser.add_argument(
        "--selftest",
        action="store_true",
        help="Run full baseline pre-validation, hostile negative controls, and all child script selftests.",
    )
    args = parser.parse_args()

    _require(
        not (args.root_pos is not None and args.root is not None),
        "specify repository root either positionally or via --root, not both",
    )
    root_dir = args.root or args.root_pos or ROOT
    run_all_stages(root=root_dir, run_child_selftests=args.selftest)
    return 0


if __name__ == "__main__":
    sys.exit(main())
