# Thirty-Two Exact Hypercube Star Arboricity Values (`sa(Q_11) = 7` Through `Q_59`), Settling Karisani-Mahmoodian-Sobhani Conjecture 1 for All `2 <= n <= 66`

**Author:** Wayde Lyle (Independent, Isle of Man; ORCID: `0009-0002-3379-4540`)  
**Date:** December 2026  
**License:** MIT

---

## Abstract

The star arboricity `sa(G)` of a graph `G` is the minimum number of star forests (unions of vertex-disjoint stars `K_{1,d}`) partitioning `E(G)`. For the `n`-dimensional hypercube `Q_n`, Karisani, Mahmoodian, and Sobhani (*Australas. J. Combin.* 59(2), 282-292, 2014; `arXiv:1312.5698v2`) conjectured that `sa(Q_n) = floor(n/2) + 2` for `n != 2^a - 2` (`n >= 2`) and `sa(Q_{2^a - 2}) = 2^{a-1}` (`a >= 2`), with `sa(Q_1) = 1` handled separately. Prior exact families settled all `n <= 10` and highlighted `sa(Q_11)` (`7 <= sa(Q_11) <= 8`) as the smallest open case.

Using Cayley-quotient star-forest lifting on `Cay(F_2^m, S)` together with a manifold-constrained bipartite-matching search solver, we construct and independently double-verify explicit witnesses for all **32 previously open dimensions in `2 <= n <= 66`** beyond the Karisani, Mahmoodian, and Sobhani (2014) product baseline: **19 independent odd dimensions (`n = 11` and `n in {19, 21, 23, 25, 27, 35, 37, 39, 41, 43, 45, 47, 49, 51, 53, 55, 57, 59}`)** plus **13 even-dimensional corollaries (`n in {22, 24, 26, 38, 40, 42, 46, 48, 50, 52, 54, 56, 58}`)** following from KMS (2014) Theorem 1 and explicitly verified as projected quotient witnesses from `Q_{n+1}`. This settles Conjecture 1 for **all `2 <= n <= 66`** (with `sa(Q_1) = 1` separately), expanding verified contiguous coverage from `n <= 10` to `2 <= n <= 66`.

As an **explicit finite-range corollary**, induction from the `2 <= n <= 66` frontier yields `sa(Q_n) <= n/2 + floor(log_2 n) - 3` for every even `n >= 64`, improving KMS (2014) **Corollary 4** (`ceil(n/2) + floor(log_2 n) - 1`) by `2`. Across all `2,017` even dimensions in `[64, 4096]`, this displayed formula strictly improves KMS (2014) **Theorem 3** at `123` dimensions (tying `282` and trailing at `1,612`), whereas recomputing the Cartesian-product bound directly from our new exact frontier strictly improves KMS (2014) Theorem 3 at **`819`** even dimensions (`630` by `1`, `189` by `2`, `0` worse) as well as odd cases such as `Q_117` (`64 -> 61`). For sufficiently large `n` (around `6 x 10^9` and above), the unrefereed bound `ceil(D/2) + (1/2) ln D + O(1)` of Wu and Peng (27 Dec 2026, `DOI: 10.5281/zenodo.25697006`) is asymptotically stronger, while our explicit closed-form and product bounds govern practical finite dimensions. All 32 witnesses, full expansions for `Q_5, Q_6, Q_9, Q_11`, an archived `Q_4` (`k = 3`) UNSAT DRAT refutation control, and `18` hostile negative controls are verified end-to-end by standalone Python and C++20 code.

---

## 1. Introduction and Prior-Art Lineage

Star arboricity `sa(G)` was introduced by Akiyama and Kano (1982/1985) under the name *star decomposition index* (establishing `sa(K_n) = ceil(n/2) + 1` for `n >= 4`) and independently studied as the *galactic number* `gal(G)` by Fellows, Hoover, and Harary (1988). For `n`-regular graphs with `n >= 2`, Truszczynski (1986) established the fundamental lower bounds:
- **Theorem B (Truszczynski, 1986):** `sa(G) >= ceil(n/2) + 1` for every `n`-regular graph (`n >= 2`).
- **Lemma 2 (Truszczynski, 1986):** If `n` is even and `(n/2 + 1)` does not divide `|V(G)|`, then `sa(G) >= n/2 + 2`.

