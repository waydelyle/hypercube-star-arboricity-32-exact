#!/usr/bin/env python3
"""
Standalone verification of Truszczynski lower bounds, Karisani-Mahmoodian-Sobhani (2014)
exact families, Theorem 1 even-dimension projections, Theorem 3 vs Corollary 4 baselines,
the explicit finite-range corollary sa(Q_n) <= n/2 + floor(log2 n) - 3 for even n >= 64,
recomputed Cartesian-product bounds across all n in [1, 4096], and strict validation of
data/records.csv and data/dead_end_ledger.csv.
"""

import argparse
import copy
import csv
import io
import re
import shutil
import sys
import tempfile
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
VERIF_DIR = Path(__file__).resolve().parent
if str(VERIF_DIR) not in sys.path:
    sys.path.insert(0, str(VERIF_DIR))

from verify_sa_hypercube import (
    IMMUTABLE_RELEASE_SHA256,
    _require,
    dump_strict_json,
    load_strict_json,
    read_strict_utf8_lf,
    sha256_file,
    verify_witness_dict,
)

LIMIT = 4096
NONNEG_INT_RE = re.compile(r"(?:0|[1-9][0-9]*)")

EXPECTED_GAPS = [
    11, 19, 21, 22, 23, 24, 25, 26, 27, 35,
    37, 38, 39, 40, 41, 42, 43, 45, 46, 47,
    48, 49, 50, 51, 52, 53, 54, 55, 56, 57,
    58, 59,
]

EXPECTED_RECORDS_HEADER = [
    "n",
    "parity",
    "record_type",
    "lower_bound",
    "prior_kms2014_ub",
    "exact_sa",
    "improvement",
    "quotient_m",
    "quotient_vertices",
    "quotient_edges",
    "method",
    "witness_file",
]

EXPECTED_LEDGER_HEADER = [
    "category",
    "target",
    "n",
    "m_quotient",
    "k_target",
    "generators",
    "method",
    "lower_bound",
    "prior_kms2014_ub",
    "outcome",
    "runtime",
    "notes",
]


def _parse_strict_nonneg_int(val: str, field_name: str, row_idx: int) -> int:
    _require(
        isinstance(val, str) and bool(NONNEG_INT_RE.fullmatch(val)),
        f"row {row_idx} field {field_name!r} is not a canonical non-negative integer: {val!r}",
    )
    return int(val)


def _read_strict_csv(path: Path, expected_header: list[str]) -> list[dict[str, str]]:
    text = read_strict_utf8_lf(path)
    _require(text.endswith("\n"), f"{path}: CSV file must end with LF")
    reader = csv.reader(io.StringIO(text, newline="\n"))
    rows = list(reader)
    _require(len(rows) >= 2, f"{path}: CSV file must contain header and at least one data row")
    header = rows[0]
    _require(
        header == expected_header,
        f"{path}: CSV header mismatch: got {header}, expected {expected_header}",
    )
    ncols = len(expected_header)
    records: list[dict[str, str]] = []
    for idx, row in enumerate(rows[1:], start=2):
        _require(
            len(row) == ncols,
            f"{path}: jagged CSV row at line {idx}: got {len(row)} columns, expected {ncols}",
        )
        rec = dict(zip(expected_header, row))
        for col_name, col_val in rec.items():
            _require(len(col_val) > 0, f"{path}: empty cell at line {idx}, column {col_name!r}")
        records.append(rec)
    return records


