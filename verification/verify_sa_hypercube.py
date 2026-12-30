#!/usr/bin/env python3
"""
Standalone verifier for Hypercube Star Arboricity witnesses via Cayley quotient
lifting Cay(F_2^m, S) -> Q_n and explicit full-hypercube Q_n expansion.

Performs:
1. Strict schema, type, duplicate-key, range, and full-rank span checks.
2. Exact coordinate-labelled multiset verification of E(Cay(F_2^m, S)).
3. Two independent quotient checks per color class:
   (a) Local coordinate-degree test: every edge (u, v, r, c) satisfies
       D(u, c) == {r} or D(v, c) == {r}, plus no parallel edges in color c.
   (b) Full BFS connected-component tree and star check on each color class.
4. For n <= 14 (when requested): explicit full Q_n materialization (2^n vertices,
   n * 2^{n-1} edges) checking exact partition of E(Q_n) into k disjoint simple
   star forests without trusting the quotient criterion.
"""

import json
import sys
from collections import deque


def _reject_duplicate_keys(pairs):
    obj = {}
    for k, v in pairs:
        if k in obj:
            raise ValueError(f"duplicate JSON key: {k}")
        obj[k] = v
    return obj


def _is_strict_int(x):
    return isinstance(x, int) and not isinstance(x, bool)


def check_star_forest_from_edges(num_vertices, edge_list):
    """
    Elementary check that (num_vertices, edge_list) is a simple star forest:
    - No self-loops
    - No parallel edges
    - No edge joining two vertices of degree >= 2
    - Every connected component is a tree with at most one vertex of degree >= 2
    """
    adj = [[] for _ in range(num_vertices)]
    seen_pairs = set()
    for u, v in edge_list:
        if not (0 <= u < num_vertices and 0 <= v < num_vertices):
            return False, f"vertex out of range: ({u}, {v})", {}
        if u == v:
            return False, f"self-loop at vertex {u}", {}
        a, b = (u, v) if u < v else (v, u)
        if (a, b) in seen_pairs:
            return False, f"parallel edge ({a}, {b}) inside single forest", {}
        seen_pairs.add((a, b))
        adj[u].append(v)
        adj[v].append(u)

    for u, v in edge_list:
        if len(adj[u]) >= 2 and len(adj[v]) >= 2:
            return (
                False,
                f"non-star edge ({u},{v}) with deg({u})={len(adj[u])}, deg({v})={len(adj[v])}",
                {},
            )

    visited = [False] * num_vertices
    num_stars = 0
    max_star_deg = 0
    for s in range(num_vertices):
        if visited[s] or not adj[s]:
            continue
        q = deque([s])
        visited[s] = True
        comp_nodes = []
        comp_deg_sum = 0
        while q:
            u = q.popleft()
            comp_nodes.append(u)
            comp_deg_sum += len(adj[u])
            for w in adj[u]:
                if not visited[w]:
                    visited[w] = True
                    q.append(w)
        comp_edges = comp_deg_sum // 2
        if comp_edges != len(comp_nodes) - 1:
            return (
                False,
                f"component containing {s} has cycle (|V|={len(comp_nodes)}, |E|={comp_edges})",
                {},
            )
        high_deg = [u for u in comp_nodes if len(adj[u]) >= 2]
        if len(high_deg) > 1:
            return (
                False,
                f"component containing {s} has {len(high_deg)} vertices of degree >= 2",
                {},
            )
        num_stars += 1
        dmax = max(len(adj[u]) for u in comp_nodes)
        if dmax > max_star_deg:
            max_star_deg = dmax

    return (
        True,
        "OK",
        {"edges": len(edge_list), "non_trivial_stars": num_stars, "max_star_deg": max_star_deg},
    )


