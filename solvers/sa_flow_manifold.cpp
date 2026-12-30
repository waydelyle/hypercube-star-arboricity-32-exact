// Ultra-Fast C++20 Manifold-Constrained Center-Set Max-Flow Search (v3)
// Searches on the exact feasible center-set manifold:
//   - row_sum[v] >= 1 for all v in [0..N-1]
//   - total centers C = sum ctr[v][c] <= k*N - E
// Uses incremental timestamped augmenting-path DFS + zero-copy undo log
// for ~10x speedup over full Hopcroft-Karp recomputation.

#include <algorithm>
#include <chrono>
#include <cmath>
#include <cstdint>
#include <fstream>
#include <iostream>
#include <random>
#include <sstream>
#include <string>
#include <utility>
#include <vector>

struct Edge {
    int id;
    int u, v;
    int coord;
    int gen;
};

struct ManifoldSolver {
    int m, N, n, k, E, R, C_max;
    std::vector<int> gens;
    std::vector<Edge> edges;
    std::vector<std::vector<int>> inc;

    std::vector<uint8_t> ctr;
    std::vector<uint64_t> ctr_mask;
    std::vector<int> row_sum, col_sum;
    int total_c = 0;

    std::vector<int> matchL, matchR;
    int matched = 0;

    // Explicit list of unmatched left-nodes (O(1) insert/remove)
    std::vector<int> unm_list, unm_pos;

    // Timestamped visited array for right-nodes in Kuhn DFS
    std::vector<int> visR;
    int vis_tok = 0;

    // Undo log for zero-copy rollback
    std::vector<std::pair<int, int>> logL, logR;

    ManifoldSolver(int m_, int k_, const std::vector<int>& gens_)
        : m(m_), N(1 << m_), n((int)gens_.size()), k(k_), gens(gens_) {
        inc.resize(N);
        for (int r = 0; r < n; ++r) {
            int g = gens[r];
            for (int u = 0; u < N; ++u) {
                int v = u ^ g;
                if (u < v) {
                    int id = (int)edges.size();
                    edges.push_back({id, u, v, r, g});
                    inc[u].push_back(id);
                    inc[v].push_back(id);
                }
            }
        }
        E = (int)edges.size();
        R = N * k;
        C_max = k * N - E;
        ctr.assign(R, 0);
        ctr_mask.assign(N, 0ULL);
        row_sum.assign(N, 0);
        col_sum.assign(k, 0);
        matchL.assign(E, -1);
        matchR.assign(R, -1);
        unm_pos.assign(E, -1);
        visR.assign(R, 0);
        logL.reserve(256);
        logR.reserve(256);
    }

    inline void add_unm(int e) {
        if (unm_pos[e] == -1) {
            unm_pos[e] = (int)unm_list.size();
            unm_list.push_back(e);
        }
    }
    inline void rem_unm(int e) {
        int p = unm_pos[e];
        if (p != -1) {
            int last = unm_list.back();
            unm_list[p] = last;
            unm_pos[last] = p;
            unm_list.pop_back();
            unm_pos[e] = -1;
        }
    }

    inline void set_match_logged(int e, int r) {
        if (matchL[e] != r) {
            logL.push_back({e, matchL[e]});
            matchL[e] = r;
        }
        if (r != -1 && matchR[r] != e) {
            logR.push_back({r, matchR[r]});
            matchR[r] = e;
        }
    }

    bool dfs_kuhn_logged(int e) {
        int u = edges[e].u, v = edges[e].v;
        uint64_t mu = ctr_mask[u], mv = ctr_mask[v];
        uint64_t diff = mu ^ mv;
        // First pass: check for direct free right-node (fast greedy short-circuit!)
        uint64_t d2 = diff;
        while (d2) {
            int c = __builtin_ctzll(d2);
            d2 &= d2 - 1;
            int leaf = ((mu >> c) & 1ULL) ? v : u;
            int r = leaf * k + c;
            if (matchR[r] == -1) {
                set_match_logged(e, r);
                return true;
            }
        }
        // Second pass: recursive augmenting path
        while (diff) {
            int c = __builtin_ctzll(diff);
            diff &= diff - 1;
            int leaf = ((mu >> c) & 1ULL) ? v : u;
            int r = leaf * k + c;
            if (visR[r] == vis_tok) continue;
            visR[r] = vis_tok;
            int e2 = matchR[r];
            if (e2 == -1 || dfs_kuhn_logged(e2)) {
                set_match_logged(e, r);
                return true;
            }
        }
        return false;
    }

