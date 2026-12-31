#!/usr/bin/env python3
"""
Generate the 3-panel publication figure figures/hypercube_star_arboricity.png
directly from the verified witnesses and exact bound computations.

Performs full preflight validation of witnesses, calibration controls, bounds,
CSVs, archived Q_4 DRAT certificate, Zenodo metadata, prose files, and the
immutable release SHA-256 inventory BEFORE rendering or writing any PNG.
PNG output is staged to a temporary file on the target filesystem and atomically
replaced only after output validation succeeds, guaranteeing zero PNG writes
on corrupted inputs.
"""

import argparse
import copy
import hashlib
import io
import math
import os
import shutil
import stat
import struct
import subprocess
import sys
import tempfile
import unicodedata
import zlib
from pathlib import Path
from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
VERIF_DIR = ROOT / "verification"
if str(VERIF_DIR) not in sys.path:
    sys.path.insert(0, str(VERIF_DIR))

import verify_bounds
import verify_drat_rup
import verify_sa_hypercube
from verify_sa_hypercube import (
    EXPECTED_REPO_FILES,
    EXPECTED_SHA256SUMS_ENTRIES,
    IMMUTABLE_RELEASE_SHA256,
    _require,
    dump_strict_json,
    load_strict_json,
    python_subprocess_prefix,
    validate_immutable_inventory,
    validate_prose_files,
    validate_repo_directory_inventory,
    validate_sha256sums,
    validate_zenodo_metadata,
)

PNG_MAGIC = b"\x89PNG\r\n\x1a\n"
MAX_PNG_BYTES = 150 * 1024


def esc(text: str) -> str:
    return (
        text.replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
        .replace('"', "&quot;")
    )


def dashed_hline(x1, x2, y, dash=7.0, gap=5.0, stroke="#334155", sw=1.4):
    """Explicit SVG dash segments so dashed reference lines render reliably everywhere."""
    segs = []
    x = x1
    while x < x2:
        nx = min(x + dash, x2)
        segs.append(
            f'<line x1="{x:.2f}" y1="{y:.2f}" x2="{nx:.2f}" y2="{y:.2f}" '
            f'stroke="{stroke}" stroke-width="{sw}"/>'
        )
        x += dash + gap
    return "\n".join(segs)


def run_preflight_validation(
    root: Path = ROOT,
    out_png: Path | None = None,
    check_only: bool = False,
) -> None:
    """Validate all scientific inputs, metadata, prose, and release inventory before rendering."""
    root_dir = Path(root).resolve()

    # 1. Closed-schema .zenodo.json metadata + ORCID MOD 11-2 checksum
    validate_zenodo_metadata(root_dir / ".zenodo.json")

    # 2. All 32 canonical witnesses (with explicit full expansion for n <= 14) + 3 calibration witnesses
    witness_files = sorted((root_dir / "witnesses").glob("q*_k*.json"))
    _require(len(witness_files) == 32, f"preflight: expected 32 witnesses, found {len(witness_files)}")
    for wf in witness_files:
        ok, msg, _ = verify_sa_hypercube.verify_quotient_witness(wf, materialize_full_qn=True)
        _require(ok, f"preflight: witness {wf.name} failed verification: {msg}")
    for cal_name in ("calibration_q5_k04.json", "calibration_q6_k04.json", "calibration_q9_k06.json"):
        ok, msg, info = verify_sa_hypercube.verify_quotient_witness(
            root_dir / "verification" / cal_name, materialize_full_qn=True
        )
        _require(ok and info.get("full_expanded"), f"preflight: calibration {cal_name} failed: {msg}")

    # 3. Exact bounds, records.csv, dead_end_ledger.csv, and all 13 even projections
    verify_bounds.verify_all(root=root_dir, verify_immutable=True, quiet=True)

    # 4. Archived Q_4 (k = 3) UNSAT CNF/DRAT RUP replay + drat-trim log
    verify_drat_rup.verify_rup_proof(
        root_dir / "certificates" / "q4_k3.cnf",
        root_dir / "certificates" / "q4_k3.drat",
        check_q4_encoding=True,
        verify_immutable=True,
    )
    verify_drat_rup.verify_drat_trim_log(
        root_dir / "certificates" / "q4_k3_drat_trim.log",
        verify_immutable=True,
    )

    # 5. Prose files semantic + strict UTF-8 LF-only checks
    validate_prose_files(root_dir)

    # 6. Immutable release SHA-256 inventory + directory inventory + SHA256SUMS
    default_png = root_dir / "figures" / "hypercube_star_arboricity.png"
    target_png = default_png if out_png is None else Path(out_png)
    _, is_canonical = _classify_target_relative_to_repo(root_dir, target_png)
    skip_relpaths: tuple[str, ...] = ()
    allow_missing: tuple[str, ...] = ()
    if not check_only and is_canonical and not default_png.exists():
        skip_relpaths = ("figures/hypercube_star_arboricity.png",)
        allow_missing = ("figures/hypercube_star_arboricity.png",)

    validate_repo_directory_inventory(root_dir, allow_missing=allow_missing)
    validate_immutable_inventory(root_dir, skip_relpaths=skip_relpaths)
    validate_sha256sums(root_dir, skip_relpaths=skip_relpaths)


def compute_q11_panel_data(root: Path = ROOT):
    root_dir = Path(root).resolve()
    w = load_strict_json(root_dir / "witnesses" / "q11_k07.json")
    ok, msg, _ = verify_sa_hypercube.verify_witness_dict(w, materialize_full_qn=False)
    _require(ok, f"Q_11 witness failed verification: {msg}")
    N = 1 << w["m"]
    k = w["k"]
    adj = [[[] for _ in range(k)] for _ in range(N)]
    col_edges = [0] * k
    for e in w["edges"]:
        u, v, c = e["u"], e["v"], e["color"]
        adj[u][c].append(v)
        adj[v][c].append(u)
        col_edges[c] += 1

    # Determine centers under smaller-endpoint convention for single-edge stars
    is_center = [[False] * k for _ in range(N)]
    center_deg = [[0] * k for _ in range(N)]
    for c in range(k):
        for v in range(N):
            d = len(adj[v][c])
            if d >= 2:
                is_center[v][c] = True
                center_deg[v][c] = d
            elif d == 1:
                u = adj[v][c][0]
                if len(adj[u][c]) == 1 and v < u:
                    is_center[v][c] = True
                    center_deg[v][c] = 1
    total_centers = sum(is_center[v][c] for v in range(N) for c in range(k))
    _require(total_centers == 24, f"expected 24 centers in Q_11 quotient, got {total_centers}")
    return N, k, col_edges, is_center, center_deg