For the `n`-dimensional hypercube `Q_n` (`|V(Q_n)| = 2^n`), `(n/2 + 1)` divides `2^n` if and only if `n/2 + 1 = 2^{a-1}`, i.e., `n = 2^a - 2` (`a >= 2`). Together with `Q_1 = K_2` (`sa(Q_1) = 1`), this yields the lower bound:
- `sa(Q_1) = 1` (single edge, handled separately),
- `sa(Q_{2^a - 2}) >= 2^{a-1} = n/2 + 1` for `a >= 2`,
- `sa(Q_n) >= floor(n/2) + 2` for all `n >= 2` with `n != 2^a - 2`.

Earlier exact families were established across three stages:
1. **Truszczynski (1986)** proved `sa(Q_{2^k - 2}) = 2^{k-1}` for all `k >= 2` (Theorem C in KMS 2014) and `sa(Q_{2^k - 1}) = 2^{k-1} + 1` (also proved by **Fellows, Hoover, and Harary, 1988**, who established Cartesian-product subadditivity `sa(G box H) <= sa(G) + sa(H)`).
2. **Karisani, Mahmoodian, and Sobhani (2014)** (*Australas. J. Combin.* **59**(2), 282-292; `arXiv:1312.5698v2`) extended exact values to `n in {2^k - 4, 2^k - 3, 2^k, 2^k + 1, 2^k + 2, 2^k + 4, 2^i + 2^j - 4}` (`i >= j >= 2`), proved **Theorem 1** (that Conjecture 1 at an odd `n` implies it at `n - 1` and `n + 1`), settled all `n <= 10` (Table 2, p. 289), and explicitly singled out `sa(Q_11)` (`7 <= sa(Q_11) <= 8`) as **the smallest unknown case**.
3. **Connection to Acyclic Chromatic Number (`sa(G) <= chi_a(G)`):** Hakimi, Mitchem, and Schmeichel (1996) showed `sa(G) <= chi_a(G)` (rooting each bicolored tree in a proper acyclic coloring and assigning each edge the color of its parent endpoint decomposes `E(G)` into star forests). Accordingly, the conjecture `chi_a(Q_d) = floor(d/2) + 2` of **Fertin, Godard, and Raspaud (2003)** would, if proved for all `d`, imply the conjectured upper bounds on `sa(Q_d)`. **Kirtisoglu (2026, `arXiv:2612.31272`)** determines exact `chi_a(Q_d)` at `d = 2^{r+1} - 2`, where `sa(Q_d)` was already established by Truszczynski (1986). Prior acyclic chromatic bounds in **Lyle (2026, `DOI: 10.5281/zenodo.25780300`, `waydelyle/hypercube-acyclic-chromatic-records`)** yield `chi_a(Q_11) <= 8`, `chi_a(Q_21) <= 14`, and `chi_a(Q_25) <= 16`; via `sa(G) <= chi_a(G)` these imply `sa` upper bounds of `8, 14, 16`, all strictly weaker than the exact values `7, 12, 14` established here.

**Conjecture 1 (Karisani, Mahmoodian, and Sobhani, 2014, restated cleanly for `n >= 2`):**
For all integers `n >= 2`:
- `sa(Q_n) = 2^{a-1} = n/2 + 1` if `n = 2^a - 2` (`a >= 2`), and
- `sa(Q_n) = floor(n/2) + 2` otherwise.
(The `n = 1` case `sa(Q_1) = 1` is recorded separately, consistent with KMS 2014 Table 2.)

