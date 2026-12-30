# Literature Sources, Prior-Art Lineage, and Search-Limit Disclosures

## 1. Core Benchmark and Earlier Exact Families

1. **J. Akiyama and M. Kano (1982/1985)**, *"Path factors of a graph"*, in *Graphs and Applications* (Boulder, Colo., 1982), Wiley-Intersci. Publ., pp. 1-21, Wiley, New York, 1985.
   - Introduced star arboricity (under the name star decomposition index) and established `sa(K_n) = ceil(n/2) + 1` for `n >= 4` (Theorem A in KMS 2014).
2. **M. Truszczynski (1986)**, *"Decomposing graphs into forests of stars"*, *Congressus Numerantium* **54**, 73-86 (1986).
   - Established the regular-graph lower bound `sa(G) >= ceil(n/2) + 1` for `n >= 2` (Theorem B), the divisibility obstruction for even `n` requiring `(n/2 + 1) | |V(G)|` (Lemma 2), and the exact hypercube family `sa(Q_{2^k - 2}) = 2^{k-1}` for `k >= 2` (Theorem C), together with `sa(Q_{2^k - 1}) = 2^{k-1} + 1` and `sa(Q_n) <= floor(n/2) + floor(log_2 n)` (Theorem D).
3. **M. Fellows, M. Hoover, and F. Harary (1988)**, *"On the galactic number of a hypercube"*, *Math. Comput. Modelling* **11**, 212-215 (1988).
   - Introduced the term galactic number `gal(G)`, proved Cartesian-product subadditivity `sa(G box H) <= sa(G) + sa(H)` (Lemma 1 in KMS 2014), and established `sa(Q_{2^k - 1}) = 2^{k-1} + 1` (Corollary 2 in KMS 2014).
4. **N. Alon, C. McDiarmid, and B. Reed (1992)**, *"Star arboricity"*, *Combinatorica* **12**(4), 375-380 (1992).
   - General upper bound `sa(G) <= arb(G) + O(log_2 Delta(G))` and extremal examples.
5. **N. Karisani, E. S. Mahmoodian, and N. K. Sobhani (2014)**, *"On the star arboricity of hypercubes"*, *Australasian Journal of Combinatorics* **59**(2), 282-292 (2014); `arXiv:1312.5698v2` (`https://ajc.maths.uq.edu.au/pdf/59/ajc_v59_p282.pdf`).
   - Primary benchmark reference (both journal PDF and arXiv v2 verified directly).
   - **Conjecture 1** (p. 285): For `n != 2^a - 2`, `sa(Q_n) = floor(n/2) + 2`, and for `n = 2^a - 2` (`a >= 2`), `sa(Q_{2^a - 2}) = 2^{a-1}`. As shown in Table 2 (p. 289), `sa(Q_1) = 1` is an exception to the `floor(n/2) + 2` formula; accordingly, Conjecture 1 is stated cleanly for `n >= 2` with `sa(Q_1) = 1` recorded separately.
   - **Theorem 1** (p. 285): If Conjecture 1 holds for an odd integer `n`, then it holds for `n - 1` and `n + 1`.
   - **Proposition 1, Theorem 2, Lemma 5** (pp. 285-289): Exact values for `n in {2^k - 4, 2^k - 3, 2^k, 2^k + 1, 2^k + 2, 2^k + 4, 2^i + 2^j - 4}` (`i >= j >= 2`), settling all `n <= 10` and explicitly naming `sa(Q_11)` (`7 <= sa(Q_11) <= 8`) as the smallest unknown case.
   - **Theorem 3** (p. 289): For even `n = sum_{j=1}^l (2^{i_j} - 2) + r` with `r in R = {2^k + 2, 2^s + 2^t - 4}` (`s >= t >= 2`) and minimal `l`, `sa(Q_n) <= n/2 + l + 2` (and `n/2 + 1` for `2^a - 2`).
   - **Corollary 3** (p. 290): `sa(Q_n) <= ceil(n/2) + l + 2` for `n >= 1`, where `l` is from Theorem 3 for `n` or `n - 1`.
   - **Corollary 4** (p. 290; `arXiv:1312.5698v2`, p. 9): `sa(Q_n) <= ceil(n/2) + floor(log_2 n) - 1` for `n >= 5`.
   - **Theorem 4** (p. 291): Connection to square coloring, `chi(G^2) <= k => sa(G) <= ceil(k/2) + 1` (`k >= 4`).

## 2. Asymptotic Star Arboricity Preprint (December 2026)