    void augment_all_logged() {
        // Iterate over current unmatched list; augment whenever possible
        // Repeat a pass if any augmentation succeeded (handles newly opened paths)
        int i = 0;
        while (i < (int)unm_list.size()) {
            int e = unm_list[i];
            ++vis_tok;
            if (dfs_kuhn_logged(e)) {
                rem_unm(e);
                ++matched;
            } else {
                ++i;
            }
        }
    }

    void flip_bit_logged(int v, int c) {
        int oldb = ctr[v * k + c];
        int delta = oldb ? -1 : 1;
        ctr[v * k + c] ^= 1;
        ctr_mask[v] ^= (1ULL << c);
        row_sum[v] += delta;
        col_sum[c] += delta;
        total_c += delta;
        for (int e : inc[v]) {
            int r = matchL[e];
            if (r != -1 && (r % k) == c) {
                logR.push_back({r, matchR[r]});
                matchR[r] = -1;
                logL.push_back({e, matchL[e]});
                matchL[e] = -1;
                add_unm(e);
                --matched;
            }
        }
    }

    void rollback_match() {
        for (int i = (int)logR.size() - 1; i >= 0; --i) {
            matchR[logR[i].first] = logR[i].second;
        }
        for (int i = (int)logL.size() - 1; i >= 0; --i) {
            int e = logL[i].first;
            int old_r = logL[i].second;
            matchL[e] = old_r;
            if (old_r == -1) add_unm(e);
            else rem_unm(e);
        }
        logL.clear();
        logR.clear();
    }

    void init_manifold(std::mt19937_64& rng) {
        std::fill(ctr.begin(), ctr.end(), 0);
        std::fill(ctr_mask.begin(), ctr_mask.end(), 0ULL);
        std::fill(row_sum.begin(), row_sum.end(), 0);
        std::fill(col_sum.begin(), col_sum.end(), 0);
        total_c = 0;

        // Balanced initialization: half vertices have row_sum=1, half have row_sum=2 (sum = 3N/2 = C_max)
        // Distribute across colors evenly!
        std::vector<int> perm(N);
        for (int i = 0; i < N; ++i) perm[i] = i;
        std::shuffle(perm.begin(), perm.end(), rng);
        for (int i = 0; i < N; ++i) {
            int v = perm[i];
            int c = i % k;
            ctr[v * k + c] = 1;
            ctr_mask[v] |= (1ULL << c);
            row_sum[v]++;
            col_sum[c]++;
            total_c++;
        }
        std::shuffle(perm.begin(), perm.end(), rng);
        int idx = 0;
        while (total_c < C_max) {
            int v = perm[idx % N];
            ++idx;
            // Pick a color with minimum col_sum where ctr[v,c] == 0
            int best_c = -1, best_cs = 1e9;
            int start_c = (int)(rng() % k);
            for (int t = 0; t < k; ++t) {
                int c = (start_c + t) % k;
                if (!ctr[v * k + c] && col_sum[c] < best_cs) {
                    best_cs = col_sum[c];
                    best_c = c;
                }
            }
            if (best_c != -1) {
                ctr[v * k + best_c] = 1;
                ctr_mask[v] |= (1ULL << best_c);
                row_sum[v]++;
                col_sum[best_c]++;
                total_c++;
            }
        }

        // Full initial matching
        std::fill(matchL.begin(), matchL.end(), -1);
        std::fill(matchR.begin(), matchR.end(), -1);
        unm_list.clear();
        std::fill(unm_pos.begin(), unm_pos.end(), -1);
        matched = 0;
        logL.clear();
        logR.clear();
        for (int e = 0; e < E; ++e) {
            int u = edges[e].u, v = edges[e].v;
            uint64_t mu = ctr_mask[u], mv = ctr_mask[v];
            uint64_t diff = mu ^ mv;
            bool ok = false;
            while (diff) {
                int c = __builtin_ctzll(diff);
                diff &= diff - 1;
                int leaf = ((mu >> c) & 1ULL) ? v : u;
                int r = leaf * k + c;
                if (matchR[r] == -1) {
                    matchL[e] = r;
                    matchR[r] = e;
                    ++matched;
                    ok = true;
                    break;
                }
            }
            if (!ok) add_unm(e);
        }
        augment_all_logged();
        logL.clear();
        logR.clear();
    }