Relative to the reproducible KMS (2014) product baseline, **none located in the literature searches listed** resolves `sa(Q_11)` or any of the remaining 31 open dimensions in `19 <= n <= 59`; see Section 6 and [data/sources.md](../data/sources.md) for the exact scope and search-limit disclosures.

---

## 2. Exact Cayley-Quotient Lifting and Manifold Matching Search

### 2.1 Linear Cayley-Quotient Blow-Up Lemma

Let `S = (g_0, g_1, ..., g_{n-1})` be an ordered sequence of `n` non-zero vectors in `F_2^m \ {0}` (possibly with repetitions) whose linear span equals `F_2^m`. Define the surjective linear map `phi: F_2^n -> F_2^m` by `phi(x) = XOR_{r: x_r = 1} g_r`, and let `H = Cay(F_2^m, S)` be the `n`-regular Cayley multigraph on `N = 2^m` vertices whose `n * 2^{m-1}` coordinate-labelled edges are the disjoint union of the `n` perfect matchings `M_r = {({a, a XOR g_r}, r) : a in F_2^m}` (`r = 0, ..., n-1`).

For a coloring of `E(H)` with colors `0, ..., k-1` and each vertex `a in F_2^m`, let `D(a, c) subseteq {0, ..., n-1}` denote the set of coordinate indices `r` whose incident edge at `a` has color `c`.

**Lemma 1 (Exact Quotient Lifting Criterion):** Let `S = (g_0, ..., g_{n-1})` span `F_2^m` with `g_r != 0` for all `r`. Suppose every coordinate-labelled edge `({a, b}, r)` of `H` assigned color `c` satisfies:
1. No two parallel edges between `a` and `b` receive the same color `c`, and
2. `D(a, c) = {r}` or `D(b, c) = {r}` (equivalently, each color class `F_c` is a simple star forest in `H`).

Then lifting each edge `{x, x XOR e_r}` of `Q_n` to the color of `({phi(x), phi(x) XOR g_r}, r)` partitions `E(Q_n)` into `k` simple star forests, proving `sa(Q_n) <= k`.

*Proof:* Since `phi(x XOR e_r) = phi(x) XOR g_r` and `g_r != 0`, every edge of `Q_n` inherits a unique color and `phi` maps the fiber over `a` bijectively onto the fiber over `b = a XOR g_r` along coordinate `r`. For any vertex `x in V(Q_n)` with `phi(x) = a`, the incident edges of `x` in color `c` correspond bijectively to `D(a, c)` (distinct coordinates yield distinct neighbors `x XOR e_r`), so `deg_{tilde{F}_c}(x) = |D(a, c)|`. Condition (2) ensures that every edge `{x, y}` in `tilde{F}_c` has at least one endpoint of degree `1` in `tilde{F}_c`. A simple graph in which every edge has a degree-1 endpoint cannot contain any cycle or any `P_4`, so every connected component of `tilde{F}_c` is a star `K_{1,d}`. Moreover, condition (2) is also necessary for a full-rank lift: if some row `({a, b}, r, c)` had `i in D(a, c) \ {r}` and `h in D(b, c) \ {r}`, then for any `x` with `phi(x) = a` and `y = x XOR e_r`, the four vertices `x XOR e_i, x, y, y XOR e_h` would be distinct (since `e_i XOR e_h != e_r`) and would form a monochromatic `P_4` (or `C_4` if `i = h`). Q.E.D.

### 2.2 Center-Set Bipartite Matching and Exact Feasibility Manifold

A multigraph `H = (V, E)` admits a partition into `k` simple star forests with candidate center sets `C_0, ..., C_{k-1} subseteq V` if and only if the bipartite graph `B(C)` with left side `E(H)`, right side `V(H) x {0, ..., k-1}`, and edges
- `e = {u, v} -- (v, c)` when `u in C_c` and `v not in C_c`,
- `e = {u, v} -- (u, c)` when `v in C_c` and `u not in C_c`,
admits a left-perfect matching of size `|E(H)|`. (In this encoding, candidate centers may remain unused in a color class if desired, and any single-edge star may designate either endpoint as its center; the witness format stores only explicit edge colors and is verified independently without trusting center hints.)

