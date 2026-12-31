#!/usr/bin/env python3
"""
Standalone pure-Python RUP (Reverse Unit Propagation) verifier for the archived
UNSAT refutation of direct Q_4 star arboricity at k = 3 (proving sa(Q_4) >= 4).

This script verifies the CNF encoding of Q_4 at k = 3 from first principles,
validates strict raw-byte UTF-8 LF-only formatting and canonical DIMACS/DRAT
syntax (including deletion lines and absence of trailing lines), replays every
non-deletion clause in certificates/q4_k3.drat by pure RUP, checks the archived
drat-trim log, and enforces exact immutable release SHA-256 digests after
semantic verification.
"""

import argparse
import re
import sys
import tempfile
from itertools import combinations, product
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
VERIF_DIR = Path(__file__).resolve().parent
if str(VERIF_DIR) not in sys.path:
    sys.path.insert(0, str(VERIF_DIR))

from verify_sa_hypercube import (
    IMMUTABLE_RELEASE_SHA256,
    _require,
    read_strict_utf8_lf,
    sha256_file,
    split_lf_lines,
)

DIMACS_INT_RE = re.compile(r"^(?:0|-?[1-9][0-9]*)$")
DIMACS_POS_INT_RE = re.compile(r"^[1-9][0-9]*$")
ASCII_WS_RE = re.compile(r"[ \t]+")


def build_q4_k3_clauses():
    """Construct the exact 144-variable, 609-clause CNF for Q_4 at k = 3."""
    bits = range(4)
    V = range(16)
    C = range(3)
    E = [(x, x + (1 << i)) for i in bits for x in V if not (x & (1 << i))]
    _require(len(E) == 32, f"expected 32 edges in Q_4, got {len(E)}")
    X = {pair: idx for idx, pair in enumerate(product(E, C), 1)}
    Z = {pair: idx for idx, pair in enumerate(product(V, C), 97)}
    cnf = []
    # 1. Exactly one color per edge (32 * (1 + 3) = 128 clauses)
    for e in E:
        group = [X[(e, c)] for c in C]
        cnf.append(tuple(group))
        for a, b in combinations(group, 2):
            cnf.append((-a, -b))
    # 2. Opposite center/leaf roles on colored edges (96 * 2 = 192 clauses)
    for (e, c), var in X.items():
        u, v = e
        cnf.append((-var, Z[(u, c)], Z[(v, c)]))
        cnf.append((-var, -Z[(u, c)], -Z[(v, c)]))
    # 3. Leaf degree <= 1 in each color (48 * 6 = 288 clauses)
    for (v, c), var in Z.items():
        touch = [X[(e, c)] for e in E if v in e]
        _require(len(touch) == 4, f"expected degree 4 at vertex {v}, got {len(touch)}")
        for a, b in combinations(touch, 2):
            cnf.append((var, -a, -b))
    # 4. Sound symmetry breaking: deg(0) = 4 > 3 colors => vertex 0 centers at least one color
    cnf.append((Z[(0, 0)],))
    _require(len(cnf) == 609, f"expected 609 CNF clauses, got {len(cnf)}")
    return 144, cnf


def _split_ascii_tokens(line: str) -> list[str]:
    stripped = line.strip(" \t")
    if not stripped:
        return []
    return ASCII_WS_RE.split(stripped)


def _parse_dimacs_clause(line: str, max_var: int):
    toks = _split_ascii_tokens(line)
    _require(bool(toks), f"empty clause line: {line!r}")
    for tok in toks:
        _require(bool(DIMACS_INT_RE.match(tok)), f"non-canonical DIMACS integer token: {tok!r}")
    vals = [int(tok) for tok in toks]
    _require(vals[-1] == 0, f"clause missing trailing 0: {line!r}")
    lits = vals[:-1]
    _require(all(1 <= abs(x) <= max_var for x in lits), f"literal out of range 1..{max_var}: {lits}")
    return tuple(dict.fromkeys(lits))


