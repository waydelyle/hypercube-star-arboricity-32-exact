#!/usr/bin/env python3
"""
Generate the 3-panel publication figure figures/hypercube_star_arboricity.png
directly from the verified witnesses and exact bound computations.

Panels:
  A. Prior baseline upper-bound gap closure across dimensions 2 <= n <= 66
     (19 independent odd + 13 even corollaries via KMS 2014 Thm 1; sa(Q_1) = 1 separately)
  B. Flagship witness Q_11 -> 7 star forests on Cay(F_2^4, {5..15})
  C. Finite-range upper-bound overhead (UB(Q_n) - n/2) for even n in [64, 512]:
     KMS (2014) Corollary 4 vs KMS (2014) Theorem 3 vs Explicit Corollary vs
     Recomputed Product Bound, with Truszczynski LB (+2 generic, +1 at 126, 254, 510),
     n = 70 annotation (37 <= sa(Q_70) <= 38), and Wu & Peng (2026) asymptotic note.
"""

import json
import math
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "verification"))

import verify_bounds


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


def compute_q11_panel_data():
    w = json.loads((ROOT / "witnesses" / "q11_k07.json").read_text(encoding="utf-8"))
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
    assert total_centers == 24
    return N, k, col_edges, is_center, center_deg


def build_svg() -> str:
    W, H = 1600, 1080
    old_dp = verify_bounds.product_closure(10, 4096)
    new_dp = verify_bounds.product_closure(66, 4096)

    # Embed the 1600x1080 graphic at the top of a 1600x1600 canvas so square thumbnail
    # renderers never clip the right edge; main() crops cleanly back to 1600x1080.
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

    N11, k11, col_edges, is_center, center_deg = compute_q11_panel_data()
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
    return "\n".join(parts)


def main():
    svg_text = build_svg()
    out_png = ROOT / "figures" / "hypercube_star_arboricity.png"

    with tempfile.TemporaryDirectory() as td:
        svg_path = Path(td) / "figure.svg"
        raw_png = Path(td) / "raw.png"
        svg_path.write_text(svg_text, encoding="utf-8")

        ql_ok = False
        try:
            subprocess.run(
                ["qlmanage", "-t", "-s", "1600", "-o", td, str(svg_path)],
                check=True,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
            ql_out = Path(td) / "figure.svg.png"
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
                f"PNG8:{out_png}",
            ],
            check=True,
        )

    size_bytes = out_png.stat().st_size
    print(f"Generated {out_png} ({size_bytes:,} bytes)")
    assert size_bytes <= 150 * 1024, f"PNG exceeds 150 KB limit: {size_bytes} bytes"


if __name__ == "__main__":
    main()