For odd `n >= 5` and `k = (n + 3)/2` (`n > k`) on `N = 2^m` vertices (`|E| = nN/2`), every feasible center matrix `ctr in {0, 1}^{N x k}` lies on the necessary manifold:
- `sum_{c=0}^{k-1} ctr[v, c] >= 1` for every vertex `v` (since `deg(v) = n > k`, no vertex can be a leaf in all `k` forests; at `n = 3`, `n = k = 3` allows a vertex to be a leaf in all three coordinate matchings, so `n >= 5` is the exact domain for `n > k`), and
- `sum_{v, c} ctr[v, c] <= k N - |E| = (3/2) N` (exact capacity bound independent of `n`, e.g., `Q_25` uses `47` of `48` center slots).

Our C++20 solver (`solvers/sa_flow_manifold.cpp`) searches directly on this manifold via balanced initialization, manifold-preserving row-shift and center-transfer moves biased toward unmatched edges, simulated annealing, timestamped incremental Kuhn augmenting-path DFS, and zero-copy rollback.

---

## 3. Complete Table of 32 Exact Values (`2 <= n <= 66`)

All 32 previously open dimensions in `2 <= n <= 66` are partitioned cleanly into **19 independent odd dimensions** (solved directly on Cayley quotients of order `16, 32, 64`) and **13 even-dimensional corollaries** (following from KMS 2014 Theorem 1 and verified explicitly by projecting out the final coordinate of the `Q_{n+1}` witness). Together with `sa(Q_1) = 1` separately and the 33 prior exact dimensions in `2 <= n <= 66`, Conjecture 1 is settled for all `2 <= n <= 66`.