def verify_witness_dict(data, materialize_full_qn=True, require_all_colors=True, require_full_span=True):
    if not isinstance(data, dict):
        return False, "top-level JSON must be an object", {}

    for field in ("n", "m", "k", "generators", "edges"):
        if field not in data:
            return False, f"missing required field '{field}'", {}

    n, m, k = data["n"], data["m"], data["k"]
    gens = data["generators"]
    edges = data["edges"]

    if not (_is_strict_int(n) and _is_strict_int(m) and _is_strict_int(k)):
        return False, "n, m, k must be strict integers", {}
    if n < 1 or m < 1 or k < 1:
        return False, f"invalid dimensions n={n}, m={m}, k={k}", {}
    if not isinstance(gens, list) or len(gens) != n:
        return False, f"expected {n} generators, got {len(gens) if isinstance(gens, list) else type(gens)}", {}
    if not isinstance(edges, list):
        return False, "edges must be a list", {}

    N = 1 << m
    for r, g in enumerate(gens):
        if not _is_strict_int(g) or not (1 <= g < N):
            return False, f"invalid generator g[{r}]={g} for F_2^{m}", {}

    # Check linear span over F_2^m
    span = {0}
    for g in gens:
        span |= {x ^ g for x in span}
    if require_full_span and len(span) != N:
        return False, f"generators do not span F_2^{m} (span size {len(span)} != {N})", {}

    expected_edges = set()
    for r, g in enumerate(gens):
        for a in range(N):
            b = a ^ g
            if a < b:
                expected_edges.add((a, b, r))

    seen_edges = set()
    color_edges = [[] for _ in range(k)]
    coord_inc = [[set() for _ in range(k)] for _ in range(N)]
    edge_rows = []
    lift_color = {}

    for idx, rec in enumerate(edges):
        if not isinstance(rec, dict):
            return False, f"edge row {idx} is not an object", {}
        for fld in ("u", "v", "coord", "gen", "color"):
            if fld not in rec or not _is_strict_int(rec[fld]):
                return False, f"edge row {idx} has invalid or non-integer field '{fld}'", {}
        u, v, r, gen, c = rec["u"], rec["v"], rec["coord"], rec["gen"], rec["color"]
        if not (0 <= u < N and 0 <= v < N):
            return False, f"edge row {idx} endpoint out of range: ({u}, {v})", {}
        if not (0 <= r < n):
            return False, f"edge row {idx} invalid coord {r}", {}
        if not (0 <= c < k):
            return False, f"edge row {idx} invalid color {c}", {}
        if gen != gens[r]:
            return False, f"edge row {idx} gen={gen} != generators[{r}]={gens[r]}", {}
        if (u ^ v) != gens[r]:
            return False, f"edge row {idx} ({u},{v}) coord {r} has u^v={u^v} != gen={gens[r]}", {}
        a, b = (u, v) if u < v else (v, u)
        key = (a, b, r)
        if key in seen_edges:
            return False, f"duplicate edge {key} in witness", {}
        seen_edges.add(key)
        color_edges[c].append((a, b))
        coord_inc[a][c].add(r)
        coord_inc[b][c].add(r)
        edge_rows.append((a, b, r, c))
        lift_color[(a, r)] = c
        lift_color[(b, r)] = c

    if seen_edges != expected_edges:
        missing = len(expected_edges - seen_edges)
        extra = len(seen_edges - expected_edges)
        return False, f"edge mismatch in quotient: missing={missing}, extra={extra}", {}

    if require_all_colors:
        empty_cols = [c for c in range(k) if not color_edges[c]]
        if empty_cols:
            return False, f"unused color classes: {empty_cols}", {}

    # Independent check A: exact local coordinate-incidence lifting criterion
    for a, b, r, c in edge_rows:
        if coord_inc[a][c] != {r} and coord_inc[b][c] != {r}:
            return (
                False,
                f"local star criterion failed on ({a},{b},coord={r},color={c}): "
                f"D(a,c)={sorted(coord_inc[a][c])}, D(b,c)={sorted(coord_inc[b][c])}",
                {},
            )

    # Independent check B: explicit BFS simple star-forest check per color class
    quotient_color_counts = []
    for c in range(k):
        ok, reason, stats = check_star_forest_from_edges(N, color_edges[c])
        if not ok:
            return False, f"quotient color {c} failed star-forest check: {reason}", {}
        quotient_color_counts.append(stats["edges"])

    summary = {
        "n": n,
        "m": m,
        "k": k,
        "quotient_vertices": N,
        "quotient_edges": len(expected_edges),
        "quotient_color_counts": quotient_color_counts,
        "full_expanded": False,
    }

    # Explicit full Q_n expansion for small dimensions (n <= 14)
    if materialize_full_qn and n <= 14:
        V_qn = 1 << n
        E_qn_expected = n * (1 << (n - 1))
        phi = [0] * V_qn
        for x in range(1, V_qn):
            lsb = x & -x
            bit = lsb.bit_length() - 1
            phi[x] = phi[x ^ lsb] ^ gens[bit]

        qn_color_edges = [[] for _ in range(k)]
        total_edges = 0
        for x in range(V_qn):
            px = phi[x]
            for r in range(n):
                y = x ^ (1 << r)
                if x < y:
                    if (px ^ phi[y]) != gens[r]:
                        return False, f"homomorphism violation at ({x}, {y}, r={r})", {}
                    c = lift_color[(px, r)]
                    qn_color_edges[c].append((x, y))
                    total_edges += 1

        if total_edges != E_qn_expected:
            return False, f"full Q_{n} edge count mismatch: {total_edges} != {E_qn_expected}", {}

        full_counts = []
        full_stars = []
        for c in range(k):
            ok, reason, stats = check_star_forest_from_edges(V_qn, qn_color_edges[c])
            if not ok:
                return False, f"full Q_{n} color {c} failed star-forest check: {reason}", {}
            full_counts.append(stats["edges"])
            full_stars.append(stats["non_trivial_stars"])

        summary.update(
            {
                "full_expanded": True,
                "full_vertices": V_qn,
                "full_edges": total_edges,
                "full_color_counts": full_counts,
                "full_star_counts": full_stars,
            }
        )

    return True, "ALL CHECKS PASSED", summary


def verify_quotient_witness(witness_path, materialize_full_qn=True):
    try:
        with open(witness_path, "r", encoding="utf-8") as f:
            data = json.load(f, object_pairs_hook=_reject_duplicate_keys)
    except Exception as exc:
        return False, f"JSON parse error: {exc}", {}
    return verify_witness_dict(data, materialize_full_qn=materialize_full_qn)


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: verify_sa_hypercube.py <witness.json> [--no-full]")
        sys.exit(2)
    full = "--no-full" not in sys.argv
    ok, msg, info = verify_quotient_witness(sys.argv[1], materialize_full_qn=full)
    if not ok:
        print(f"[FAIL] {msg}")
        sys.exit(1)
    print(
        f"[PASS] Q_{info['n']} quotient Cay(F_2^{info['m']}, S) "
        f"(|V|={info['quotient_vertices']}, |E|={info['quotient_edges']}) -> k={info['k']} simple star forests"
    )
    if info.get("full_expanded"):
        print(
            f"[PASS] Explicit full Q_{info['n']} (|V|={info['full_vertices']}, |E|={info['full_edges']}) "
            f"verified: edge counts={info['full_color_counts']}"
        )
    sys.exit(0)
