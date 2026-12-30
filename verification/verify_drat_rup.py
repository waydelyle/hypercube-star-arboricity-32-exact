#!/usr/bin/env python3
"""
Standalone pure-Python RUP (Reverse Unit Propagation) verifier for the archived
UNSAT refutation of direct Q_4 star arboricity at k = 3 (proving sa(Q_4) >= 4).

This script verifies the CNF encoding of Q_4 at k = 3 from first principles and
replays every non-deletion clause in certificates/q4_k3.drat by pure RUP
(retaining all previously proved clauses, which is strictly sound). No external
SAT solver or drat-trim binary is required to verify the archived certificate.
"""

import argparse
from collections import Counter
from itertools import combinations, product
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def build_q4_k3_clauses():
    """Construct the exact 144-variable, 609-clause CNF for Q_4 at k = 3."""
    bits = range(4)
    V = range(16)
    C = range(3)
    E = [(x, x + (1 << i)) for i in bits for x in V if not (x & (1 << i))]
    assert len(E) == 32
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
        assert len(touch) == 4
        for a, b in combinations(touch, 2):
            cnf.append((var, -a, -b))
    # 4. Sound symmetry breaking: deg(0) = 4 > 3 colors => vertex 0 centers at least one color
    cnf.append((Z[(0, 0)],))
    assert len(cnf) == 609
    return 144, cnf


def _parse_dimacs_clause(line: str, max_var: int):
    vals = [int(tok) for tok in line.split()]
    if not vals or vals[-1] != 0:
        raise ValueError(f"clause missing trailing 0: {line!r}")
    lits = vals[:-1]
    if not all(1 <= abs(x) <= max_var for x in lits):
        raise ValueError(f"literal out of range 1..{max_var}: {lits}")
    return tuple(dict.fromkeys(lits))


def verify_rup_proof(cnf_path: Path, drat_path: Path, check_q4_encoding: bool = True):
    cnf_lines = [
        ln.strip()
        for ln in cnf_path.read_text(encoding="utf-8").splitlines()
        if ln.strip() and not ln.lstrip().startswith("c")
    ]
    if not cnf_lines or not cnf_lines[0].startswith("p cnf "):
        raise ValueError("invalid DIMACS CNF header")
    _, _, nvars_s, nclauses_s = cnf_lines[0].split()
    nvars, nclauses = int(nvars_s), int(nclauses_s)

    orig_clauses = [_parse_dimacs_clause(ln, nvars) for ln in cnf_lines[1:]]
    if len(orig_clauses) != nclauses:
        raise ValueError(f"header declares {nclauses} clauses, found {len(orig_clauses)}")

    if check_q4_encoding:
        exp_vars, exp_cnf = build_q4_k3_clauses()
        if nvars != exp_vars or orig_clauses != exp_cnf:
            raise ValueError("CNF does not match canonical Q_4 (k = 3) encoding")

    hits = [0] * (2 * nvars + 1)
    by_size = Counter()
    clauses = []

    def insert(row):
        bit = 1 << len(clauses)
        clauses.append(row)
        by_size[len(row)] |= bit
        for lit in row:
            hits[lit] |= bit

    def is_rup(row):
        levels = by_size.copy()
        fixed = set()
        stack = [-x for x in row]
        while True:
            if not stack:
                if not levels[1]:
                    return False
                cid = (levels[1] & -levels[1]).bit_length() - 1
                clause = clauses[cid]
                stack.append(next(x for x in clause if -x not in fixed))
            lit = stack.pop()
            if lit in fixed:
                continue
            if -lit in fixed or (levels[1] & hits[-lit]):
                return True
            fixed.add(lit)
            remove = ~(hits[lit] | hits[-lit])
            for sz in range(1, max(levels) + 1):
                levels[sz] = (levels[sz] & remove) | (levels[sz + 1] & hits[-lit])

    for cl in orig_clauses:
        insert(cl)

    additions = 0
    for lineno, raw in enumerate(drat_path.read_text(encoding="utf-8").splitlines(), 1):
        line = raw.strip()
        if not line or line.startswith("d "):
            continue
        cl = _parse_dimacs_clause(line, nvars)
        if not is_rup(cl):
            raise ValueError(f"RUP check failed at DRAT line {lineno}: {cl}")
        insert(cl)
        additions += 1
        if len(cl) == 0:
            return {
                "vars": nvars,
                "orig_clauses": nclauses,
                "additions_verified": additions,
                "empty_clause_line": lineno,
            }

    raise ValueError("DRAT proof ended without deriving the empty clause")


def main():
    parser = argparse.ArgumentParser(description="Verify Q_4 (k = 3) UNSAT DRAT proof by standalone RUP replay.")
    parser.add_argument("--cnf", type=Path, default=ROOT / "certificates" / "q4_k3.cnf")
    parser.add_argument("--drat", type=Path, default=ROOT / "certificates" / "q4_k3.drat")
    args = parser.parse_args()

    res = verify_rup_proof(args.cnf, args.drat, check_q4_encoding=True)
    print(
        f"[PASS] Q_4 (k = 3) UNSAT DRAT proof verified by standalone RUP replay: "
        f"{res['vars']} vars, {res['orig_clauses']} clauses, "
        f"{res['additions_verified']} additions checked, empty clause at line {res['empty_clause_line']}"
    )


if __name__ == "__main__":
    main()