| Dim `n` | Type | Truszczynski LB | Prior KMS (2014) UB | **Exact `sa(Q_n)`** | Gain | Quotient `Cay(F_2^m, S)` | Witness File |
|---:|:---|---:|---:|---:|---:|:---|:---|
| **11** | Independent odd | 7 | 8 | **7** | -1 | `m=4` (16V, 88E) -> Full `Q_11` (2048V, 11264E) | `witnesses/q11_k07.json` |
| **19** | Independent odd | 11 | 12 | **11** | -1 | `m=5` (32V, 304E) | `witnesses/q19_k11.json` |
| **21** | Independent odd | 12 | 13 | **12** | -1 | `m=4` (16V, 168E multigraph) | `witnesses/q21_k12.json` |
| **22** | Even corollary (Thm 1) | 13 | 14 | **13** | -1 | `m=5` (32V, 352E; proj. of `Q_23`) | `witnesses/q22_k13.json` |
| **23** | Independent odd | 13 | 14 | **13** | -1 | `m=5` (32V, 368E) | `witnesses/q23_k13.json` |
| **24** | Even corollary (Thm 1) | 14 | 15 | **14** | -1 | `m=5` (32V, 384E; proj. of `Q_25`) | `witnesses/q24_k14.json` |
| **25** | Independent odd | 14 | 16 | **14** | -2 | `m=5` (32V, 400E) | `witnesses/q25_k14.json` |
| **26** | Even corollary (Thm 1) | 15 | 16 | **15** | -1 | `m=5` (32V, 416E; proj. of `Q_27`) | `witnesses/q26_k15.json` |
| **27** | Independent odd | 15 | 16 | **15** | -1 | `m=5` (32V, 432E) | `witnesses/q27_k15.json` |
| **35** | Independent odd | 19 | 20 | **19** | -1 | `m=6` (64V, 1120E) | `witnesses/q35_k19.json` |
| **37** | Independent odd | 20 | 21 | **20** | -1 | `m=6` (64V, 1184E) | `witnesses/q37_k20.json` |
| **38** | Even corollary (Thm 1) | 21 | 22 | **21** | -1 | `m=6` (64V, 1216E; proj. of `Q_39`) | `witnesses/q38_k21.json` |
| **39** | Independent odd | 21 | 22 | **21** | -1 | `m=6` (64V, 1248E) | `witnesses/q39_k21.json` |
| **40** | Even corollary (Thm 1) | 22 | 23 | **22** | -1 | `m=6` (64V, 1280E; proj. of `Q_41`) | `witnesses/q40_k22.json` |
| **41** | Independent odd | 22 | 24 | **22** | -2 | `m=6` (64V, 1312E) | `witnesses/q41_k22.json` |
| **42** | Even corollary (Thm 1) | 23 | 24 | **23** | -1 | `m=6` (64V, 1344E; proj. of `Q_43`) | `witnesses/q42_k23.json` |
| **43** | Independent odd | 23 | 24 | **23** | -1 | `m=6` (64V, 1376E) | `witnesses/q43_k23.json` |
| **45** | Independent odd | 24 | 25 | **24** | -1 | `m=6` (64V, 1440E) | `witnesses/q45_k24.json` |
| **46** | Even corollary (Thm 1) | 25 | 26 | **25** | -1 | `m=6` (64V, 1472E; proj. of `Q_47`) | `witnesses/q46_k25.json` |
| **47** | Independent odd | 25 | 26 | **25** | -1 | `m=6` (64V, 1504E) | `witnesses/q47_k25.json` |
| **48** | Even corollary (Thm 1) | 26 | 27 | **26** | -1 | `m=6` (64V, 1536E; proj. of `Q_49`) | `witnesses/q48_k26.json` |
| **49** | Independent odd | 26 | 28 | **26** | -2 | `m=6` (64V, 1568E) | `witnesses/q49_k26.json` |
| **50** | Even corollary (Thm 1) | 27 | 28 | **27** | -1 | `m=6` (64V, 1600E; proj. of `Q_51`) | `witnesses/q50_k27.json` |
| **51** | Independent odd | 27 | 29 | **27** | -2 | `m=6` (64V, 1632E) | `witnesses/q51_k27.json` |
| **52** | Even corollary (Thm 1) | 28 | 30 | **28** | -2 | `m=6` (64V, 1664E; proj. of `Q_53`) | `witnesses/q52_k28.json` |
| **53** | Independent odd | 28 | 30 | **28** | -2 | `m=6` (64V, 1696E) | `witnesses/q53_k28.json` |
| **54** | Even corollary (Thm 1) | 29 | 31 | **29** | -2 | `m=6` (64V, 1728E; proj. of `Q_55`) | `witnesses/q54_k29.json` |
| **55** | Independent odd | 29 | 32 | **29** | -3 | `m=6` (64V, 1760E) | `witnesses/q55_k29.json` |
| **56** | Even corollary (Thm 1) | 30 | 32 | **30** | -2 | `m=6` (64V, 1792E; proj. of `Q_57`) | `witnesses/q56_k30.json` |
| **57** | Independent odd | 30 | 32 | **30** | -2 | `m=6` (64V, 1824E) | `witnesses/q57_k30.json` |
| **58** | Even corollary (Thm 1) | 31 | 32 | **31** | -1 | `m=6` (64V, 1856E; proj. of `Q_59`) | `witnesses/q58_k31.json` |
| **59** | Independent odd | 31 | 32 | **31** | -1 | `m=6` (64V, 1888E) | `witnesses/q59_k31.json` |

---

## 4. Explicit Finite-Range Corollary, KMS Theorem 3 Comparison, and Asymptotic Context

### 4.1 Explicit Finite-Range Corollary for Even `n >= 64`

**Corollary (Explicit Finite-Range Upper Bound):** For every even integer `n >= 64`,
`sa(Q_n) <= n/2 + floor(log_2 n) - 3`,
which improves Karisani, Mahmoodian, and Sobhani (2014, *Australas. J. Combin.* 59(2), p. 290; `arXiv:1312.5698v2`, p. 9) **Corollary 4** (`sa(Q_n) <= ceil(n/2) + floor(log_2 n) - 1`) by `-2` for every even `n >= 64`.