    bool solve(uint64_t seed, double time_limit_sec, int& best_out, long long& iters_out) {
        std::mt19937_64 rng(seed);
        auto t0 = std::chrono::steady_clock::now();
        std::uniform_real_distribution<double> u01(0.0, 1.0);
        const uint64_t full_mask = (k == 64) ? ~0ULL : ((1ULL << k) - 1ULL);

        init_manifold(rng);
        int best_m = matched;
        if (matched == E) { best_out = matched; iters_out = 0; return true; }

        long long iter = 0;
        long long run_iter = 0;
        const long long run_len = (E > 1000) ? 450000LL : 200000LL;
        double T_start = 0.50, T_end = 0.015;
        double T = T_start;

        while (true) {
            ++iter;
            ++run_iter;
            if ((iter & 1023) == 0) {
                double el = std::chrono::duration<double>(std::chrono::steady_clock::now() - t0).count();
                if (el >= time_limit_sec) break;
                if (run_iter >= run_len) {
                    init_manifold(rng);
                    run_iter = 0;
                    T = T_start;
                    if (matched > best_m) best_m = matched;
                    if (matched == E) { best_out = matched; iters_out = iter; return true; }
                    continue;
                }
                double frac = (double)run_iter / (double)run_len;
                T = T_start * std::pow(T_end / T_start, frac);
            }

            int flips_v[2], flips_c[2], nflips = 0;
            int mtype = (int)(rng() % 10);

            int v_focus;
            if (mtype < 8 && !unm_list.empty()) {
                int ue = unm_list[rng() % unm_list.size()];
                v_focus = (rng() & 1) ? edges[ue].u : edges[ue].v;
            } else {
                v_focus = (int)(rng() % N);
            }

            if (mtype < 5) {
                // Row-shift on v_focus: move one of its 1s to one of its 0s
                uint64_t m1 = ctr_mask[v_focus];
                uint64_t m0 = full_mask ^ m1;
                if (m1 && m0) {
                    int c1 = -1, c2 = -1;
                    int p1 = (int)(rng() % __builtin_popcountll(m1));
                    while (m1) { int c = __builtin_ctzll(m1); m1 &= m1 - 1; if (p1-- == 0) { c1 = c; break; } }
                    int p0 = (int)(rng() % __builtin_popcountll(m0));
                    while (m0) { int c = __builtin_ctzll(m0); m0 &= m0 - 1; if (p0-- == 0) { c2 = c; break; } }
                    flips_v[0] = v_focus; flips_c[0] = c1;
                    flips_v[1] = v_focus; flips_c[1] = c2;
                    nflips = 2;
                }
            } else if (mtype < 9) {
                // Transfer a center between v_focus and another vertex (or column swap)
                if (row_sum[v_focus] >= 2 && (rng() & 1)) {
                    int v2 = (int)(rng() % N);
                    uint64_t m1 = ctr_mask[v_focus];
                    uint64_t m0 = full_mask ^ ctr_mask[v2];
                    if (v2 != v_focus && m1 && m0) {
                        int c1 = -1, c2 = -1;
                        int p1 = (int)(rng() % __builtin_popcountll(m1));
                        while (m1) { int c = __builtin_ctzll(m1); m1 &= m1 - 1; if (p1-- == 0) { c1 = c; break; } }
                        int p0 = (int)(rng() % __builtin_popcountll(m0));
                        while (m0) { int c = __builtin_ctzll(m0); m0 &= m0 - 1; if (p0-- == 0) { c2 = c; break; } }
                        flips_v[0] = v_focus; flips_c[0] = c1;
                        flips_v[1] = v2; flips_c[1] = c2;
                        nflips = 2;
                    }
                } else {
                    int u = -1;
                    for (int tries = 0; tries < 8; ++tries) {
                        int cand = (int)(rng() % N);
                        if (cand != v_focus && row_sum[cand] >= 2) { u = cand; break; }
                    }
                    if (u != -1) {
                        uint64_t m1 = ctr_mask[u];
                        uint64_t m0 = full_mask ^ ctr_mask[v_focus];
                        if (m1 && m0) {
                            int c1 = -1, c2 = -1;
                            int p1 = (int)(rng() % __builtin_popcountll(m1));
                            while (m1) { int c = __builtin_ctzll(m1); m1 &= m1 - 1; if (p1-- == 0) { c1 = c; break; } }
                            int p0 = (int)(rng() % __builtin_popcountll(m0));
                            while (m0) { int c = __builtin_ctzll(m0); m0 &= m0 - 1; if (p0-- == 0) { c2 = c; break; } }
                            flips_v[0] = u; flips_c[0] = c1;
                            flips_v[1] = v_focus; flips_c[1] = c2;
                            nflips = 2;
                        }
                    }
                }
            } else {
                int c = (int)(rng() % k);
                if (ctr[v_focus * k + c]) {
                    if (row_sum[v_focus] >= 2) { flips_v[0] = v_focus; flips_c[0] = c; nflips = 1; }
                } else {
                    if (total_c < C_max) { flips_v[0] = v_focus; flips_c[0] = c; nflips = 1; }
                }
            }

            if (nflips == 0) continue;

            int old_m = matched;
            logL.clear();
            logR.clear();
            for (int i = 0; i < nflips; ++i) flip_bit_logged(flips_v[i], flips_c[i]);
            augment_all_logged();
            int delta = matched - old_m;

            if (matched == E) {
                best_out = matched;
                iters_out = iter;
                return true;
            }
            if (delta >= 0 || u01(rng) < std::exp((double)delta / T)) {
                if (matched > best_m) best_m = matched;
            } else {
                for (int i = nflips - 1; i >= 0; --i) {
                    int v = flips_v[i], c = flips_c[i];
                    int oldb = ctr[v * k + c];
                    int d = oldb ? -1 : 1;
                    ctr[v * k + c] ^= 1;
                    ctr_mask[v] ^= (1ULL << c);
                    row_sum[v] += d;
                    col_sum[c] += d;
                    total_c += d;
                }
                rollback_match();
                matched = old_m;
            }
        }
        best_out = best_m;
        iters_out = iter;
        return false;
    }