def truszczynski_lb(n: int) -> int:
    """
    Exact lower bound on sa(Q_n):
    - n = 1: sa(Q_1) = 1 (single edge K_2; handled separately from Conjecture 1 for n >= 2)
    - n = 2^a - 2 (a >= 2): sa(Q_n) >= n/2 + 1 = 2^{a-1} (Truszczynski 1986, Theorem B)
    - all other n >= 3: sa(Q_n) >= floor(n/2) + 2 (Truszczynski 1986, Theorem B & Lemma 2)
    """
    _require(isinstance(n, int) and not isinstance(n, bool) and n >= 1, f"invalid dimension n={n!r}")
    if n == 1:
        return 1
    is_exc = ((n + 2) & (n + 1)) == 0  # n == 2^a - 2 for a >= 2
    return (n // 2) + (1 if is_exc else 2)


def kms_2014_known(n: int) -> bool:
    """Exact families known by Karisani, Mahmoodian, and Sobhani (2014) plus earlier authors."""
    _require(isinstance(n, int) and not isinstance(n, bool) and n >= 1, f"invalid dimension n={n!r}")
    if n <= 10:
        return True
    for a in range(2, n.bit_length() + 2):
        p = 1 << a
        if -4 <= n - p <= 2 or n == p + 4:
            return True
        for b in range(2, a + 1):
            if n == p + (1 << b) - 4:
                return True
    return False


def kms_2014_theorem3_even(n: int) -> int:
    """
    Upper bound from Karisani, Mahmoodian, and Sobhani (2014), Theorem 3 (p. 289)
    combined with Truszczynski's Theorem C (sa(Q_{2^a - 2}) = 2^{a-1}) for even n >= 2.
    """
    _require(
        isinstance(n, int) and not isinstance(n, bool) and n >= 2 and n % 2 == 0,
        f"kms_2014_theorem3_even requires even n >= 2, got {n!r}",
    )
    if ((n + 2) & (n + 1)) == 0:
        return n // 2 + 1
    R = {2, 4, 6, 8, 10}
    for k in range(2, n.bit_length() + 2):
        R.add((1 << k) + 2)
        for t in range(2, k + 1):
            R.add((1 << k) + (1 << t) - 4)
    if n in R:
        return n // 2 + 2
    rem = n
    ell = 0
    while rem not in R:
        i = (rem + 2).bit_length() - 1
        term = (1 << i) - 2
        if term == rem:
            return n // 2 + ell + 1
        rem -= term
        ell += 1
    return n // 2 + ell + 2


def kms_2014_cor4(n: int) -> int:
    """Karisani, Mahmoodian, and Sobhani (2014), Corollary 4 (p. 290): ceil(n/2) + floor(log2 n) - 1."""
    _require(isinstance(n, int) and not isinstance(n, bool) and n >= 1, f"invalid dimension n={n!r}")
    return ((n + 1) // 2) + (n.bit_length() - 1) - 1


def explicit_corollary_even(n: int) -> int:
    """Explicit finite-range corollary for even n >= 64: n/2 + floor(log2 n) - 3."""
    _require(
        isinstance(n, int) and not isinstance(n, bool) and n >= 64 and n % 2 == 0,
        f"explicit_corollary_even requires even n >= 64, got {n!r}",
    )
    return (n // 2) + (n.bit_length() - 1) - 3


def induction_proof_step_even(n: int) -> int:
    """Exact upper bound yielded by the inductive proof step for even n >= 64."""
    _require(
        isinstance(n, int) and not isinstance(n, bool) and n >= 64 and n % 2 == 0,
        f"induction_proof_step_even requires even n >= 64, got {n!r}",
    )
    t = n.bit_length() - 1
    A = 1 << t
    if n in (A, A + 2) or (t > 6 and n == 2 * A - 2):
        return truszczynski_lb(n)
    r = n - (A - 2)
    _require(
        r % 2 == 0 and 6 <= r <= (A if t == 6 else A - 2),
        f"unexpected induction remainder r={r} for n={n}",
    )
    if r <= 66:
        return (A // 2) + (r // 2) + 2
    _require(6 <= (r.bit_length() - 1) < t, f"induction rank descent failed for n={n}, r={r}")
    return (A // 2) + explicit_corollary_even(r)


def product_closure(frontier: int, limit: int = LIMIT):
    """Exact Cartesian-product subadditive closure seeding known families and n <= frontier."""
    _require(isinstance(frontier, int) and not isinstance(frontier, bool) and frontier >= 1, f"invalid frontier {frontier!r}")
    _require(isinstance(limit, int) and not isinstance(limit, bool) and limit >= frontier, f"invalid limit {limit!r}")
    d = [0] * (limit + 1)
    for n in range(1, limit + 1):
        if n <= frontier or kms_2014_known(n):
            d[n] = truszczynski_lb(n)
        else:
            d[n] = min(d[j] + d[n - j] for j in range(1, n // 2 + 1))
    return d


def verify_all(
    root: Path = ROOT,
    records_path: Path | None = None,
    ledger_path: Path | None = None,
    witness_dir: Path | None = None,
    verify_immutable: bool = True,
    quiet: bool = False,
):
    root_dir = Path(root).resolve()
    rec_file = Path(records_path) if records_path is not None else (root_dir / "data" / "records.csv")
    led_file = Path(ledger_path) if ledger_path is not None else (root_dir / "data" / "dead_end_ledger.csv")
    w_dir = Path(witness_dir) if witness_dir is not None else (root_dir / "witnesses")

    old_dp = product_closure(10, LIMIT)
    new_dp = product_closure(66, LIMIT)

    # 1. Confirm Q_1 exception is handled separately
    _require(truszczynski_lb(1) == 1, "truszczynski_lb(1) != 1")
    _require(old_dp[1] == 1 and new_dp[1] == 1, "DP baseline mismatch at n = 1")

    # 2. Confirm exact open dimensions in 2 <= n <= 66
    gaps = [n for n in range(2, 67) if old_dp[n] > truszczynski_lb(n)]
    _require(gaps == EXPECTED_GAPS, f"gap mismatch: {gaps}")
    odd_gaps = [n for n in gaps if n % 2 == 1]
    even_gaps = [n for n in gaps if n % 2 == 0]
    _require(len(odd_gaps) == 19 and len(even_gaps) == 13, f"parity split mismatch: {len(odd_gaps)}, {len(even_gaps)}")

    # 3. Confirm gain distribution: 22 by -1, 9 by -2, 1 by -3 (Q_55)
    gain_hist = Counter(old_dp[n] - truszczynski_lb(n) for n in gaps)
    _require(gain_hist == {1: 22, 2: 9, 3: 1}, f"unexpected gain histogram: {gain_hist}")
    _require(old_dp[55] == 32 and new_dp[55] == 29, "Q_55 gain mismatch")

    # 4. Strict semantic cross-check of data/records.csv and all 32 witness files
    rows = _read_strict_csv(rec_file, EXPECTED_RECORDS_HEADER)
    _require(len(rows) == 32, f"records.csv expected 32 rows, found {len(rows)}")

    records_by_n: dict[int, dict[str, int | str]] = {}
    loaded_witnesses: dict[int, dict] = {}
    seen_ns: list[int] = []
    for idx, row in enumerate(rows, start=2):
        n = _parse_strict_nonneg_int(row["n"], "n", idx)
        lb = _parse_strict_nonneg_int(row["lower_bound"], "lower_bound", idx)
        prior = _parse_strict_nonneg_int(row["prior_kms2014_ub"], "prior_kms2014_ub", idx)
        exact = _parse_strict_nonneg_int(row["exact_sa"], "exact_sa", idx)
        improvement = _parse_strict_nonneg_int(row["improvement"], "improvement", idx)
        qm = _parse_strict_nonneg_int(row["quotient_m"], "quotient_m", idx)
        qv = _parse_strict_nonneg_int(row["quotient_vertices"], "quotient_vertices", idx)
        qe = _parse_strict_nonneg_int(row["quotient_edges"], "quotient_edges", idx)

        seen_ns.append(n)
        exp_parity = "odd" if n % 2 == 1 else "even"
        exp_type = "independent_odd" if n % 2 == 1 else "even_corollary_thm1"
        _require(row["parity"] == exp_parity, f"records.csv line {idx}: parity mismatch for n={n}")
        _require(row["record_type"] == exp_type, f"records.csv line {idx}: record_type mismatch for n={n}")
        _require(lb == truszczynski_lb(n), f"records.csv line {idx}: lower_bound mismatch for n={n}")
        _require(prior == old_dp[n], f"records.csv line {idx}: prior_kms2014_ub mismatch for n={n}")
        _require(exact == lb == new_dp[n], f"records.csv line {idx}: exact_sa mismatch for n={n}")
        _require(improvement == prior - exact, f"records.csv line {idx}: improvement mismatch for n={n}")

        exp_rel = f"witnesses/q{n}_k{exact:02d}.json"
        _require(
            row["witness_file"] == exp_rel,
            f"records.csv line {idx}: unexpected witness_file {row['witness_file']!r}, expected {exp_rel!r}",
        )
        wpath = w_dir / f"q{n}_k{exact:02d}.json"
        wdata = load_strict_json(wpath)
        ok, msg, info = verify_witness_dict(wdata, materialize_full_qn=False)
        _require(ok, f"witness verification failed for {wpath}: {msg}")
        _require(info["n"] == n and info["k"] == exact, f"witness (n,k) mismatch in {wpath}")
        _require(info["m"] == qm, f"records.csv line {idx}: quotient_m mismatch for n={n}")
        _require(info["quotient_vertices"] == qv == (1 << qm), f"records.csv line {idx}: quotient_vertices mismatch for n={n}")
        _require(info["quotient_edges"] == qe, f"records.csv line {idx}: quotient_edges mismatch for n={n}")

        loaded_witnesses[n] = wdata
        records_by_n[n] = {
            "m": qm,
            "lb": lb,
            "prior": prior,
            "exact": exact,
            "parity": exp_parity,
        }

    _require(seen_ns == EXPECTED_GAPS, f"records.csv dimensions mismatch: {seen_ns}")

    # 5. Strict semantic cross-check of data/dead_end_ledger.csv
    ledger_rows = _read_strict_csv(led_file, EXPECTED_LEDGER_HEADER)
    _require(len(ledger_rows) == 46, f"dead_end_ledger.csv expected 46 rows, found {len(ledger_rows)}")
    cat_counts = Counter(r["category"] for r in ledger_rows)
    _require(
        cat_counts == {"Calibration": 5, "DeadEnd": 9, "EXACT_ODD": 19, "EXACT_EVEN_COROLLARY": 13},
        f"dead_end_ledger.csv category counts mismatch: {dict(cat_counts)}",
    )
    ledger_exact_ns = []
    for idx, row in enumerate(ledger_rows, start=2):
        n_val = _parse_strict_nonneg_int(row["n"], "n", idx)
        m_val = _parse_strict_nonneg_int(row["m_quotient"], "m_quotient", idx)
        k_val = _parse_strict_nonneg_int(row["k_target"], "k_target", idx)
        lb_val = _parse_strict_nonneg_int(row["lower_bound"], "lower_bound", idx)
        pr_val = _parse_strict_nonneg_int(row["prior_kms2014_ub"], "prior_kms2014_ub", idx)
        cat = row["category"]
        if cat in ("EXACT_ODD", "EXACT_EVEN_COROLLARY"):
            _require(n_val in records_by_n, f"dead_end_ledger.csv line {idx}: unexpected exact dimension n={n_val}")
            ref = records_by_n[n_val]
            _require(row["target"] == f"Q_{n_val}", f"dead_end_ledger.csv line {idx}: target mismatch {row['target']!r}")
            exp_cat = "EXACT_ODD" if ref["parity"] == "odd" else "EXACT_EVEN_COROLLARY"
            _require(cat == exp_cat, f"dead_end_ledger.csv line {idx}: parity category mismatch for n={n_val}")
            _require(m_val == ref["m"], f"dead_end_ledger.csv line {idx}: m_quotient mismatch for n={n_val}")
            _require(k_val == ref["exact"], f"dead_end_ledger.csv line {idx}: k_target mismatch for n={n_val}")
            _require(lb_val == ref["lb"], f"dead_end_ledger.csv line {idx}: lower_bound mismatch for n={n_val}")
            _require(pr_val == ref["prior"], f"dead_end_ledger.csv line {idx}: prior_kms2014_ub mismatch for n={n_val}")
            ledger_exact_ns.append(n_val)
    _require(ledger_exact_ns == EXPECTED_GAPS, f"dead_end_ledger.csv exact dimensions mismatch: {ledger_exact_ns}")

    # 6. Verify all 13 even witnesses are exact coordinate projections of Q_{n+1}
    for n in even_gaps:
        k_even = truszczynski_lb(n)
        k_odd = truszczynski_lb(n + 1)
        _require(k_even == k_odd, f"KMS Theorem 1 k mismatch at even n={n}")
        w_even = loaded_witnesses[n]
        w_odd = loaded_witnesses[n + 1]
        _require(w_even["m"] == w_odd["m"], f"projection rank mismatch at even n={n}")
        _require(
            w_even["generators"] == w_odd["generators"][:n],
            f"even witness Q_{n} generators do not match prefix of Q_{n+1}",
        )
        proj_edges = [e for e in w_odd["edges"] if e["coord"] < n]
        _require(
            w_even["edges"] == proj_edges,
            f"even witness Q_{n} is not exact coordinate projection of Q_{n+1}",
        )

    # 7. Verify even n in [64, 4096]: KMS Theorem 3, Corollary 4, explicit formula, product DP
    evens = list(range(64, LIMIT + 1, 2))
    _require(len(evens) == 2017, f"expected 2017 even dimensions in [64, 4096], got {len(evens)}")

    for n in evens:
        _require(old_dp[n] == kms_2014_theorem3_even(n), f"Thm 3 mismatch at n={n}")
        step = induction_proof_step_even(n)
        form = explicit_corollary_even(n)
        _require(new_dp[n] <= step <= form, f"inequality failed at n={n}")
        _require(kms_2014_cor4(n) - form == 2, f"Cor 4 difference != 2 at n={n}")

    form_vs_thm3 = Counter(
        "win" if explicit_corollary_even(n) < old_dp[n]
        else ("tie" if explicit_corollary_even(n) == old_dp[n] else "lose")
        for n in evens
    )
    _require(
        form_vs_thm3 == {"win": 123, "tie": 282, "lose": 1612},
        f"unexpected formula vs Thm 3: {form_vs_thm3}",
    )

    dp_vs_thm3_diff = Counter(old_dp[n] - new_dp[n] for n in evens)
    _require(
        dp_vs_thm3_diff == {0: 1198, 1: 630, 2: 189},
        f"unexpected DP vs Thm 3: {dp_vs_thm3_diff}",
    )
    dp_wins = dp_vs_thm3_diff[1] + dp_vs_thm3_diff[2]
    _require(dp_wins == 819, f"unexpected DP wins: {dp_wins}")

    # 8. Check specific benchmark cases: n = 70 (37 <= sa(Q_70) <= 38) and odd Q_117 (64 -> 61)
    _require(truszczynski_lb(70) == 37, "Truszczynski LB(70) != 37")
    _require(new_dp[70] == 38 and explicit_corollary_even(70) == 38, "Q_70 UB != 38")
    _require(old_dp[117] == 64 and new_dp[117] == 61 and new_dp[55] + new_dp[62] == 61, "Q_117 check failed")

    # 9. Enforce immutable release SHA-256 inventory AFTER semantic and mathematical checks
    if verify_immutable:
        actual_rec = sha256_file(rec_file)
        expected_rec = IMMUTABLE_RELEASE_SHA256["data/records.csv"]
        _require(
            actual_rec == expected_rec,
            f"immutable SHA-256 mismatch for records.csv: got {actual_rec}, expected {expected_rec}",
        )
        actual_led = sha256_file(led_file)
        expected_led = IMMUTABLE_RELEASE_SHA256["data/dead_end_ledger.csv"]
        _require(
            actual_led == expected_led,
            f"immutable SHA-256 mismatch for dead_end_ledger.csv: got {actual_led}, expected {expected_led}",
        )
        for n in EXPECTED_GAPS:
            k = truszczynski_lb(n)
            rel = f"witnesses/q{n}_k{k:02d}.json"
            actual_w = sha256_file(w_dir / f"q{n}_k{k:02d}.json")
            expected_w = IMMUTABLE_RELEASE_SHA256[rel]
            _require(
                actual_w == expected_w,
                f"immutable SHA-256 mismatch for {rel}: got {actual_w}, expected {expected_w}",
            )

    if not quiet:
        print("[PASS] Truszczynski LB & n = 1 separation (sa(Q_1) = 1; Conjecture 1 settled for all 2 <= n <= 66)")
        print(f"[PASS] 32 new exact values verified: 19 independent odd + 13 even projections (gains: {dict(gain_hist)})")
        print("[PASS] data/records.csv (32 rows) and data/dead_end_ledger.csv (46 rows) strictly validated")
        print("[PASS] All 13 even witnesses match exact coordinate projection from Q_{n+1} (KMS 2014 Theorem 1)")
        print("[PASS] Explicit corollary n/2 + floor(log2 n) - 3 verified on 2,017 even n in [64, 4096]: 0 violations")
        print("       vs KMS (2014) Corollary 4: 2,017/2,017 strictly improved by -2")
        print("       vs KMS (2014) Theorem 3:   123 improved, 282 tied, 1,612 weaker")
        print("[PASS] Recomputed product bound vs KMS (2014) Theorem 3 on 2,017 even n in [64, 4096]:")
        print("       819 strictly improved (630 by -1, 189 by -2), 1,198 tied, 0 weaker")
        print("[PASS] Specific checks: 37 <= sa(Q_70) <= 38 (UB = 38, LB = 37); odd Q_117 improved 64 -> 61")


def run_selftest(root: Path = ROOT) -> None:
    root_dir = Path(root).resolve()

    # 1. Pre-validate all shipped baselines before running hostile negative controls
    verify_all(root=root_dir, verify_immutable=True, quiet=True)

    # 2. Invalid domain inputs on bound functions
    for fn, bad_args in (
        (kms_2014_theorem3_even, [1, 3, 0, -2, True]),
        (induction_proof_step_even, [62, 65, 0, False]),
        (explicit_corollary_even, [62, 65, 0]),
        (truszczynski_lb, [0, -1, True]),
    ):
        for bad in bad_args:
            try:
                fn(bad)
            except ValueError:
                pass
            else:
                raise ValueError(f"selftest failed: {fn.__name__}({bad!r}) unexpectedly succeeded")

    # 3. Hostile CSV and projection controls + symlink verification
    with tempfile.TemporaryDirectory() as td:
        td_path = Path(td)
        sym_root = td_path / "repo_link"
        sym_root.symlink_to(root_dir)
        verify_all(root=sym_root, verify_immutable=True, quiet=True)

        # Tampered records.csv (semantic numeric corruption)
        bad_rec_num = td_path / "bad_records_num.csv"
        bad_rec_num.write_bytes(
            (root_dir / "data" / "records.csv").read_bytes().replace(b",8,7,1,", b",8,6,2,", 1)
        )
        try:
            verify_all(root=root_dir, records_path=bad_rec_num, verify_immutable=False, quiet=True)
        except ValueError:
            pass
        else:
            raise ValueError("selftest failed: tampered records.csv numeric value accepted")

        # Tampered records.csv (non-numeric text change caught by immutable inventory)
        bad_rec_txt = td_path / "bad_records_txt.csv"
        bad_rec_txt.write_bytes(
            (root_dir / "data" / "records.csv").read_bytes().replace(b"Manifold_v2", b"Manifold_v9", 1)
        )
        try:
            verify_all(root=root_dir, records_path=bad_rec_txt, verify_immutable=True, quiet=True)
        except ValueError:
            pass
        else:
            raise ValueError("selftest failed: tampered records.csv text bypassed immutable check")

        # CRLF and jagged row CSV rejections
        bad_crlf = td_path / "bad_crlf.csv"
        bad_crlf.write_bytes((root_dir / "data" / "records.csv").read_bytes().replace(b"\n", b"\r\n"))
        try:
            verify_all(root=root_dir, records_path=bad_crlf, verify_immutable=False, quiet=True)
        except ValueError:
            pass
        else:
            raise ValueError("selftest failed: CRLF records.csv accepted")

        bad_jagged = td_path / "bad_jagged.csv"
        bad_jagged.write_bytes((root_dir / "data" / "records.csv").read_bytes() + b"99,odd\n")
        try:
            verify_all(root=root_dir, records_path=bad_jagged, verify_immutable=False, quiet=True)
        except ValueError:
            pass
        else:
            raise ValueError("selftest failed: jagged records.csv accepted")

        # Tampered dead_end_ledger.csv
        bad_led = td_path / "bad_ledger.csv"
        bad_led.write_bytes(
            (root_dir / "data" / "dead_end_ledger.csv").read_bytes().replace(b"EXACT_ODD,Q_11,11,4,7,", b"EXACT_ODD,Q_11,11,4,8,", 1)
        )
        try:
            verify_all(root=root_dir, ledger_path=bad_led, verify_immutable=False, quiet=True)
        except ValueError:
            pass
        else:
            raise ValueError("selftest failed: tampered dead_end_ledger.csv accepted")

        # Broken even projection (swap edge colors in q22_k13.json while keeping valid witness)
        w_copy = td_path / "witnesses"
        shutil.copytree(root_dir / "witnesses", w_copy)
        w22 = load_strict_json(w_copy / "q22_k13.json")
        w22_mod = copy.deepcopy(w22)
        for edge in w22_mod["edges"]:
            if edge["color"] == 0:
                edge["color"] = 1
            elif edge["color"] == 1:
                edge["color"] = 0
        (w_copy / "q22_k13.json").write_bytes((dump_strict_json(w22_mod) + "\n").encode("utf-8"))
        try:
            verify_all(root=root_dir, witness_dir=w_copy, verify_immutable=False, quiet=True)
        except ValueError:
            pass
        else:
            raise ValueError("selftest failed: non-projected even witness Q_22 accepted")

    print("[PASS] verify_bounds.py selftest: baselines verified and all hostile controls rejected")


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Verify Truszczynski lower bounds, KMS (2014) baselines, product bounds, and CSV tables."
    )
    parser.add_argument(
        "path",
        nargs="?",
        type=Path,
        default=None,
        help="Optional positional repository root directory or records.csv file.",
    )
    parser.add_argument("--root", type=Path, default=None, help="Repository root directory.")
    parser.add_argument("--records", type=Path, default=None, help="Path to data/records.csv.")
    parser.add_argument("--ledger", type=Path, default=None, help="Path to data/dead_end_ledger.csv.")
    parser.add_argument("--witness-dir", type=Path, default=None, help="Path to witnesses directory.")
    parser.add_argument("--selftest", action="store_true", help="Run baseline pre-validation and hostile self-tests.")
    args = parser.parse_args()

    pos_root = None
    pos_records = None
    if args.path is not None:
        if args.path.exists() and args.path.is_dir():
            pos_root = args.path
        else:
            pos_records = args.path

    _require(not (args.root and pos_root), "specify repository root either positionally or via --root, not both")
    _require(not (args.records and pos_records), "specify records CSV either positionally or via --records, not both")

    root_dir = (args.root or pos_root or ROOT).resolve()
    rec_path = args.records or pos_records

    if args.selftest:
        run_selftest(root=root_dir)
        if rec_path is None and args.ledger is None and args.witness_dir is None:
            return 0

    verify_all(
        root=root_dir,
        records_path=rec_path,
        ledger_path=args.ledger,
        witness_dir=args.witness_dir,
        verify_immutable=True,
        quiet=False,
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