*Proof:* By strong induction on `t = floor(log_2 n) >= 6`.
- **Base case (`t = 6`, even `64 <= n <= 126`):** For `n in {64, 66}`, `sa(Q_n) = n/2 + 2 <= n/2 + 3 = n/2 + t - 3`. For even `68 <= n <= 126`, set `r = n - 62`; then `r` is even and `6 <= r <= 64`. By our verified exact frontier on `2 <= r <= 66`, `sa(Q_r) <= r/2 + 2`. By Cartesian-product subadditivity (`sa(Q_{a+b}) <= sa(Q_a) + sa(Q_b)`) and Truszczynski's Theorem C (`sa(Q_62) = 32`),
  `sa(Q_n) <= sa(Q_62) + sa(Q_r) <= 32 + (n - 62)/2 + 2 = n/2 + 3 = n/2 + floor(log_2 n) - 3`.
- **Inductive step (`t >= 7`, even `2^t <= n <= 2^{t+1} - 2`):** Set `A = 2^t`. If `n in {A, A + 2}`, `sa(Q_n) = n/2 + 2 <= n/2 + t - 3`. If `n = 2A - 2`, `sa(Q_n) = A = n/2 + 1 <= n/2 + t - 3`. Otherwise `A + 4 <= n <= 2A - 4`; set `r = n - (A - 2)`, so `r` is even and `6 <= r <= A - 2`.
  - If `r <= 66`, then `sa(Q_r) <= r/2 + 2`, giving `sa(Q_n) <= A/2 + r/2 + 2 = n/2 + 3 <= n/2 + t - 3`.
  - If `r >= 68`, then `6 <= floor(log_2 r) <= t - 1`, so by the strong induction hypothesis `sa(Q_r) <= r/2 + floor(log_2 r) - 3 <= r/2 + t - 4`. Hence
    `sa(Q_n) <= sa(Q_{A - 2}) + sa(Q_r) <= A/2 + (n - (A - 2))/2 + t - 4 = n/2 + t - 3 = n/2 + floor(log_2 n) - 3`.
Q.E.D.

### 4.2 Explicit Comparison Against KMS (2014) Theorem 3 Across `n in [64, 4096]`

Because KMS (2014) **Theorem 3** (p. 289) is itself substantially sharper than KMS (2014) Corollary 4 at most even dimensions, it is essential to separate the displayed closed-form corollary from the recomputed Cartesian-product bound (`verification/verify_bounds.py` verifies all `2,017` even `n in [64, 4096]` with zero violations):

| Comparison across `2,017` even `n in [64, 4096]` | Strictly Improved | Tied | Weaker |
|---|---:|---:|---:|
| Displayed corollary (`n/2 + floor(log_2 n) - 3`) vs KMS (2014) **Corollary 4** | **2,017** (all by `-2`) | 0 | 0 |
| Displayed corollary (`n/2 + floor(log_2 n) - 3`) vs KMS (2014) **Theorem 3** | **123** | 282 | 1,612 |
| Recomputed product bound (new `2 <= n <= 66` frontier) vs KMS (2014) **Theorem 3** | **819** (`630` by `-1`, `189` by `-2`) | 1,198 | 0 |

Two concrete checkpoints illustrate the distinction:
- **At `n = 70`:** Both the displayed corollary and the recomputed product bound equal `38`, while Truszczynski's lower bound is `37`. The justified conclusion is **`37 <= sa(Q_70) <= 38`** (exact equality at `n = 70` is not proved).
- **At odd `n = 117`:** Recomputing the product bound via `Q_117 = Q_55 box Q_62` gives `sa(Q_117) <= sa(Q_55) + sa(Q_62) = 29 + 32 = 61`, improving the prior KMS (2014) product bound `64` by `3` (an odd-dimension improvement that does not follow from the even-only closed-form formula).