def build_svg(root: Path = ROOT) -> str:
    W, H = 1600, 1080
    old_dp = verify_bounds.product_closure(10, 4096)
    new_dp = verify_bounds.product_closure(66, 4096)

    # Embed the 1600x1080 graphic at the top of a 1600x1600 canvas so square thumbnail
    # renderers never clip the right edge; render_figure() crops cleanly back to 1600x1080.
    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{W}" viewBox="0 0 {W} {W}">',
        '<rect width="100%" height="100%" fill="#ffffff"/>',
        '<style>',
        '  text { font-family: Helvetica, Arial, sans-serif; fill: #0f172a; }',
        '  .title { font-size: 22px; font-weight: 700; }',
        '  .subtitle { font-size: 13.5px; fill: #334155; }',
        '  .panel-title { font-size: 15.5px; font-weight: 700; fill: #0f172a; }',
        '  .panel-sub { font-size: 12px; fill: #475569; }',
        '  .axis-label { font-size: 12.5px; font-weight: 600; fill: #1e293b; }',
        '  .tick { font-size: 11px; fill: #334155; }',
        '  .legend { font-size: 11.5px; fill: #1e293b; }',
        '  .note { font-size: 11.5px; fill: #334155; }',
        '  .cell-ctr { font-size: 11.5px; font-weight: 700; fill: #ffffff; }',
        '  .cell-leaf { font-size: 11px; fill: #64748b; }',
        '</style>',
    ]

    # Header
    parts.append(
        '<text x="36" y="36" class="title">'
        'Exact Star Arboricity of Hypercubes Q_n: Settling Conjecture 1 for All 2 &lt;= n &lt;= 66'
        '</text>'
    )
    parts.append(
        '<text x="36" y="58" class="subtitle">'
        '32 Exact Values Beyond KMS (2014) Product Baseline (19 Independent Odd + 13 Even Corollaries via KMS Thm 1); sa(Q_1) = 1 Handled Separately'
        '</text>'
    )

    # =========================================================================
    # PANEL A: Gap Closure across 2 <= n <= 66
    # =========================================================================
    px, py, pw, ph = 36, 76, 1528, 368
    parts.append(
        f'<rect x="{px}" y="{py}" width="{pw}" height="{ph}" rx="10" fill="#f8fafc" stroke="#cbd5e1" stroke-width="1.2"/>'
    )
    parts.append(
        f'<text x="{px+20}" y="{py+26}" class="panel-title">'
        'A. Prior Baseline Upper-Bound Gap Closure Across Dimensions 2 &lt;= n &lt;= 66 (KMS 2014 Product Baseline vs Exact Values)'
        '</text>'
    )

    # Dedicated Legend row below Panel A title (zero overlap guaranteed)
    lx = px + 20
    ly = py + 47
    leg_a = [
        ("#f59e0b", "rect", "Prior gap +1 (22)"),
        ("#ea580c", "rect", "Prior gap +2 (9)"),
        ("#dc2626", "rect", "Prior gap +3 (1)"),
        ("#0f766e", "circle", "New independent odd (19)"),
        ("#0284c7", "diamond", "New even Thm 1 corollary (13)"),
        ("#94a3b8", "dot", "Prior exact (33 in 2..66)"),
    ]
    cx_leg = lx
    for col, shape, lbl in leg_a:
        if shape == "rect":
            parts.append(f'<rect x="{cx_leg}" y="{ly-10}" width="11" height="11" rx="2" fill="{col}"/>')
        elif shape == "circle":
            parts.append(f'<circle cx="{cx_leg+5.5}" cy="{ly-4.5}" r="5" fill="{col}"/>')
        elif shape == "diamond":
            cx0, cy0 = cx_leg + 5.5, ly - 4.5
            parts.append(
                f'<polygon points="{cx0},{cy0-5.5} {cx0+5.5},{cy0} {cx0},{cy0+5.5} {cx0-5.5},{cy0}" fill="{col}"/>'
            )
        else:
            parts.append(f'<circle cx="{cx_leg+5.5}" cy="{ly-4.5}" r="3.4" fill="{col}"/>')
        parts.append(f'<text x="{cx_leg+16}" y="{ly}" class="legend">{esc(lbl)}</text>')
        cx_leg += len(lbl) * 6.5 + 34

    # Plot coordinates for Panel A
    ax_l, ax_r = px + 76, px + pw - 34
    ax_t, ax_b = py + 72, py + ph - 50
    ax_w, ax_h = ax_r - ax_l, ax_b - ax_t

    def x_a(n):
        return ax_l + (n - 2) * ax_w / 64.0

    def y_a(g):
        return ax_b - (g / 3.45) * ax_h

    # Grid lines y = 0, 1, 2, 3
    for g in range(4):
        yg = y_a(g)
        sc = "#94a3b8" if g == 0 else "#e2e8f0"
        sw = 1.2 if g == 0 else 1.0
        parts.append(f'<line x1="{ax_l}" y1="{yg:.1f}" x2="{ax_r}" y2="{yg:.1f}" stroke="{sc}" stroke-width="{sw}"/>')
        parts.append(f'<text x="{ax_l-12}" y="{yg+4:.1f}" text-anchor="end" class="tick">+{g}</text>')

    parts.append(
        f'<text x="{px+24}" y="{(ax_t+ax_b)/2:.1f}" text-anchor="middle" class="axis-label" '
        f'transform="rotate(-90 {px+24} {(ax_t+ax_b)/2:.1f})">Gap: Prior UB - LB</text>'
    )
    parts.append(
        f'<text x="{(ax_l+ax_r)/2:.1f}" y="{py+ph-10}" text-anchor="middle" class="axis-label">'
        'Hypercube Dimension n (2 &lt;= n &lt;= 66; n = 1 has sa(Q_1) = 1 separately)'
        '</text>'
    )

    bar_w = 13.5
    gap_colors = {1: "#f59e0b", 2: "#ea580c", 3: "#dc2626"}
    for n in range(2, 67):
        lb = verify_bounds.truszczynski_lb(n)
        gap = old_dp[n] - lb
        xn = x_a(n)
        if gap > 0:
            yt = y_a(gap)
            yb = y_a(0)
            parts.append(
                f'<rect x="{xn - bar_w/2:.2f}" y="{yt:.2f}" width="{bar_w:.2f}" height="{yb - yt:.2f}" '
                f'rx="2" fill="{gap_colors[gap]}" opacity="0.92"/>'
            )
            if n % 2 == 1:
                parts.append(
                    f'<circle cx="{xn:.2f}" cy="{yb:.2f}" r="4.6" fill="#0f766e" stroke="#ffffff" stroke-width="1"/>'
                )
            else:
                parts.append(
                    f'<polygon points="{xn:.2f},{yb-5.2:.2f} {xn+5.2:.2f},{yb:.2f} '
                    f'{xn:.2f},{yb+5.2:.2f} {xn-5.2:.2f},{yb:.2f}" fill="#0284c7" stroke="#ffffff" stroke-width="1"/>'
                )
        else:
            parts.append(f'<circle cx="{xn:.2f}" cy="{y_a(0):.2f}" r="3.0" fill="#94a3b8"/>')

    # Clean X ticks
    xticks_a = [2, 5, 10, 11, 15, 19, 21, 25, 27, 30, 35, 37, 41, 45, 50, 55, 59, 62, 66]
    for n in xticks_a:
        xn = x_a(n)
        parts.append(f'<line x1="{xn:.2f}" y1="{ax_b}" x2="{xn:.2f}" y2="{ax_b+5}" stroke="#64748b" stroke-width="1"/>')
        fw = ' font-weight="700"' if n in (11, 55, 59, 66) else ""
        parts.append(f'<text x="{xn:.2f}" y="{ax_b+18}" text-anchor="middle" class="tick"{fw}>{n}</text>')

    # Callout Q_11
    x11, y11 = x_a(11), y_a(1)
    parts.append(f'<line x1="{x11:.1f}" y1="{y11-4:.1f}" x2="{x11:.1f}" y2="{y11-36:.1f}" stroke="#334155" stroke-width="1.2"/>')
    parts.append(
        f'<text x="{x11+6:.1f}" y="{y11-42:.1f}" text-anchor="middle" class="note" font-weight="700">'
        'Q_11: 8 -&gt; 7 (smallest open in KMS 2014)'
        '</text>'
    )

    # Callout Q_55
    x55, y55 = x_a(55), y_a(3)
    parts.append(
        f'<text x="{x55-12:.1f}" y="{y55-6:.1f}" text-anchor="end" class="note" font-weight="700" style="fill:#b91c1c">'
        'Q_55: 32 -&gt; 29 (gap -3)'
        '</text>'
    )

    # =========================================================================
    # PANEL B: Flagship Witness Q_11 (16 vertices x 7 colors)
    # =========================================================================
    bx, by, bw, bh = 36, 462, 748, 594
    parts.append(
        f'<rect x="{bx}" y="{by}" width="{bw}" height="{bh}" rx="10" fill="#f8fafc" stroke="#cbd5e1" stroke-width="1.2"/>'
    )
    parts.append(
        f'<text x="{bx+20}" y="{by+26}" class="panel-title">'
        'B. Flagship Witness: Q_11 -&gt; 7 Star Forests on Cay(F_2^4, {5..15})'
        '</text>'
    )
    parts.append(
        f'<text x="{bx+20}" y="{by+45}" class="panel-sub">'
        '16 quotient vertices, 88 edges -&gt; lifts explicitly to full Q_11 (2,048 vertices, 11,264 edges); 24 centers'
        '</text>'
    )

    N11, k11, col_edges, is_center, center_deg = compute_q11_panel_data(root=root)
    gx = bx + 98
    gy = by + 90
    cw = 86
    ch = 27.5
    gap_x = 5
    gap_y = 2.5

    for c in range(k11):
        cx_c = gx + c * (cw + gap_x) + cw / 2
        parts.append(f'<text x="{cx_c:.1f}" y="{gy-20}" text-anchor="middle" class="tick" font-weight="700">F_{c}</text>')
        parts.append(f'<text x="{cx_c:.1f}" y="{gy-6}" text-anchor="middle" class="tick">({col_edges[c]}E)</text>')

    deg_fill = {
        5: "#0f766e",
        4: "#0d9488",
        3: "#14b8a6",
        2: "#0284c7",
        1: "#38bdf8",
    }
    for v in range(N11):
        ry = gy + v * (ch + gap_y)
        parts.append(
            f'<text x="{gx-10}" y="{ry + ch/2 + 4:.1f}" text-anchor="end" class="tick">'
            f'{v:2d} ({v:04b})</text>'
        )
        for c in range(k11):
            rx = gx + c * (cw + gap_x)
            if is_center[v][c]:
                d = center_deg[v][c]
                fill = deg_fill.get(d, "#0f766e")
                parts.append(
                    f'<rect x="{rx:.1f}" y="{ry:.1f}" width="{cw}" height="{ch}" rx="4" fill="{fill}"/>'
                )
                parts.append(
                    f'<text x="{rx + cw/2:.1f}" y="{ry + ch/2 + 4:.1f}" text-anchor="middle" class="cell-ctr">'
                    f'C (d={d})</text>'
                )
            else:
                parts.append(
                    f'<rect x="{rx:.1f}" y="{ry:.1f}" width="{cw}" height="{ch}" rx="4" fill="#e2e8f0"/>'
                )
                parts.append(
                    f'<text x="{rx + cw/2:.1f}" y="{ry + ch/2 + 4:.1f}" text-anchor="middle" class="cell-leaf">leaf</text>'
                )

    parts.append(
        f'<text x="{bx + bw/2:.1f}" y="{by + bh - 12}" text-anchor="middle" class="note">'
        'Each vertex is a center 1 to 3 times (sum = 24 = 3N/2); single-edge stars assign the smaller endpoint as center'
        '</text>'
    )

    # =========================================================================
    # PANEL C: Finite-Range Upper-Bound Overhead (UB - n/2) for Even n in [64, 512]
    # =========================================================================
    cx, cy, cw_p, ch_p = 804, 462, 760, 594
    parts.append(
        f'<rect x="{cx}" y="{cy}" width="{cw_p}" height="{ch_p}" rx="10" fill="#f8fafc" stroke="#cbd5e1" stroke-width="1.2"/>'
    )
    parts.append(
        f'<text x="{cx+20}" y="{cy+26}" class="panel-title">'
        'C. Finite-Range Upper-Bound Overhead (UB - n/2) for Even n in [64, 512]'
        '</text>'
    )
    parts.append(
        f'<text x="{cx+20}" y="{cy+45}" class="panel-sub">'
        'Explicit corollary improves KMS (2014) Cor. 4 by -2; Wu &amp; Peng (2026) is stronger for n &gt;= ~6e9'
        '</text>'
    )

    cl, cr = cx + 72, cx + cw_p - 28
    ct, cb = cy + 68, cy + ch_p - 74
    pw_c, ph_c = cr - cl, cb - ct

    log_min, log_max = math.log2(64), math.log2(512)

    def x_c(n):
        return cl + (math.log2(n) - log_min) / (log_max - log_min) * pw_c

    def y_c(oh):
        return cb - (oh - 0.6) / 8.0 * ph_c

    for oh in range(1, 9):
        yo = y_c(oh)
        parts.append(f'<line x1="{cl}" y1="{yo:.1f}" x2="{cr}" y2="{yo:.1f}" stroke="#e2e8f0" stroke-width="1"/>')
        parts.append(f'<text x="{cl-10}" y="{yo+4:.1f}" text-anchor="end" class="tick">+{oh}</text>')

    xticks_c = [64, 96, 128, 192, 256, 384, 512]
    for n in xticks_c:
        xn = x_c(n)
        parts.append(f'<line x1="{xn:.1f}" y1="{ct}" x2="{xn:.1f}" y2="{cb}" stroke="#e2e8f0" stroke-width="1"/>')
        parts.append(f'<text x="{xn:.1f}" y="{cb+18}" text-anchor="middle" class="tick">{n}</text>')

    parts.append(f'<rect x="{cl}" y="{ct}" width="{pw_c}" height="{ph_c}" fill="none" stroke="#94a3b8" stroke-width="1.1"/>')

    parts.append(
        f'<text x="{cx+22}" y="{(ct+cb)/2:.1f}" text-anchor="middle" class="axis-label" '
        f'transform="rotate(-90 {cx+22} {(ct+cb)/2:.1f})">Upper-Bound Overhead: UB(Q_n) - n/2</text>'
    )
    parts.append(
        f'<text x="{(cl+cr)/2:.1f}" y="{cb+40}" text-anchor="middle" class="axis-label">'
        'Even Hypercube Dimension n (log2 scale)'
        '</text>'
    )

    # Dashed Truszczynski LB reference line at +2 (explicit dash segments!)
    parts.append(dashed_hline(cl, cr, y_c(2), dash=7.0, gap=5.0, stroke="#475569", sw=1.4))

    evens = list(range(64, 513, 2))

    def polyline(vals, color, width, opacity=1.0):
        pts = " ".join(f"{x_c(n):.2f},{y_c(v):.2f}" for n, v in vals)
        return (
            f'<polyline fill="none" stroke="{color}" stroke-width="{width}" '
            f'stroke-linejoin="round" opacity="{opacity}" points="{pts}"/>'
        )

    # 1. KMS 2014 Theorem 3 (orange)
    parts.append(polyline([(n, old_dp[n] - n // 2) for n in evens], "#f97316", 1.7, 0.88))
    # 2. Recomputed Product Bound (navy)
    parts.append(polyline([(n, new_dp[n] - n // 2) for n in evens], "#1d4ed8", 2.0, 0.95))
    # 3. KMS 2014 Corollary 4 step function (red)
    cor4_pts = [(n, verify_bounds.kms_2014_cor4(n) - n // 2) for n in evens]
    parts.append(polyline(cor4_pts, "#dc2626", 2.4, 0.95))
    # 4. Explicit Finite-Range Corollary step function (teal)
    exp_pts = [(n, verify_bounds.explicit_corollary_even(n) - n // 2) for n in evens]
    parts.append(polyline(exp_pts, "#0f766e", 2.5, 0.98))

    # Explicit +1 markers at n = 126, 254, 510 (n = 2^a - 2 exceptions)
    for exc_n in (126, 254, 510):
        ex, ey = x_c(exc_n), y_c(1)
        parts.append(f'<circle cx="{ex:.2f}" cy="{ey:.2f}" r="4.5" fill="#1e293b" stroke="#ffffff" stroke-width="1.2"/>')

    parts.append(
        f'<text x="{(x_c(128) + x_c(254)) / 2:.1f}" y="{y_c(1)+4:.1f}" text-anchor="middle" class="note">'
        'LB = +1 at n = 126, 254, 510'
        '</text>'
    )
    parts.append(
        f'<text x="{(x_c(256) + x_c(510)) / 2:.1f}" y="{y_c(1)+4:.1f}" text-anchor="middle" class="note">'
        '(exceptional family n = 2^a - 2)'
        '</text>'
    )

    # Clean annotation at n = 70: 37 <= sa(Q_70) <= 38 in clear open region (y ~ 4.45)
    x70, y70 = x_c(70), y_c(3)
    parts.append(f'<circle cx="{x70:.2f}" cy="{y70:.2f}" r="4.5" fill="#1d4ed8" stroke="#ffffff" stroke-width="1.2"/>')
    parts.append(f'<line x1="{x70:.1f}" y1="{y70-5:.1f}" x2="{x70+10:.1f}" y2="{y_c(4.22):.1f}" stroke="#1e293b" stroke-width="1.1"/>')
    parts.append(
        f'<rect x="{cl+10:.1f}" y="{y_c(4.68):.1f}" width="174" height="24" rx="4" fill="#ffffff" stroke="#94a3b8" stroke-width="1"/>'
    )
    parts.append(
        f'<text x="{cl+18:.1f}" y="{y_c(4.36):.1f}" class="note" font-weight="700">'
        'n = 70: 37 &lt;= sa(Q_70) &lt;= 38'
        '</text>'
    )

    # Legend box in Panel C top-left (completely clear above y = +5.3)
    lbx, lby, lbw, lbh = cl + 10, ct + 8, 434, 128
    parts.append(
        f'<rect x="{lbx}" y="{lby}" width="{lbw}" height="{lbh}" rx="6" fill="#ffffff" fill-opacity="0.96" stroke="#cbd5e1" stroke-width="1"/>'
    )
    leg_c = [
        ("solid", "#dc2626", 2.4, "KMS (2014) Corollary 4: n/2 + floor(log2 n) - 1"),
        ("solid", "#f97316", 1.9, "KMS (2014) Theorem 3 (product baseline)"),
        ("solid", "#0f766e", 2.5, "Explicit Corollary: n/2 + floor(log2 n) - 3 (123 wins vs Thm 3)"),
        ("solid", "#1d4ed8", 2.1, "Recomputed Product Bound (819/2,017 wins vs Thm 3)"),
        ("dashed", "#475569", 1.5, "Truszczynski LB: +2 generic (dots: +1 at n = 2^a - 2)"),
    ]
    for idx, (style, col, sw, lbl) in enumerate(leg_c):
        yy = lby + 20 + idx * 23
        if style == "solid":
            parts.append(f'<line x1="{lbx+12}" y1="{yy-4}" x2="{lbx+36}" y2="{yy-4}" stroke="{col}" stroke-width="{sw}"/>')
        else:
            parts.append(dashed_hline(lbx + 12, lbx + 36, yy - 4, dash=5.5, gap=4.0, stroke=col, sw=sw))
        parts.append(f'<text x="{lbx+44}" y="{yy}" class="legend">{esc(lbl)}</text>')

    # Footnote inside Panel C bottom
    parts.append(
        f'<text x="{(cl+cr)/2:.1f}" y="{cy + ch_p - 12}" text-anchor="middle" class="note">'
        'All curves plot upper-bound overhead UB(Q_n) - n/2 (not exact values unless UB meets Truszczynski LB)'
        '</text>'
    )

    parts.append("</svg>")
    svg_text = "\n".join(parts)
    _require(svg_text.startswith("<svg ") and svg_text.endswith("</svg>"), "generated SVG framing invalid")
    return svg_text


def _validate_png_bytes(data: bytes, expected_width: int = 1600, expected_height: int = 1080) -> None:
    """Validate complete PNG structure, CRCs, IHDR dimensions, IDAT zlib stream, scanlines, and IEND."""
    _require(0 < len(data) <= MAX_PNG_BYTES, f"PNG size out of bounds: {len(data)} bytes")
    _require(data.startswith(PNG_MAGIC), "staged output is not a valid PNG file")
    pos = len(PNG_MAGIC)
    n = len(data)
    ihdr_info = None
    has_plte = False
    plte_entries = 0
    idat_chunks: list[bytes] = []
    saw_idat = False
    idat_closed = False
    saw_iend = False
    chunk_idx = 0

    while pos < n:
        _require(not saw_iend, "extra chunk after PNG IEND")
        _require(pos + 12 <= n, f"truncated PNG chunk header at offset {pos}")
        length = struct.unpack(">I", data[pos : pos + 4])[0]
        ctype = data[pos + 4 : pos + 8]
        _require(
            len(ctype) == 4 and all((65 <= b <= 90) or (97 <= b <= 122) for b in ctype),
            f"invalid PNG chunk type (must be 4 ASCII letters): {ctype!r}",
        )
        data_start = pos + 8
        data_end = data_start + length
        crc_end = data_end + 4
        _require(crc_end <= n, f"truncated PNG chunk {ctype!r} payload at offset {pos}")
        chunk_data = data[data_start:data_end]
        expected_crc = struct.unpack(">I", data[data_end:crc_end])[0]
        actual_crc = zlib.crc32(ctype + chunk_data) & 0xFFFFFFFF
        _require(actual_crc == expected_crc, f"PNG CRC mismatch in chunk {ctype!r}")

        if chunk_idx == 0:
            _require(ctype == b"IHDR" and length == 13, "first PNG chunk must be 13-byte IHDR")
            w, h, bit_depth, color_type, comp, filt, interlace = struct.unpack(">IIBBBBB", chunk_data)
            _require(w == expected_width and h == expected_height, f"unexpected PNG dimensions {w}x{h}")
            _require(comp == 0 and filt == 0 and interlace == 0, "unsupported PNG compression/filter/interlace")
            _require(
                (color_type == 3 and bit_depth in (1, 2, 4, 8))
                or (color_type in (0, 2, 4, 6) and bit_depth in (8, 16)),
                f"unsupported PNG color_type={color_type} bit_depth={bit_depth}",
            )
            ihdr_info = (w, h, bit_depth, color_type)
        elif ctype == b"IHDR":
            raise ValueError("duplicate PNG IHDR chunk")
        elif ctype == b"PLTE":
            _require(not has_plte, "duplicate PNG PLTE chunk")
            _require(not saw_idat, "PNG PLTE chunk appeared after IDAT")
            _require(ihdr_info is not None and ihdr_info[3] in (2, 3, 6), "PNG PLTE forbidden for grayscale")
            _require(length > 0 and length % 3 == 0 and length <= 768, f"invalid PLTE length {length}")
            if ihdr_info[3] == 3:
                _require(length <= 3 * (1 << ihdr_info[2]), f"PLTE exceeds {ihdr_info[2]}-bit palette limit")
            plte_entries = length // 3
            has_plte = True
        elif ctype == b"IDAT":
            _require(not idat_closed, "non-contiguous PNG IDAT chunks")
            saw_idat = True
            idat_chunks.append(chunk_data)
        elif ctype == b"IEND":
            _require(length == 0, "IEND chunk must have zero length")
            _require(crc_end == n, "trailing bytes after PNG IEND chunk")
            saw_iend = True
        else:
            _require((ctype[0] & 0x20) != 0, f"unrecognized critical PNG chunk {ctype!r}")
            if saw_idat:
                idat_closed = True
        pos = crc_end
        chunk_idx += 1

    _require(ihdr_info is not None and saw_iend and len(idat_chunks) > 0, "incomplete PNG stream")
    w, h, bit_depth, color_type = ihdr_info
    if color_type == 3:
        _require(has_plte, "indexed PNG missing PLTE chunk")
    try:
        dobj = zlib.decompressobj()
        raw_pixels = dobj.decompress(b"".join(idat_chunks)) + dobj.flush()
    except zlib.error as exc:
        raise ValueError(f"corrupt PNG IDAT zlib stream: {exc}") from exc
    _require(dobj.eof and dobj.unused_data == b"", "incomplete or trailing bytes in PNG IDAT zlib stream")

    channels = {0: 1, 2: 3, 3: 1, 4: 2, 6: 4}[color_type]
    row_bytes = (w * channels * bit_depth + 7) // 8
    stride = 1 + row_bytes
    _require(
        len(raw_pixels) == h * stride,
        f"PNG decoded pixel length mismatch: got {len(raw_pixels)}, expected {h * stride}",
    )
    for y in range(h):
        fb = raw_pixels[y * stride]
        _require(0 <= fb <= 4, f"invalid PNG scanline filter byte {fb} on row {y}")

    # Independent strict image decode via Pillow (verify + full pixel load + palette bounds)
    try:
        with Image.open(io.BytesIO(data)) as im_v:
            _require(im_v.format == "PNG", f"decoded format {im_v.format!r} != 'PNG'")
            im_v.verify()
        with Image.open(io.BytesIO(data)) as im_d:
            _require(im_d.size == (expected_width, expected_height), f"decoded size {im_d.size} mismatch")
            im_d.load()
            if color_type == 3:
                extrema = im_d.getextrema()
                _require(
                    isinstance(extrema, tuple) and len(extrema) == 2 and extrema[1] < plte_entries,
                    f"indexed PNG pixel index out of PLTE bounds ({extrema} >= {plte_entries})",
                )
            im_d.convert("RGB")
    except ValueError:
        raise
    except Exception as exc:
        raise ValueError(f"PNG failed independent strict decode: {exc}") from exc


def _classify_target_relative_to_repo(root_dir: Path, target: Path) -> tuple[bool, bool]:
    """
    Classify target using filesystem directory identity (samefile) so Unicode NFC/NFD
    and macOS case aliases cannot bypass containment or canonical-entry checks.
    Returns (is_inside_repo, is_canonical_entry).
    """
    figures_dir = root_dir / "figures"
    parent = target.parent
    is_inside = False
    if parent.exists():
        cur = parent
        while True:
            try:
                if os.path.samefile(cur, root_dir):
                    is_inside = True
                    break
            except OSError:
                pass
            if cur.parent == cur:
                break
            cur = cur.parent
    if not is_inside and target.exists():
        try:
            if os.path.samefile(target, root_dir):
                is_inside = True
        except OSError:
            pass

    is_canonical = False
    if parent.exists() and figures_dir.exists():
        try:
            same_parent = os.path.samefile(parent, figures_dir)
        except OSError:
            same_parent = False
        if same_parent:
            norm_name = unicodedata.normalize("NFC", target.name).lower()
            if norm_name == "hypercube_star_arboricity.png":
                is_canonical = True
    return is_inside, is_canonical


def _validate_output_target(root_dir: Path, raw_target: Path) -> Path:
    """Reject symlinks (live/dangling/parent), directories, special files, and protected repo files."""
    raw_str = str(raw_target)
    _require(len(raw_str) > 0 and "\x00" not in raw_str, "invalid output target path")

    # Walk every user-supplied component in filesystem order rejecting any symlink hop
    if raw_target.is_absolute():
        parts = [p for p in raw_str.split(os.sep) if p and p != "."]
        if parts and parts[0] in ("tmp", "var", "etc") and os.path.islink(os.sep + parts[0]):
            cur = Path(os.path.realpath(os.sep + parts[0]))
            parts = parts[1:]
        else:
            cur = Path(os.sep)
    else:
        cur = Path(os.path.realpath(os.getcwd()))
        parts = [p for p in raw_str.split(os.sep) if p and p != "."]

    for comp in parts:
        if comp == "..":
            _require(
                cur.exists() and cur.is_dir() and not os.path.islink(cur),
                f"output path traverses '..' from non-directory: {cur}",
            )
            cur = cur.parent
            continue
        cand = cur / comp
        _require(not os.path.islink(cand), f"output path traverses symlink: {cand}")
        cur = cand

    target = cur
    _require(not os.path.islink(raw_target), f"output target must not be a symlink: {raw_target}")
    _require(not os.path.islink(target), f"output target must not be a symlink: {target}")
    parent = target.parent
    _require(
        parent.exists() and parent.is_dir() and not os.path.islink(parent),
        f"output directory does not exist or is invalid: {parent}",
    )
    if target.exists():
        st = os.lstat(target)
        _require(stat.S_ISREG(st.st_mode), f"output target exists and is not a regular file: {raw_target}")

    # Refuse to write any file inside root_dir (including .git metadata, case aliases,
    # Unicode NFC/NFD aliases, hard links, and '..' traversals) EXCEPT the canonical
    # figures/hypercube_star_arboricity.png directory entry itself.
    is_inside_repo, is_canonical_entry = _classify_target_relative_to_repo(root_dir, target)
    if is_inside_repo:
        _require(
            is_canonical_entry,
            f"refusing to write non-canonical path inside repository tree: {raw_target}",
        )
        return root_dir / "figures" / "hypercube_star_arboricity.png"
    else:
        protected_paths = [
            root_dir / rel for rel in ((EXPECTED_REPO_FILES - {"figures/hypercube_star_arboricity.png"}) | {"SHA256SUMS"})
        ]
        git_dir = root_dir / ".git"
        if git_dir.is_dir() and not os.path.islink(git_dir):
            for dp, _, fns in os.walk(str(git_dir), followlinks=False):
                for fn in fns:
                    protected_paths.append(Path(dp) / fn)
        if target.exists():
            for prot in protected_paths:
                if prot.exists():
                    try:
                        if os.path.samefile(target, prot):
                            raise ValueError(f"refusing to overwrite protected repository file {prot}: {raw_target}")
                    except OSError:
                        pass
    return target


def render_figure(root: Path = ROOT, out_png: Path | None = None, check_only: bool = False) -> dict:
    root_dir = Path(root).resolve()
    target_png = (root_dir / "figures" / "hypercube_star_arboricity.png") if out_png is None else Path(out_png)

    # Validate output destination BEFORE preflight/rendering when writing
    safe_target: Path | None = None
    if not check_only:
        safe_target = _validate_output_target(root_dir, target_png)

    # Full preflight validation MUST succeed before any rendering or file creation
    run_preflight_validation(root=root_dir, out_png=safe_target if safe_target is not None else target_png, check_only=check_only)
    svg_text = build_svg(root=root_dir)

    if check_only:
        return {"check_only": True, "svg_bytes": len(svg_text.encode("utf-8"))}

    _require(safe_target is not None, "missing validated output target")
    resolved_target = safe_target
    _require(
        resolved_target.parent.exists() and resolved_target.parent.is_dir() and not os.path.islink(resolved_target.parent),
        f"output directory does not exist: {resolved_target.parent}",
    )

    # Stage all intermediate artifacts and final PNG inside temp dir on target filesystem
    with tempfile.TemporaryDirectory(prefix=".fig_stage_", dir=str(resolved_target.parent)) as td:
        td_path = Path(td)
        svg_path = td_path / "figure.svg"
        raw_png = td_path / "raw.png"
        staged_png = td_path / "staged.png"
        svg_path.write_bytes(svg_text.encode("utf-8"))

        ql_ok = False
        try:
            subprocess.run(
                ["qlmanage", "-t", "-s", "1600", "-o", str(td_path), str(svg_path)],
                check=True,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
            ql_out = td_path / "figure.svg.png"
            if ql_out.exists() and ql_out.stat().st_size > 1000:
                raw_png = ql_out
                ql_ok = True
        except Exception:
            ql_ok = False

        if not ql_ok:
            cmd = ["magick", "-density", "96"]
            for candidate in (
                "/System/Library/Fonts/Helvetica.ttc",
                "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
            ):
                if Path(candidate).exists():
                    cmd += ["-font", candidate]
                    break
            cmd += [
                str(svg_path),
                "-background",
                "white",
                "-alpha",
                "remove",
                "-alpha",
                "off",
                "-strip",
                str(raw_png),
            ]
            subprocess.run(cmd, check=True)

        # Crop back to exact 1600x1080 widescreen figure and optimize to crisp PNG8 (<= 150 KB)
        subprocess.run(
            [
                "magick",
                str(raw_png),
                "-crop",
                "1600x1080+0+0",
                "+repage",
                "-background",
                "white",
                "-alpha",
                "remove",
                "-alpha",
                "off",
                "+dither",
                "-colors",
                "48",
                "-depth",
                "8",
                "-define",
                "png:compression-level=9",
                "-define",
                "png:compression-strategy=1",
                "-strip",
                f"PNG8:{staged_png}",
            ],
            check=True,
        )

        _require(staged_png.exists() and staged_png.is_file(), "staged PNG was not created")
        staged_bytes = staged_png.read_bytes()
        _validate_png_bytes(staged_bytes, expected_width=1600, expected_height=1080)
        size_bytes = len(staged_bytes)

        # Verify canonical destination output matches pinned release SHA-256 before publishing
        _, is_canonical_dest = _classify_target_relative_to_repo(root_dir, resolved_target)
        if is_canonical_dest:
            expected_png_sha = IMMUTABLE_RELEASE_SHA256["figures/hypercube_star_arboricity.png"]
            actual_png_sha = hashlib.sha256(staged_bytes).hexdigest()
            _require(
                actual_png_sha == expected_png_sha,
                f"staged canonical PNG SHA-256 mismatch ({actual_png_sha} != {expected_png_sha})",
            )

        # Re-check destination immediately before atomic replacement
        _require(not os.path.islink(resolved_target), f"output target became a symlink: {resolved_target}")
        if resolved_target.exists():
            _require(stat.S_ISREG(os.lstat(resolved_target).st_mode), f"output target is not a regular file: {resolved_target}")
        os.replace(staged_png, resolved_target)

    return {"check_only": False, "output": str(resolved_target), "size_bytes": size_bytes}


def _copy_repo_for_test(src_root: Path, dst_root: Path) -> None:
    def _ignore(dirpath, names):
        ignored = []
        for name in names:
            if name in (".git", "__pycache__"):
                ignored.append(name)
        return ignored

    shutil.copytree(src_root, dst_root, ignore=_ignore)


def _refresh_local_sha256sums(repo_dir: Path) -> None:
    lines = []
    for rel in sorted(EXPECTED_SHA256SUMS_ENTRIES):
        h = hashlib.sha256((repo_dir / rel).read_bytes()).hexdigest()
        lines.append(f"{h}  {rel}")
    (repo_dir / "SHA256SUMS").write_bytes(("\n".join(lines) + "\n").encode("utf-8"))


def run_selftest(root: Path = ROOT) -> None:
    root_dir = Path(root).resolve()

    # 1. Pre-validate all shipped baselines before running hostile negative controls
    res = render_figure(root=root_dir, check_only=True)
    _require(res["check_only"] and res["svg_bytes"] > 1000, "baseline figure preflight check failed")

    # 2. Hostile negative controls guaranteeing ZERO PNG writes on corrupted inputs
    with tempfile.TemporaryDirectory() as td:
        td_path = Path(td)
        hostile_cases = [
            "corrupt_q11_witness",
            "corrupt_records_csv",
            "corrupt_zenodo_orcid",
            "surplus_witness_file",
            "tamper_readme_with_refreshed_sha256sums",
        ]
        for case_name in hostile_cases:
            bad_repo = td_path / f"repo_{case_name}"
            _copy_repo_for_test(root_dir, bad_repo)

            if case_name == "corrupt_q11_witness":
                w = load_strict_json(bad_repo / "witnesses" / "q11_k07.json")
                w_bad = copy.deepcopy(w)
                w_bad["edges"].pop()
                (bad_repo / "witnesses" / "q11_k07.json").write_bytes((dump_strict_json(w_bad) + "\n").encode("utf-8"))
            elif case_name == "corrupt_records_csv":
                rec_p = bad_repo / "data" / "records.csv"
                rec_p.write_bytes(rec_p.read_bytes().replace(b",8,7,1,", b",8,6,2,", 1))
            elif case_name == "corrupt_zenodo_orcid":
                zp = bad_repo / ".zenodo.json"
                z = load_strict_json(zp)
                z_bad = copy.deepcopy(z)
                z_bad["creators"][0]["orcid"] = "0009-0002-3379-4541"
                zp.write_bytes((dump_strict_json(z_bad) + "\n").encode("utf-8"))
            elif case_name == "tamper_readme_with_refreshed_sha256sums":
                rp = bad_repo / "README.md"
                rp.write_bytes(rp.read_bytes() + b"\nTampered prose line.\n")
                _refresh_local_sha256sums(bad_repo)
            elif case_name == "surplus_witness_file":
                (bad_repo / "witnesses" / "q99_k51.json").write_bytes(b"{}\n")

            if case_name != "tamper_readme_with_refreshed_sha256sums":
                # Case A: target PNG does not exist -> must NOT be created
                missing_png = td_path / f"out_{case_name}.png"
                try:
                    render_figure(root=bad_repo, out_png=missing_png, check_only=False)
                except ValueError:
                    pass
                else:
                    raise ValueError(f"selftest failed: hostile case {case_name} unexpectedly succeeded")
                _require(not missing_png.exists(), f"selftest failed: hostile case {case_name} wrote PNG file!")

            # Case B: sentinel PNG already exists -> must NOT be modified (bytes and mtime untouched)
            sentinel_png = td_path / f"sentinel_{case_name}.png"
            sentinel_bytes = b"SENTINEL_UNTOUCHED_PNG"
            sentinel_png.write_bytes(sentinel_bytes)
            before_stat = sentinel_png.stat()
            try:
                render_figure(root=bad_repo, out_png=sentinel_png, check_only=False)
            except ValueError:
                pass
            else:
                raise ValueError(f"selftest failed: hostile sentinel case {case_name} unexpectedly succeeded")
            after_stat = sentinel_png.stat()
            _require(
                sentinel_png.read_bytes() == sentinel_bytes and after_stat.st_mtime_ns == before_stat.st_mtime_ns,
                f"selftest failed: hostile case {case_name} modified sentinel PNG!",
            )

        # 3. Verify CLI subprocess propagation of -B and -O/-OO on a hostile input with zero PNG writes
        cli_bad_repo = td_path / "repo_tamper_readme_with_refreshed_sha256sums"
        cli_out_png = td_path / "cli_must_not_exist.png"
        proc = subprocess.run(
            python_subprocess_prefix()
            + [str(Path(__file__).resolve()), "--root", str(cli_bad_repo), "--output", str(cli_out_png)],
            capture_output=True,
            text=True,
        )
        _require(proc.returncode != 0, "selftest failed: CLI unexpectedly succeeded on tampered repo")
        _require(not cli_out_png.exists(), "selftest failed: CLI wrote PNG on tampered repo")

        # 4. Verify mixed-case canonical regeneration preserves exact canonical filename and passes follow-up verification
        mixed_repo = td_path / "MixedRepo"
        _copy_repo_for_test(root_dir, mixed_repo)
        canon_png = mixed_repo / "figures" / "hypercube_star_arboricity.png"
        canon_png.unlink()
        mixed_alias = mixed_repo / "FiGuReS" / "HYPERCUBE_STAR_ARBORICITY.PNG"
        if (mixed_repo / "FiGuReS").exists():
            render_figure(root=mixed_repo, out_png=mixed_alias, check_only=False)
            entries = sorted(os.listdir(mixed_repo / "figures"))
            _require(
                entries == ["generate_figure.py", "hypercube_star_arboricity.png"],
                f"selftest failed: mixed-case regeneration left non-canonical entries {entries}",
            )
            render_figure(root=mixed_repo, check_only=True)

    print("[PASS] generate_figure.py selftest: baseline verified and all hostile cases rejected with zero PNG writes")


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Preflight-validated publication figure generator for hypercube-star-arboricity-32-exact."
    )
    parser.add_argument(
        "output",
        nargs="?",
        type=Path,
        default=None,
        help="Optional positional output PNG path (defaults to <root>/figures/hypercube_star_arboricity.png).",
    )
    parser.add_argument("-o", "--output", dest="output_flag", type=Path, default=None, help="Output PNG path.")
    parser.add_argument("--root", type=Path, default=ROOT, help="Repository root directory.")
    parser.add_argument(
        "--check-only",
        action="store_true",
        help="Run full preflight validation and SVG generation in memory with zero PNG writes.",
    )
    parser.add_argument(
        "--selftest",
        action="store_true",
        help="Pre-validate baselines and run hostile zero-PNG-write negative controls.",
    )
    args = parser.parse_args()

    _require(
        not (args.output is not None and args.output_flag is not None),
        "specify output PNG either positionally or via --output, not both",
    )
    out_png = args.output_flag if args.output_flag is not None else args.output

    if args.selftest:
        run_selftest(root=args.root)
        if not args.check_only and out_png is None:
            return 0

    res = render_figure(root=args.root, out_png=out_png, check_only=args.check_only)
    if res["check_only"]:
        print(f"[PASS] Figure preflight and SVG validation succeeded ({res['svg_bytes']:,} SVG bytes, 0 PNG writes)")
    else:
        print(f"Generated {res['output']} ({res['size_bytes']:,} bytes)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
