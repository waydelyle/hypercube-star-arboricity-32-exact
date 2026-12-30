# Thirty-Two Exact Hypercube Star Arboricity Values (`sa(Q_11) = 7` Through `Q_59`), Settling Karisani-Mahmoodian-Sobhani Conjecture 1 for All `2 <= n <= 66`

Machine-verified Cayley-quotient star-forest decomposition witnesses establishing **32 exact star arboricity values** `sa(Q_n)` of `n`-dimensional hypercubes `Q_n` beyond the Karisani, Mahmoodian, and Sobhani (2014) product baseline: **19 independent odd dimensions (`n = 11` and `n = 19..59`)** plus **13 even-dimensional corollaries (`n = 22..58`) via KMS (2014) Theorem 1** (each also verified explicitly as a projected quotient witness from `Q_{n+1}`). Together with `sa(Q_1) = 1` handled separately and earlier exact families, these results settle **Karisani-Mahmoodian-Sobhani (2014) Conjecture 1 for all `2 <= n <= 66`** (expanding verified coverage from `n <= 10` to `2 <= n <= 66`).

![Hypercube Star Arboricity Summary](figures/hypercube_star_arboricity.png)

---

## Summary of Main Results

1. **Resolution of the Smallest Open Case (`Q_11`):** We establish `sa(Q_11) = 7` (improving the KMS 2014 upper bound from `8` to `7`) via a 16-vertex Cayley quotient `Cay(F_2^4, {5..15})` (`88` edges) whose lift explicitly partitions all `2,048` vertices and `11,264` edges of `Q_11` into `7` disjoint simple star forests.
2. **All 32 Open Dimensions in `2 <= n <= 66` Settled (`19` Independent Odd + `13` Even Corollaries):**
   - **19 independent odd dimensions:** `n in {11, 19, 21, 23, 25, 27, 35, 37, 39, 41, 43, 45, 47, 49, 51, 53, 55, 57, 59}` (exact witnesses in `witnesses/`).
   - **13 even-dimensional corollaries:** `n in {22, 24, 26, 38, 40, 42, 46, 48, 50, 52, 54, 56, 58}` following from KMS (2014) Theorem 1 (`sa(Q_{2k}) <= sa(Q_{2k+1}) = k + 2` and `sa(Q_{2k+2}) <= sa(Q_{2k+1}) + 1 = k + 3`, matching Truszczynski lower bounds) and verified explicitly by projecting out the final coordinate of the `Q_{n+1}` witness.
   - **Separate handling of `n = 1`:** `Q_1 = K_2` has `sa(Q_1) = 1` (KMS 2014 Table 2), recorded separately from the Conjecture 1 formula `floor(n/2) + 2` (`n != 2^a - 2`) and `2^{a-1}` (`n = 2^a - 2`, `a >= 2`), which holds for **all `2 <= n <= 66`**.
   - **Improvements over the KMS (2014) product baseline:** `22` dimensions improve by `-1`, `9` dimensions improve by `-2` (`Q_25, Q_41, Q_49, Q_51, Q_52, Q_53, Q_54, Q_56, Q_57`), and `Q_55` improves by `-3` (`32 -> 29`).
3. **Explicit Finite-Range Corollary & Recomputed Product Bounds (`n >= 64`):**
   - Feeding our exact `2 <= n <= 66` frontier into Cartesian-product subadditivity (`sa(Q_{a+b}) <= sa(Q_a) + sa(Q_b)`) with Truszczynski's `sa(Q_{2^t - 2}) = 2^{t-1}` yields the **explicit finite-range corollary**:
     `sa(Q_n) <= n/2 + floor(log_2 n) - 3` for all even `n >= 64`,
     improving Karisani, Mahmoodian, and Sobhani (2014, `arXiv:1312.5698`, p. 9) **Corollary 4** (`ceil(n/2) + floor(log_2 n) - 1`) by `-2` for every even `n >= 64`.
   - **Explicit comparison against KMS (2014) Theorem 3 across all `2,017` even `n in [64, 4096]`:**
     - The **displayed closed-form corollary** (`n/2 + floor(log_2 n) - 3`) strictly improves KMS Theorem 3 at **`123`** even dimensions, ties at `282`, and is weaker than Theorem 3 at **`1,612`** even dimensions.
     - **Recomputing the product bound directly** from our new exact values strictly improves KMS Theorem 3 at **`819`** even dimensions (`630` by `-1`, `189` by `-2`), ties at `1,198`, and is weaker at `0` (and also improves odd dimensions such as `Q_117 = Q_55 box Q_62`: `64 -> 61`).
     - At `n = 70`, both the displayed corollary and the recomputed product bound equal `38` against Truszczynski's lower bound `37`, establishing **`37 <= sa(Q_70) <= 38`** (equality is not proved).
   - **Asymptotic context (Wu & Peng, 2026):** Wu and Peng (27 Dec 2026, `DOI: 10.5281/zenodo.25697006`) state an unrefereed bound `sa(G) <= ceil(D/2) + (1/2) ln D + O(1)` under a common-neighbor hypothesis satisfied by `Q_n` for sufficiently large `n` (around `6 x 10^9` and above). Their bound is asymptotically stronger for sufficiently large `n`, whereas its `O(1)` is non-explicit and our explicit closed-form and product bounds govern practical finite dimensions.
