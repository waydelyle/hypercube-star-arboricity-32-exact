// Second, completely independent zero-shared-code standalone C++20 verifier
// for Star Arboricity witnesses of Hypercubes Q_n via Cayley quotient Cay(F_2^m, S).
//
// Performs from-scratch:
//   1. JSON parse of (n, m, k, generators, edges)
//   2. Exact multiset verification of E(Cay(F_2^m, S))
//   3. Exact simple-star-forest check for every color class c in 0..k-1:
//      - no self-loops
//      - no parallel edges within the same color
//      - no edge connecting two vertices of degree >= 2
//      - BFS connected-component check confirming every component is a tree (|E_C| == |V_C|-1)
//        with at most one vertex of degree >= 2
//   4. For n <= 14: explicit full Q_n expansion (2^n vertices, n*2^{n-1} edges)
//      verifying exact partition of E(Q_n) into k disjoint simple star forests.

#include <algorithm>
#include <cassert>
#include <fstream>
#include <iostream>
#include <queue>
#include <set>
#include <sstream>
#include <string>
#include <tuple>
#include <utility>
#include <vector>

struct EdgeRec {
    int u, v, coord, gen, color;
};

static bool check_simple_star_forest(int V, const std::vector<std::pair<int,int>>& elist, std::string& err) {
    std::vector<std::vector<int>> adj(V);
    std::set<std::pair<int,int>> seen;
    for (auto [u, v] : elist) {
        if (u < 0 || u >= V || v < 0 || v >= V) { err = "vertex out of range"; return false; }
        if (u == v) { err = "self-loop"; return false; }
        int a = std::min(u, v), b = std::max(u, v);
        if (!seen.insert({a, b}).second) { err = "parallel edge inside single star forest"; return false; }
        adj[u].push_back(v);
        adj[v].push_back(u);
    }
    // Check 1: No edge has both endpoints of degree >= 2
    for (auto [u, v] : elist) {
        if (adj[u].size() >= 2 && adj[v].size() >= 2) {
            err = "non-star edge between two vertices of degree >= 2";
            return false;
        }
    }
    // Check 2: Explicit BFS per component checking |E_c| = |V_c|-1 and <= 1 center
    std::vector<char> vis(V, 0);
    for (int s = 0; s < V; ++s) {
        if (vis[s] || adj[s].empty()) continue;
        std::queue<int> q;
        q.push(s);
        vis[s] = 1;
        int vcnt = 0, degsum = 0, centers = 0;
        while (!q.empty()) {
            int u = q.front(); q.pop();
            ++vcnt;
            degsum += (int)adj[u].size();
            if (adj[u].size() >= 2) ++centers;
            for (int w : adj[u]) {
                if (!vis[w]) { vis[w] = 1; q.push(w); }
            }
        }
        int ecnt = degsum / 2;
        if (ecnt != vcnt - 1) { err = "cycle detected in component"; return false; }
        if (centers > 1) { err = "component has >1 vertex of degree >= 2"; return false; }
    }
    return true;
}

// Minimal strict parser for our witness JSON schema
static bool parse_witness(const std::string& path, int& n, int& m, int& k,
                          std::vector<int>& gens, std::vector<EdgeRec>& edges) {
    std::ifstream fin(path);
    if (!fin) return false;
    std::string s((std::istreambuf_iterator<char>(fin)), std::istreambuf_iterator<char>());
    auto get_int = [&](const std::string& key, size_t pos = 0) -> int {
        size_t p = s.find("\"" + key + "\"", pos);
        if (p == std::string::npos) return -1;
        p = s.find(':', p);
        return std::stoi(s.substr(p + 1));
    };
    n = get_int("n");
    m = get_int("m");
    k = get_int("k");
    size_t gp = s.find("\"generators\"");
    size_t lb = s.find('[', gp), rb = s.find(']', lb);
    {
        std::string arr = s.substr(lb + 1, rb - lb - 1);
        std::stringstream ss(arr);
        std::string tok;
        while (std::getline(ss, tok, ',')) {
            if (tok.find_first_of("0123456789") != std::string::npos)
                gens.push_back(std::stoi(tok));
        }
    }
    size_t ep = s.find("\"edges\"");
    size_t cur = s.find('{', ep);
    while (cur != std::string::npos) {
        size_t endb = s.find('}', cur);
        if (endb == std::string::npos) break;
        std::string obj = s.substr(cur, endb - cur + 1);
        auto gi = [&](const std::string& key) {
            size_t p = obj.find("\"" + key + "\"");
            p = obj.find(':', p);
            return std::stoi(obj.substr(p + 1));
        };
        edges.push_back({gi("u"), gi("v"), gi("coord"), gi("gen"), gi("color")});
        cur = s.find('{', endb);
    }
    return true;
}