def verify_drat_trim_log(log_path: Path, verify_immutable: bool = True) -> dict:
    text = read_strict_utf8_lf(log_path)
    lines = split_lf_lines(text)
    _require(len(lines) >= 7, f"drat-trim log too short: {len(lines)} lines")
    required_fragments = (
        "c parsing input formula with 144 variables and 609 clauses",
        "c detected empty clause; start verification via backward checking",
        "c 546 of 609 clauses in core",
        "c 9579 of 14268 lemmas in core",
        "s VERIFIED",
    )
    for frag in required_fragments:
        _require(frag in text, f"drat-trim log missing expected line fragment: {frag!r}")
    if verify_immutable:
        actual = sha256_file(log_path)
        expected = IMMUTABLE_RELEASE_SHA256["certificates/q4_k3_drat_trim.log"]
        _require(
            actual == expected,
            f"immutable SHA-256 mismatch for drat-trim log: got {actual}, expected {expected}",
        )
    return {"lines": len(lines), "verified": True}


def verify_rup_proof(
    cnf_path: Path,
    drat_path: Path,
    check_q4_encoding: bool = True,
    verify_immutable: bool | None = None,
):
    if verify_immutable is None:
        verify_immutable = check_q4_encoding

    cnf_text = read_strict_utf8_lf(cnf_path)
    raw_cnf_lines = split_lf_lines(cnf_text)
    cnf_lines = []
    for raw_ln in raw_cnf_lines:
        ln = raw_ln.strip(" \t")
        if not ln:
            continue
        if ln == "c" or ln.startswith("c "):
            continue
        cnf_lines.append(ln)

    _require(bool(cnf_lines), "CNF file contains no header or clauses")
    header_toks = _split_ascii_tokens(cnf_lines[0])
    _require(
        len(header_toks) == 4 and header_toks[0] == "p" and header_toks[1] == "cnf",
        f"invalid DIMACS CNF header: {cnf_lines[0]!r}",
    )
    _require(
        bool(DIMACS_POS_INT_RE.match(header_toks[2])) and bool(DIMACS_POS_INT_RE.match(header_toks[3])),
        f"invalid DIMACS CNF header dimensions: {cnf_lines[0]!r}",
    )
    nvars, nclauses = int(header_toks[2]), int(header_toks[3])

    orig_clauses = [_parse_dimacs_clause(ln, nvars) for ln in cnf_lines[1:]]
    _require(
        len(orig_clauses) == nclauses,
        f"header declares {nclauses} clauses, found {len(orig_clauses)}",
    )

    if check_q4_encoding:
        exp_vars, exp_cnf = build_q4_k3_clauses()
        _require(
            nvars == exp_vars and orig_clauses == exp_cnf,
            "CNF does not match canonical Q_4 (k = 3) encoding",
        )

    hits = [0] * (2 * nvars + 1)
    by_size = [0] * 32
    clauses = []
    max_sz = 0

    def insert(row):
        nonlocal max_sz
        bit = 1 << len(clauses)
        clauses.append(row)
        sz = len(row)
        if sz + 1 >= len(by_size):
            by_size.extend([0] * (sz + 8 - len(by_size)))
        by_size[sz] |= bit
        if sz > max_sz:
            max_sz = sz
        for lit in row:
            hits[lit] |= bit

    def is_rup(row):
        levels = by_size[: max_sz + 2]
        fixed = set()
        stack = [-x for x in row]
        hits_l = hits
        clauses_l = clauses
        top = max_sz
        while True:
            if not stack:
                l1 = levels[1]
                if not l1:
                    return False
                cid = (l1 & -l1).bit_length() - 1
                for x in clauses_l[cid]:
                    if -x not in fixed:
                        stack.append(x)
                        break
            lit = stack.pop()
            if lit in fixed:
                continue
            h_neg = hits_l[-lit]
            if -lit in fixed or (levels[1] & h_neg):
                return True
            fixed.add(lit)
            remove = ~(hits_l[lit] | h_neg)
            prev = levels[top + 1]
            for sz in range(top, 0, -1):
                cur = levels[sz]
                levels[sz] = (cur & remove) | (prev & h_neg)
                prev = cur

    for cl in orig_clauses:
        insert(cl)

    drat_text = read_strict_utf8_lf(drat_path)
    drat_lines = split_lf_lines(drat_text)
    _require(bool(drat_lines), "DRAT proof file is empty")

    additions = 0
    deletions = 0
    empty_clause_line = None
    for lineno, raw in enumerate(drat_lines, 1):
        line = raw.strip(" \t")
        _require(bool(line), f"unexpected blank line in DRAT proof at line {lineno}")
        if empty_clause_line is not None:
            raise ValueError(f"unexpected trailing DRAT line {lineno} after empty clause at line {empty_clause_line}")
        if line.startswith("d "):
            _parse_dimacs_clause(line[2:], nvars)
            deletions += 1
            continue
        cl = _parse_dimacs_clause(line, nvars)
        if not is_rup(cl):
            raise ValueError(f"RUP check failed at DRAT line {lineno}: {cl}")
        insert(cl)
        additions += 1
        if len(cl) == 0:
            empty_clause_line = lineno

    _require(empty_clause_line is not None, "DRAT proof ended without deriving the empty clause")

    if verify_immutable:
        actual_cnf = sha256_file(cnf_path)
        expected_cnf = IMMUTABLE_RELEASE_SHA256["certificates/q4_k3.cnf"]
        _require(
            actual_cnf == expected_cnf,
            f"immutable SHA-256 mismatch for CNF: got {actual_cnf}, expected {expected_cnf}",
        )
        actual_drat = sha256_file(drat_path)
        expected_drat = IMMUTABLE_RELEASE_SHA256["certificates/q4_k3.drat"]
        _require(
            actual_drat == expected_drat,
            f"immutable SHA-256 mismatch for DRAT: got {actual_drat}, expected {expected_drat}",
        )

    return {
        "vars": nvars,
        "orig_clauses": nclauses,
        "additions_verified": additions,
        "deletions_parsed": deletions,
        "empty_clause_line": empty_clause_line,
    }