### 4.3 Asymptotic Context: Wu and Peng (December 2026)

Wu and Peng (*"The sharp logarithmic term in maximum star arboricity"*, Zenodo preprint deposited 27 Dec 2026, `DOI: 10.5281/zenodo.25697006`) state Theorem 1: if a graph `G` has maximum degree at most `D` and every pair of vertices has at most `D / (ln D)^7` common neighbors, then `sa(G) <= ceil(D/2) + (1/2) ln D + O(1)`. In `Q_n`, any two distinct vertices have at most `2` common neighbors, so `2 <= n / (ln n)^7` holds once `n` is around `6 x 10^9` or larger (`(1/2) ln n approx 0.347 log_2 n`). Thus their unrefereed bound is asymptotically stronger than `n/2 + floor(log_2 n) - 3` for sufficiently large `n` (around 6 billion+), whereas its `O(1)` constant is non-explicit and our explicit closed-form and recomputed product bounds govern practical finite dimensions.

---

## 5. Independent Verification, DRAT Lower-Bound Control, and Negative Controls

Running `python3 verification/run_all_checks.py` executes five self-contained verification stages:

1. **Dual Zero-Shared-Code Quotient Verification (`32/32` PASS):** Every canonical witness in `witnesses/q{n}_k{k}.json` (`19` odd + `13` even, `37,952` coordinate-labelled quotient edges) passes both `verification/verify_sa_hypercube.py` (strict integer-type and duplicate-key parsing, full-rank span over `F_2^m`, local coordinate-degree test `D(a, c) = {r}` or `D(b, c) = {r}`, and BFS star-forest check) and the independently compiled C++20 checker `verification/verify_sa_independent.cpp`. All 13 even witnesses are further confirmed to match exact deletion of coordinate `n` from the `Q_{n+1}` witness.
2. **Explicit Full-Hypercube Materializations (`4/4` PASS):** Full graph expansion (without relying on the quotient criterion) confirms exact star-forest partitions on:
   - `Q_5` (`k = 4`): `32` vertices, `80` edges (`16, 20, 24, 20` per color),
   - `Q_6` (`k = 4`, `2K_4` multigraph lift): `64` vertices, `192` edges (`48, 48, 48, 48` per color),
   - `Q_9` (`k = 6`): `512` vertices, `2,304` edges (`384` per color),
   - `Q_11` (`k = 7`, flagship record): `2,048` vertices, `11,264` edges (`1664, 1536, 1664, 1664, 1664, 1536, 1536` per color).
3. **Bounds & Induction Checks (`PASS`):** `verification/verify_bounds.py` verifies `sa(Q_1) = 1` separately, all 32 exact lower-bound matches, zero violations of the induction step across all `2,017` even `n in [64, 4096]`, exact KMS Theorem 3 counts (`123` formula wins, `819` recomputed product wins), `37 <= sa(Q_70) <= 38`, and `Q_117: 64 -> 61`.
4. **Archived `Q_4` (`k = 3`) UNSAT DRAT Refutation Control (`PASS`):** The direct SAT encoding of `Q_4` at `k = 3` (`144` variables, `609` clauses, proving `sa(Q_4) >= 4` independently of Lemma 2) is archived in `certificates/q4_k3.cnf` and `certificates/q4_k3.drat`, certified `s VERIFIED` by `drat-trim` (`546` core clauses, `9,579` core lemmas, `186,428` resolution steps, `0` RAT lemmas; log in `certificates/q4_k3_drat_trim.log`), and independently replayed by pure-Python RUP verification in `verification/verify_drat_rup.py` (`14,267` additions verified, empty clause at line `25,240`).
5. **Hostile Negative Controls (`18/18` REJECTED):** Missing edge, extra duplicate edge, same-length duplicate replacement, wrong endpoint XOR, forged generator field, zero generator, out-of-range color, boolean endpoint, unused color class, forced monochromatic `P_4`, forced monochromatic `C_4`, same-color parallel edges in a multigraph lift, deficient rank/span, negative coordinate, self-loop, truncated generator list, swapped coordinate mismatch, and a corrupted DRAT proof are all strictly rejected.