4. **Related Lineage (`sa(G) <= chi_a(G)` & Prior Releases):**
   - Exact families `n = 2^k - 2` and `n = 2^k - 1` are due to Truszczynski (1986) and Fellows, Hoover, and Harary (1988), with star arboricity introduced by Akiyama and Kano (1982/1985) and extended to `2^k - 4, 2^k - 3, 2^k, 2^k + 1, 2^k + 2, 2^k + 4, 2^i + 2^j - 4` by Karisani, Mahmoodian, and Sobhani (2014).
   - By Hakimi, Mitchem, and Schmeichel (1996), `sa(G) <= chi_a(G)` (acyclic chromatic number), connecting this problem to Fertin, Godard, and Raspaud (2003), Kirtisoglu (`arXiv:2612.31272`, 2026), and Lyle (`DOI: 10.5281/zenodo.25780300`, 2026, [`waydelyle/hypercube-acyclic-chromatic-records`](https://github.com/waydelyle/hypercube-acyclic-chromatic-records)). The acyclic bounds in Lyle (2026) imply `sa` upper bounds of `8, 14, 16` on `Q_11, Q_21, Q_25`, which are strictly weaker than the exact values `7, 12, 14` established here.
   - Relative to the KMS (2014) baseline, no superseding exact table for these 32 dimensions was located in the literature searches listed; see [data/sources.md](data/sources.md) for full search-limit disclosures.

---

## Verification Quickstart

Run the entire self-contained verification suite (requires only Python 3 and a C++20 compiler such as `g++` or `clang++`):

```bash
python3 verification/run_all_checks.py
shasum -a 256 -c SHA256SUMS
```

This single command independently checks:
- **All `32/32` canonical quotient witnesses** (`19` odd + `13` even, `37,952` coordinate-labelled quotient edges) via both `verification/verify_sa_hypercube.py` (local degree criterion + BFS) and zero-shared-code compiled `verification/verify_sa_independent.cpp`.
- **Full explicit hypercube expansions** on `Q_5` (`32` V, `80` E), `Q_6` (`64` V, `192` E), `Q_9` (`512` V, `2,304` E), and `Q_11` (`2,048` V, `11,264` E).
- **Lower bounds, KMS (2014) Theorem 1/Theorem 3/Corollary 4 checks, and `[64, 4096]` product bounds** (`2,017` Corollary 4 improvements, `123` displayed-formula wins vs Theorem 3, `819` recomputed product-bound wins vs Theorem 3, `37 <= sa(Q_70) <= 38`, `Q_117: 64 -> 61`).
- **Archived UNSAT lower-bound control (`Q_4` at `k = 3`):** Pure-Python RUP replay of `certificates/q4_k3.cnf` and `certificates/q4_k3.drat` (`14,267` additions verified to the empty clause without trusting any SAT solver).
- **`18/18` hostile negative controls** (missing edge, duplicate edge, XOR forgery, zero generator, out-of-range color, boolean endpoint, unused color class, forced `P_4`, forced `C_4`, same-color parallel edges, deficient span, corrupted DRAT proof, etc.) strictly rejected.

---

## Repository Contents

| Path | Description |
|---|---|
| [paper/MANUSCRIPT.md](paper/MANUSCRIPT.md) | Full technical manuscript with proofs, complete 32-record table, KMS Theorem 3 / Wu & Peng (2026) / `chi_a` comparisons, and search-limit disclosures |
| [witnesses/](witnesses/) | All 32 canonical JSON witnesses (`q11_k07.json` through `q59_k31.json`) |
| [data/records.csv](data/records.csv) | Machine-readable table of all 32 exact values (`19` odd + `13` even corollaries) |
| [data/dead_end_ledger.csv](data/dead_end_ledger.csv) | Complete 46-row log of calibrations, dead ends, and verified records |
| [data/sources.md](data/sources.md) | Bibliography, prior-art attribution, and transparent search-limit disclosures |
| [certificates/](certificates/) | Archived `Q_4` (`k = 3`) UNSAT CNF, DRAT proof, and `drat-trim` verification log |
| [verification/](verification/) | Standalone Python & C++20 verifiers, calibration witnesses (`Q_5, Q_6, Q_9`), product-bound checker, RUP proof checker, and master runner |
| [solvers/](solvers/) | Reproducible C++20 Manifold Max-Flow SA solver and CaDiCaL SAT encoder |
| [figures/](figures/) | Publication figure (`hypercube_star_arboricity.png`) and reproducible generator script |
| [SHA256SUMS](SHA256SUMS) | SHA-256 manifest covering every repository file |

---

## Citation & License

- **Author:** Wayde Lyle (ORCID: [0009-0002-3379-4540](https://orcid.org/0009-0002-3379-4540))
- **License:** [MIT](LICENSE)
- **Related Release:** Wayde Lyle (2026), *Hypercube Acyclic Chromatic Records*, `DOI: 10.5281/zenodo.25780300`