def run_selftest(root: Path = ROOT) -> None:
    root_dir = Path(root).resolve()
    cnf_path = root_dir / "certificates" / "q4_k3.cnf"
    drat_path = root_dir / "certificates" / "q4_k3.drat"
    log_path = root_dir / "certificates" / "q4_k3_drat_trim.log"

    # 1. Pre-validate shipped baselines first
    res = verify_rup_proof(cnf_path, drat_path, check_q4_encoding=True, verify_immutable=True)
    _require(res["additions_verified"] == 14267 and res["empty_clause_line"] == 25240, f"unexpected RUP stats: {res}")
    verify_drat_trim_log(log_path, verify_immutable=True)

    # 2. Hostile negative controls and symlink verification
    with tempfile.TemporaryDirectory() as td:
        td_path = Path(td)

        # Valid symlinked files and directory
        sym_dir = td_path / "cert_link"
        sym_dir.symlink_to(root_dir / "certificates")
        verify_drat_trim_log(sym_dir / "q4_k3_drat_trim.log", verify_immutable=True)

        # Bad RUP unit
        bad_rup = td_path / "bad_rup.drat"
        bad_rup.write_bytes(b"1 0\n0\n")
        try:
            verify_rup_proof(cnf_path, bad_rup, check_q4_encoding=True, verify_immutable=False)
        except ValueError:
            pass
        else:
            raise ValueError("selftest failed: invalid RUP proof accepted")

        # Malformed deletion line
        bad_del = td_path / "bad_del.drat"
        bad_del.write_bytes(b"d 999999 0\n0\n")
        try:
            verify_rup_proof(cnf_path, bad_del, check_q4_encoding=True, verify_immutable=False)
        except ValueError:
            pass
        else:
            raise ValueError("selftest failed: malformed deletion line accepted")

        # Trailing garbage after empty clause on small valid UNSAT CNF + symlink check
        mini_cnf = td_path / "mini.cnf"
        mini_cnf.write_bytes(b"p cnf 1 2\n1 0\n-1 0\n")
        mini_ok = td_path / "mini_ok.drat"
        mini_ok.write_bytes(b"0\n")
        mini_cnf_sym = td_path / "mini_link.cnf"
        mini_drat_sym = td_path / "mini_link.drat"
        mini_cnf_sym.symlink_to(mini_cnf)
        mini_drat_sym.symlink_to(mini_ok)
        verify_rup_proof(mini_cnf_sym, mini_drat_sym, check_q4_encoding=False, verify_immutable=False)

        mini_trail = td_path / "mini_trail.drat"
        mini_trail.write_bytes(b"0\n1 0\n")
        try:
            verify_rup_proof(mini_cnf, mini_trail, check_q4_encoding=False, verify_immutable=False)
        except ValueError:
            pass
        else:
            raise ValueError("selftest failed: trailing line after empty clause accepted")

        # CRLF and BOM and non-canonical token rejections
        for name, raw in (
            ("crlf", b"0\r\n"),
            ("bom", b"\xef\xbb\xbf0\n"),
            ("plus_token", b"+1 0\n0\n"),
            ("leading_zero", b"01 0\n0\n"),
            ("neg_zero", b"-0\n"),
            ("line_sep", "0\u2028\n".encode("utf-8")),
        ):
            p = td_path / f"bad_{name}.drat"
            p.write_bytes(raw)
            try:
                verify_rup_proof(mini_cnf, p, check_q4_encoding=False, verify_immutable=False)
            except ValueError:
                pass
            else:
                raise ValueError(f"selftest failed: hostile DRAT case {name} accepted")

        # Tampered drat-trim log
        bad_log = td_path / "bad_log.txt"
        bad_log.write_bytes(log_path.read_bytes().replace(b"s VERIFIED", b"s UNKNOWN"))
        try:
            verify_drat_trim_log(bad_log, verify_immutable=False)
        except ValueError:
            pass
        else:
            raise ValueError("selftest failed: tampered drat-trim log accepted")

    print("[PASS] verify_drat_rup.py selftest: baselines verified and all hostile controls rejected")


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Verify Q_4 (k = 3) UNSAT DRAT proof by standalone RUP replay."
    )
    parser.add_argument(
        "paths",
        nargs="*",
        type=Path,
        help="Optional positional repository root dir, or positional <cnf> <drat> paths.",
    )
    parser.add_argument("--root", type=Path, default=None, help="Repository root directory.")
    parser.add_argument("--cnf", type=Path, default=None, help="Path to DIMACS CNF file.")
    parser.add_argument("--drat", type=Path, default=None, help="Path to DRAT proof file.")
    parser.add_argument("--log", type=Path, default=None, help="Optional path to drat-trim verification log.")
    parser.add_argument(
        "--no-q4-encoding",
        action="store_true",
        help="Skip canonical Q_4 (k = 3) CNF encoding and immutable archive checks.",
    )
    parser.add_argument("--selftest", action="store_true", help="Run baseline pre-validation and hostile self-tests.")
    args = parser.parse_args()

    pos_root = None
    pos_cnf = None
    pos_drat = None
    if len(args.paths) == 1:
        p0 = args.paths[0]
        if p0.exists() and p0.is_dir():
            pos_root = p0
        else:
            parser.error("single positional argument must be an existing repository root directory; pass <cnf> <drat> for files")
    elif len(args.paths) == 2:
        pos_cnf, pos_drat = args.paths
    elif len(args.paths) > 2:
        parser.error("expected at most two positional arguments (<cnf> <drat>)")

    _require(not (args.root and pos_root), "specify repository root either positionally or via --root, not both")
    _require(not (args.cnf and pos_cnf), "specify CNF path either positionally or via --cnf, not both")
    _require(not (args.drat and pos_drat), "specify DRAT path either positionally or via --drat, not both")

    root_dir = (args.root or pos_root or ROOT).resolve()

    if args.selftest:
        run_selftest(root=root_dir)
        if not (args.cnf or pos_cnf or args.drat or pos_drat or args.log):
            return 0

    cnf_path = args.cnf or pos_cnf or (root_dir / "certificates" / "q4_k3.cnf")
    drat_path = args.drat or pos_drat or (root_dir / "certificates" / "q4_k3.drat")
    check_q4 = not args.no_q4_encoding

    res = verify_rup_proof(cnf_path, drat_path, check_q4_encoding=check_q4, verify_immutable=check_q4)
    if args.log is not None:
        verify_drat_trim_log(args.log, verify_immutable=check_q4)
    elif check_q4:
        # Whenever verifying the canonical Q_4 archive proof (default or explicit paths),
        # require and validate the companion drat-trim log in the same certificates directory.
        default_log = root_dir / "certificates" / "q4_k3_drat_trim.log"
        sibling_log = cnf_path.resolve().parent / "q4_k3_drat_trim.log"
        if args.cnf is None and pos_cnf is None and args.drat is None and pos_drat is None:
            verify_drat_trim_log(default_log, verify_immutable=True)
        else:
            verify_drat_trim_log(sibling_log, verify_immutable=True)

    print(
        f"[PASS] Q_4 (k = 3) UNSAT DRAT proof verified by standalone RUP replay: "
        f"{res['vars']} vars, {res['orig_clauses']} clauses, "
        f"{res['additions_verified']} additions checked, {res['deletions_parsed']} deletions parsed, "
        f"empty clause at line {res['empty_clause_line']}"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