int main(int argc, char** argv) {
    if (argc < 2) {
        std::cerr << "Usage: " << argv[0] << " <witness.json> [--no-full]\n";
        return 2;
    }
    bool do_full = !(argc >= 3 && std::string(argv[2]) == "--no-full");
    int n = 0, m = 0, k = 0;
    std::vector<int> gens;
    std::vector<EdgeRec> edges;
    if (!parse_witness(argv[1], n, m, k, gens, edges)) {
        std::cerr << "[FAIL] Could not open/parse " << argv[1] << "\n";
        return 1;
    }
    int N = 1 << m;
    if ((int)gens.size() != n) {
        std::cerr << "[FAIL] Generator count mismatch\n";
        return 1;
    }
    for (int g : gens) {
        if (g <= 0 || g >= N) { std::cerr << "[FAIL] Invalid generator\n"; return 1; }
    }

    std::set<std::tuple<int,int,int>> expected, seen;
    for (int r = 0; r < n; ++r) {
        for (int a = 0; a < N; ++a) {
            int b = a ^ gens[r];
            if (a < b) expected.insert({a, b, r});
        }
    }
    std::vector<std::vector<std::pair<int,int>>> col_edges(k);
    std::vector<int> lift_col(N * n, -1);

    for (const auto& e : edges) {
        if (e.coord < 0 || e.coord >= n || e.color < 0 || e.color >= k) {
            std::cerr << "[FAIL] coord/color out of range\n"; return 1;
        }
        if ((e.u ^ e.v) != gens[e.coord]) {
            std::cerr << "[FAIL] XOR mismatch on edge\n"; return 1;
        }
        int a = std::min(e.u, e.v), b = std::max(e.u, e.v);
        if (!seen.insert({a, b, e.coord}).second) {
            std::cerr << "[FAIL] Duplicate edge\n"; return 1;
        }
        col_edges[e.color].push_back({a, b});
        lift_col[a * n + e.coord] = e.color;
        lift_col[b * n + e.coord] = e.color;
    }
    if (seen != expected) {
        std::cerr << "[FAIL] Edge set mismatch: seen=" << seen.size() << " expected=" << expected.size() << "\n";
        return 1;
    }
    for (int c = 0; c < k; ++c) {
        std::string err;
        if (!check_simple_star_forest(N, col_edges[c], err)) {
            std::cerr << "[FAIL] Quotient color " << c << ": " << err << "\n";
            return 1;
        }
    }

    if (do_full && n <= 14) {
        int Vq = 1 << n;
        std::vector<int> phi(Vq, 0);
        for (int x = 1; x < Vq; ++x) {
            int lsb = x & -x;
            int bit = __builtin_ctz(lsb);
            phi[x] = phi[x ^ lsb] ^ gens[bit];
        }
        std::vector<std::vector<std::pair<int,int>>> qcols(k);
        long long total_e = 0;
        for (int x = 0; x < Vq; ++x) {
            int px = phi[x];
            for (int r = 0; r < n; ++r) {
                int y = x ^ (1 << r);
                if (x < y) {
                    if ((px ^ phi[y]) != gens[r]) { std::cerr << "[FAIL] phi homomorphism broken\n"; return 1; }
                    int c = lift_col[px * n + r];
                    if (c < 0 || c >= k) { std::cerr << "[FAIL] missing lift color\n"; return 1; }
                    qcols[c].push_back({x, y});
                    ++total_e;
                }
            }
        }
        if (total_e != (long long)n * (1LL << (n - 1))) {
            std::cerr << "[FAIL] Q_n edge count mismatch\n"; return 1;
        }
        for (int c = 0; c < k; ++c) {
            std::string err;
            if (!check_simple_star_forest(Vq, qcols[c], err)) {
                std::cerr << "[FAIL] Full Q_" << n << " color " << c << ": " << err << "\n";
                return 1;
            }
        }
        std::cout << "[C++20 VERIFIED] Q_" << n << " FULL (|V|=" << Vq << ", |E|=" << total_e
                  << ") & Quotient Cay(F_2^" << m << ",S) (|V|=" << N << ", |E|=" << edges.size()
                  << ") cleanly partitioned into k=" << k << " simple star forests.\n";
    } else {
        std::cout << "[C++20 VERIFIED] Q_" << n << " Quotient Cay(F_2^" << m << ",S) (|V|=" << N
                  << ", |E|=" << edges.size() << ") cleanly partitioned into k=" << k << " simple star forests.\n";
    }
    return 0;
}