---

## 6. Dead-End Notes and Honest Search-Limit Disclosures

All 46 calibration, dead-end, and record entries are logged in [data/dead_end_ledger.csv](../data/dead_end_ledger.csv). Notable empirical observations include:
- Exhaustive SAT tests across 1,190 shift/orientation remainder graphs `R_M` on `(2K_M) box H_5` and 4-regular circulants `C_M(a, b)` (`M in {4, 8, 16}`) confirmed the Truszczynski Lemma 2 divisibility obstruction (`3` does not divide `2^{k-1}`) for direct 3-galaxy remainders.
- On `m = 6`, contiguous omitted generator subsets such as `{1..14}` for `Q_49` produced local-search stalls (`1563/1568`), whereas balanced generator subsets `S subseteq F_2^6 \ {0}` converged rapidly (`9.25s`). Note that timeout and local-search stall observations are empirical search records, not proofs of structural impossibility.
- **Open problem:** Proving Conjecture 1 for *all* `n >= 2` (eliminating the logarithmic overhead altogether) remains open.

### Search-Limit Disclosures

As detailed in [data/sources.md](../data/sources.md), literature searches through 30 December 2026 covered arXiv, zbMATH, Crossref, DataCite, HAL, Zenodo, GitHub, and OEIS, and located no prior resolution of `sa(Q_11)` or the other 31 open dimensions in `19 <= n <= 59`. However, Google Scholar returned HTTP 429 with a CAPTCHA (not bypassed), DBLP presented an anti-bot challenge (not bypassed), OpenAlex and Semantic Scholar hit query/rate limits (incomplete citation-graph coverage), and MathSciNet was not queried. Accordingly, priority is stated accurately as **none located in the literature searches listed** relative to the Karisani, Mahmoodian, and Sobhani (2014) baseline.

---

## References

1. J. Akiyama and M. Kano, *Path factors of a graph*, in *Graphs and Applications* (Boulder, Colo., 1982), Wiley-Intersci. Publ., pp. 1-21, Wiley, New York, 1985.
2. N. Alon, C. McDiarmid, and B. Reed, *Star arboricity*, Combinatorica **12**(4), 375-380 (1992).
3. M. Fellows, M. Hoover, and F. Harary, *On the galactic number of a hypercube*, Math. Comput. Modelling **11**, 212-215 (1988).
4. G. Fertin, E. Godard, and A. Raspaud, *Acyclic and k-distance coloring of the grid*, Information Processing Letters **87**(1), 51-58 (2003).
5. S. L. Hakimi, J. Mitchem, and E. Schmeichel, *Star arboricity of graphs*, Discrete Mathematics **149**(1-3), 93-98 (1996); `DOI: 10.1016/0012-365X(94)00313-8`.
6. N. Karisani, E. S. Mahmoodian, and N. K. Sobhani, *On the star arboricity of hypercubes*, Australasian Journal of Combinatorics **59**(2), 282-292 (2014); `arXiv:1312.5698v2`.
7. Kirtisoglu, *Acyclic chromatic number of hypercubes*, `arXiv:2612.31272` (18 Dec 2026).
8. W. Lyle, *Hypercube Acyclic Chromatic Records*, Zenodo dataset (2026), `DOI: 10.5281/zenodo.25780300`; `https://github.com/waydelyle/hypercube-acyclic-chromatic-records`.
9. M. Truszczynski, *Decomposing graphs into forests of stars*, Congressus Numerantium **54**, 73-86 (1986).
10. Wu and Peng, *The sharp logarithmic term in maximum star arboricity*, Zenodo preprint (27 Dec 2026), `DOI: 10.5281/zenodo.25697006`; `https://github.com/zxcipo753/sharp-leading-constant-star-arboricity`.