6. **Wu and Peng (27 Dec 2026)**, *"The sharp logarithmic term in maximum star arboricity"*, Zenodo preprint (deposited 27 Dec 2026, dated 28 Dec 2026), `DOI: 10.5281/zenodo.25697006`, repository `https://github.com/zxcipo753/sharp-leading-constant-star-arboricity`.
   - States Theorem 1: if a graph has maximum degree at most `D` and any two vertices have at most `D / (ln D)^7` common neighbors, then `sa(G) <= ceil(D/2) + (1/2) ln D + O(1)`.
   - Because any two distinct vertices of `Q_n` share at most `2` common neighbors, the common-neighbor hypothesis holds for `Q_n` once `n` is roughly `6 x 10^9` or larger (`(1/2) ln n approx 0.347 log_2 n`).
   - Consequently, their unrefereed bound is asymptotically stronger than our explicit finite-range corollary `n/2 + floor(log_2 n) - 3` for sufficiently large `n` (around `6 billion+`). Its `O(1)` term is non-explicit and does not address `n <= 66` or practical finite dimensions where our explicit closed-form and recomputed product bounds apply.

## 3. Acyclic Chromatic Number Lineage (`sa(G) <= chi_a(G)`)

7. **S. L. Hakimi, J. Mitchem, and E. Schmeichel (1996)**, *"Star arboricity of graphs"*, *Discrete Mathematics* **149**(1-3), 93-98 (1996), `DOI: 10.1016/0012-365X(94)00313-8`.
   - Establishes the inequality `sa(G) <= chi_a(G)` relating star arboricity to the acyclic chromatic number (rooting each two-colored tree in an acyclic proper coloring and coloring each edge by the color of its parent endpoint produces a star-forest decomposition).
8. **G. Fertin, E. Godard, and A. Raspaud (2003)**, *"Acyclic and k-distance coloring of the grid"* / hypercube acyclic coloring conjecture (`chi_a(Q_d) = floor(d/2) + 2`), *Information Processing Letters* **87**(1), 51-58 (2003).
   - Via `sa(Q_d) <= chi_a(Q_d)`, establishing `chi_a(Q_d) = floor(d/2) + 2` for all `d` would imply the conjectured upper bounds for `sa(Q_d)`.
9. **Kirtisoglu (18 Dec 2026)**, `arXiv:2612.31272`.
   - Establishes exact acyclic chromatic numbers `chi_a(Q_d)` at `d = 2^{r+1} - 2`, dimensions where `sa(Q_d)` was already settled by Truszczynski (1986).
10. **W. Lyle (2026)**, *Hypercube Acyclic Chromatic Records*, `DOI: 10.5281/zenodo.25780300`, repository `https://github.com/waydelyle/hypercube-acyclic-chromatic-records`.
    - Reports acyclic chromatic upper bounds `chi_a(Q_11) <= 8`, `chi_a(Q_21) <= 14`, and `chi_a(Q_25) <= 16`. Through `sa(G) <= chi_a(G)`, those bounds imply `sa(Q_11) <= 8`, `sa(Q_21) <= 14`, and `sa(Q_25) <= 16`, all of which are strictly weaker than the exact star arboricity values `7`, `12`, and `14` established in this repository.

## 4. Literature Search Coverage and Honest Search-Limit Disclosures

The 32 exact values (`19` independent odd dimensions and `13` even corollaries) reported here are verified beyond the Karisani, Mahmoodian, and Sobhani (2014) product baseline, and **none located in the literature searches listed** resolves `sa(Q_11)` or the remaining 31 open dimensions in `19 <= n <= 59`.

### Databases and Archives Queried (through 30 December 2026)
- **arXiv** (`export.arxiv.org` API and direct PDF verification of `arXiv:1312.5698v2` and `arXiv:2612.31272`).
- **zbMATH** (44 hits for `"star arboricity"` plus reference lookup on KMS 2014; one citing item found, *"Star-forest decompositions of complete graphs"*, `https://zbmath.org/7990648`, full text not read).
- **Crossref, DataCite, HAL, Zenodo, GitHub, and OEIS** (queries for star arboricity / galactic number of hypercubes; no superseding exact table for `11 <= n <= 59` located).

### Search Limitations (Why Priority Is Stated as "None Located")
- **Google Scholar:** Returned HTTP 429 with a CAPTCHA challenge; not bypassed.
- **DBLP:** Blocked by an anti-bot challenge; not bypassed.
- **OpenAlex and Semantic Scholar:** OpenAlex daily query budget was exhausted and Semantic Scholar was rate-limited (citation endpoint returned an empty list; OpenCitations also returned an empty list), so citation-graph coverage is incomplete.
- **MathSciNet:** Not queried.
- **Historical papers (Truszczynski 1986; Fellows, Hoover, and Harary 1988; Hakimi, Mitchem, and Schmeichel 1996):** Full texts were not directly read; their theorem statements are cited via Karisani, Mahmoodian, and Sobhani (2014) and secondary references.
- **Community benchmark indexes:** Only landing pages and general web searches were checked; journals were not scanned issue by issue.

Because of these search limits, priority statements throughout this repository are explicitly framed as **none located in the literature searches listed** (relative to the reproducible Karisani-Mahmoodian-Sobhani 2014 baseline) rather than an exhaustive global proof of non-existence.