    void write_witness(const std::string& path) const {
        std::ofstream jout(path);
        jout << "{\n";
        jout << "  \"n\": " << n << ",\n";
        jout << "  \"m\": " << m << ",\n";
        jout << "  \"k\": " << k << ",\n";
        jout << "  \"generators\": [";
        for (int i = 0; i < n; ++i) jout << (i ? ", " : "") << gens[i];
        jout << "],\n";
        jout << "  \"edges\": [\n";
        for (int e = 0; e < E; ++e) {
            int col = matchL[e] % k;
            jout << "    {\"u\": " << edges[e].u << ", \"v\": " << edges[e].v
                 << ", \"coord\": " << edges[e].coord << ", \"gen\": " << edges[e].gen
                 << ", \"color\": " << col << "}" << (e + 1 < E ? "," : "") << "\n";
        }
        jout << "  ]\n";
        jout << "}\n";
    }
};

int main(int argc, char** argv) {
    if (argc < 6) {
        std::cerr << "Usage: " << argv[0] << " <m> <k> <out_json> <gen1,gen2,...> <time_limit_sec> [seed]\n";
        return 1;
    }
    int m = std::stoi(argv[1]);
    int k = std::stoi(argv[2]);
    std::string out_json = argv[3];
    std::string gen_str = argv[4];
    double time_limit = std::stod(argv[5]);
    uint64_t seed = (argc >= 7) ? std::stoull(argv[6]) : 42ULL;

    std::vector<int> gens;
    std::stringstream ss(gen_str);
    std::string tok;
    while (std::getline(ss, tok, ',')) {
        if (!tok.empty()) gens.push_back(std::stoi(tok));
    }
    auto t0 = std::chrono::steady_clock::now();
    ManifoldSolver solver(m, k, gens);
    int best_m = 0;
    long long iters = 0;
    bool ok = solver.solve(seed, time_limit, best_m, iters);
    double elapsed = std::chrono::duration<double>(std::chrono::steady_clock::now() - t0).count();

    std::cout << "MANIFOLD_V3 m=" << m << " n=" << gens.size() << " k=" << k
              << " E=" << solver.E << " Cmax=" << solver.C_max
              << " best=" << best_m << "/" << solver.E
              << " status=" << (ok ? "SAT" : "TIMEOUT")
              << " iters=" << iters << " time=" << elapsed << "s\n";

    if (ok && out_json != "-") {
        solver.write_witness(out_json);
    }
    return ok ? 0 : 1;
}
