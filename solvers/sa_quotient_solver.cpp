// Fast C++20 SAT encoder and driver for Star Arboricity of Cayley Quotients
// Cay(F_2^m, S) and direct Hypercubes Q_n.
// Uses an external CaDiCaL binary for SAT solving and optional DRAT proof output.

#include <algorithm>
#include <cassert>
#include <chrono>
#include <cstdio>
#include <cstdlib>
#include <fstream>
#include <iostream>
#include <sstream>
#include <string>
#include <sys/wait.h>
#include <unistd.h>
#include <vector>

struct Edge {
    int id;
    int u, v;
    int coord; // coordinate index in 0..n-1
    int gen;   // generator vector in F_2^m \ {0}
};

int main(int argc, char** argv) {
    if (argc < 6) {
        std::cerr << "Usage: " << argv[0]
                  << " <m> <k> <cadical_bin> <out_witness_json> <gen1,gen2,...> [drat_out] [timeout_sec] [cnf_out]\n";
        return 1;
    }
    int m = std::stoi(argv[1]);
    int k = std::stoi(argv[2]);
    std::string cadical_bin = argv[3];
    std::string out_json = argv[4];
    std::string gen_str = argv[5];
    std::string drat_out = (argc >= 7 && std::string(argv[6]) != "-") ? argv[6] : "";
    int timeout_sec = (argc >= 8) ? std::stoi(argv[7]) : 60;
    std::string cnf_out = (argc >= 9 && std::string(argv[8]) != "-") ? argv[8] : "";

    std::vector<int> gens;
    {
        std::stringstream ss(gen_str);
        std::string tok;
        while (std::getline(ss, tok, ',')) {
            if (!tok.empty()) gens.push_back(std::stoi(tok));
        }
    }
    int n = (int)gens.size();
    int N = 1 << m;
    for (int g : gens) {
        if (g <= 0 || g >= N) {
            std::cerr << "Invalid generator " << g << " for m=" << m << "\n";
            return 2;
        }
    }

    // Build multigraph edges: for each coord r, perfect matching {a, a ^ gens[r]}
    std::vector<Edge> edges;
    std::vector<std::vector<int>> inc(N);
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
    int E = (int)edges.size();

    // Variable numbering (1-indexed):
    // x(e, c) = 1 + e * k + c            for e in [0..E-1], c in [0..k-1]
    // ctr(v, c) = 1 + E * k + v * k + c  for v in [0..N-1], c in [0..k-1]
    auto var_x = [&](int e, int c) { return 1 + e * k + c; };
    auto var_ctr = [&](int v, int c) { return 1 + E * k + v * k + c; };
    int num_vars = E * k + N * k;

    std::vector<std::vector<int>> clauses;
    clauses.reserve(E * (1 + k * (k - 1) / 2 + 2 * k) + N * k * n * (n - 1) / 2);

    // 1. Every edge gets exactly one color
    for (int e = 0; e < E; ++e) {
        std::vector<int> cl;
        cl.reserve(k);
        for (int c = 0; c < k; ++c) cl.push_back(var_x(e, c));
        clauses.push_back(std::move(cl));
        for (int c1 = 0; c1 < k; ++c1) {
            for (int c2 = c1 + 1; c2 < k; ++c2) {
                clauses.push_back({-var_x(e, c1), -var_x(e, c2)});
            }
        }
    }

    // 2. Bipartite center-leaf constraint: if edge e=(u,v) has color c, then ctr(u,c) != ctr(v,c)
    for (int e = 0; e < E; ++e) {
        int u = edges[e].u, v = edges[e].v;
        for (int c = 0; c < k; ++c) {
            int xv = var_x(e, c);
            int cu = var_ctr(u, c);
            int cv = var_ctr(v, c);
            clauses.push_back({-xv, cu, cv});
            clauses.push_back({-xv, -cu, -cv});
        }
    }

    // 3. Leaf degree <= 1: if !ctr(v, c), at most one incident edge of v has color c.
    // This also forbids parallel edges in the same color because both parallel edges
    // are incident to the leaf endpoint.
    for (int v = 0; v < N; ++v) {
        const auto& iv = inc[v];
        int deg = (int)iv.size();
        for (int c = 0; c < k; ++c) {
            int cv = var_ctr(v, c);
            for (int i = 0; i < deg; ++i) {
                for (int j = i + 1; j < deg; ++j) {
                    clauses.push_back({cv, -var_x(iv[i], c), -var_x(iv[j], c)});
                }
            }
        }
    }

    // 4. Sound symmetry breaking: when n > k, vertex 0 cannot be a leaf in all k colors,
    // so by color permutation symmetry we may fix ctr(0, 0) = true.
    if (n > k) {
        clauses.push_back({var_ctr(0, 0)});
    }

    std::string tag = std::to_string(m) + "_" + std::to_string(n) + "_" + std::to_string(k) + "_" + std::to_string(getpid());
    const char* tmpdir_env = std::getenv("TMPDIR");
    std::string tmpdir = (tmpdir_env && tmpdir_env[0]) ? std::string(tmpdir_env) : std::string(".");
    if (!tmpdir.empty() && tmpdir.back() == '/') tmpdir.pop_back();
    bool keep_cnf = !cnf_out.empty();
    std::string cnf_path = keep_cnf ? cnf_out : (tmpdir + "/sa_sat_" + tag + ".cnf");
    std::string log_path = tmpdir + "/sa_sat_" + tag + ".out";

    {
        std::ofstream fout(cnf_path);
        fout << "p cnf " << num_vars << " " << clauses.size() << "\n";
        for (const auto& cl : clauses) {
            for (int lit : cl) fout << lit << " ";
            fout << "0\n";
        }
    }

    auto t0 = std::chrono::steady_clock::now();
    std::string cmd = cadical_bin + " -t " + std::to_string(timeout_sec) + " " + cnf_path;
    if (!drat_out.empty()) {
        cmd += " " + drat_out + " --no-binary";
    }
    cmd += " > " + log_path + " 2>&1";
    int rc = std::system(cmd.c_str());
    auto t1 = std::chrono::steady_clock::now();
    double elapsed = std::chrono::duration<double>(t1 - t0).count();

    int exit_code = WIFEXITED(rc) ? WEXITSTATUS(rc) : -1;
    std::string status = "UNKNOWN";
    if (exit_code == 10) status = "SAT";
    else if (exit_code == 20) status = "UNSAT";

    std::cout << "RESULT m=" << m << " n=" << n << " k=" << k
              << " vars=" << num_vars << " clauses=" << clauses.size()
              << " status=" << status << " time=" << elapsed << "s\n";

    if (status == "SAT" && out_json != "-") {
        std::vector<int> val(num_vars + 1, 0);
        std::ifstream fin(log_path);
        std::string line;
        while (std::getline(fin, line)) {
            if (line.size() >= 2 && line[0] == 'v' && line[1] == ' ') {
                std::stringstream ss(line.substr(2));
                int lit;
                while (ss >> lit) {
                    if (lit != 0 && std::abs(lit) <= num_vars) {
                        val[std::abs(lit)] = (lit > 0 ? 1 : -1);
                    }
                }
            }
        }
        std::ofstream jout(out_json);
        jout << "{\n";
        jout << "  \"n\": " << n << ",\n";
        jout << "  \"m\": " << m << ",\n";
        jout << "  \"k\": " << k << ",\n";
        jout << "  \"generators\": [";
        for (int i = 0; i < n; ++i) jout << (i ? ", " : "") << gens[i];
        jout << "],\n";
        jout << "  \"edges\": [\n";
        for (int e = 0; e < E; ++e) {
            int col = -1;
            for (int c = 0; c < k; ++c) {
                if (val[var_x(e, c)] == 1) {
                    col = c;
                    break;
                }
            }
            assert(col >= 0);
            jout << "    {\"u\": " << edges[e].u << ", \"v\": " << edges[e].v
                 << ", \"coord\": " << edges[e].coord << ", \"gen\": " << edges[e].gen
                 << ", \"color\": " << col << "}" << (e + 1 < E ? "," : "") << "\n";
        }
        jout << "  ]\n";
        jout << "}\n";
    }

    if (!keep_cnf) {
        std::remove(cnf_path.c_str());
    }
    std::remove(log_path.c_str());
    return (status == "SAT" ? 0 : (status == "UNSAT" ? 20 : 1));
}
