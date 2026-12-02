"""Generate high-resolution 3Blue1Brown (Manim) styled charts and SVG assets.

Applies the unified 3b1b dark projection style:
- Palette: Basic (#FC6255), Stochastic (#9A72AC), SABRE (#58C4DD),
  Noise-Aware SABRE (#83C167), Gold annotations (#F0AC5F), Text (#ECECEC),
  Grid (#444444, dashed, alpha=0.4).
- Layout: figsize=(10, 5.5), dpi=300, hidden top/right spines,
  title 18pt bold, labels 14pt, ticks & legend 12pt.
- Export: transparent=True, bbox_inches="tight", matching the exact filenames
  referenced in ``presentation_bundle/index.html`` and ``notebooks/colab_runner.ipynb``.
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import Dict, Tuple

import matplotlib
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

matplotlib.use("Agg")

from src.benchmarks import generate_benchmark_circuit, run_benchmark_suite
from src.sabre_router import SabreRouter
from src.topology import create_ibm_heavy_hex_27q

# Unified 3Blue1Brown (Manim) Color Palette
COLOR_BASIC = "#FC6255"       # Red
COLOR_STOCHASTIC = "#9A72AC"  # Purple
COLOR_SABRE = "#58C4DD"       # 3b1b Blue
COLOR_NOISE_AWARE = "#83C167" # 3b1b Green
COLOR_GOLD = "#F0AC5F"        # Gold annotations & arrows
COLOR_QISKIT = "#ECECEC"      # Neutral highlight for Qiskit SabreSwap
COLOR_TEXT = "#ECECEC"
COLOR_GRID = "#444444"

ROUTER_COLORS: Dict[str, str] = {
    "BasicSwap(Python)": COLOR_BASIC,
    "BasicSwap(Qiskit)": COLOR_BASIC,
    "StochasticSwap(Python)": COLOR_STOCHASTIC,
    "StochasticSwap(Qiskit)": COLOR_STOCHASTIC,
    "Qiskit-SabreSwap": COLOR_QISKIT,
    "SABRE(decay)": COLOR_SABRE,
    "NoiseAware-SABRE": COLOR_NOISE_AWARE,
}

ROUTER_LABELS: Dict[str, str] = {
    "BasicSwap(Python)": "BasicSwap",
    "BasicSwap(Qiskit)": "BasicSwap (Qiskit)",
    "StochasticSwap(Python)": "StochasticSwap",
    "StochasticSwap(Qiskit)": "StochasticSwap (Qiskit)",
    "Qiskit-SabreSwap": "Qiskit SabreSwap",
    "SABRE(decay)": "SABRE (Original)",
    "NoiseAware-SABRE": "Noise-Aware SABRE (Ours)",
}


def configure_3b1b_style() -> None:
    """Apply unified 3Blue1Brown (Manim) Matplotlib rcParams for slide projection."""
    plt.rcParams.update(
        {
            "figure.figsize": (10, 5.5),
            "savefig.dpi": 300,
            "figure.facecolor": "none",
            "axes.facecolor": "none",
            "axes.edgecolor": COLOR_GRID,
            "axes.linewidth": 1.2,
            "axes.spines.top": False,
            "axes.spines.right": False,
            "axes.labelcolor": COLOR_TEXT,
            "axes.titlecolor": COLOR_TEXT,
            "axes.titlesize": 18,
            "axes.titleweight": "bold",
            "axes.labelsize": 14,
            "xtick.color": COLOR_TEXT,
            "ytick.color": COLOR_TEXT,
            "xtick.labelsize": 12,
            "ytick.labelsize": 12,
            "legend.fontsize": 12,
            "legend.facecolor": "#161d2b",
            "legend.edgecolor": COLOR_GRID,
            "legend.framealpha": 0.85,
            "text.color": COLOR_TEXT,
            "grid.color": COLOR_GRID,
            "grid.linestyle": "--",
            "grid.alpha": 0.4,
            "font.family": "DejaVu Sans",
        }
    )


def plot_27q_heavy_hex_topology(out_path: Path) -> None:
    """Render 27-qubit IBM Falcon Heavy-Hex coupling graph with transparent background."""
    topo = create_ibm_heavy_hex_27q(seed=42)
    pos: Dict[int, Tuple[float, float]] = {
        0: (0.0, 2.0), 1: (1.0, 2.0), 2: (2.0, 2.5), 3: (3.0, 2.5),
        4: (1.0, 1.0), 5: (4.0, 2.5), 6: (0.0, 0.0), 7: (1.0, 0.0),
        8: (5.0, 2.5), 9: (5.0, 3.5), 10: (2.5, 0.0), 11: (5.0, 1.5),
        12: (4.0, 0.0), 13: (4.5, 0.75), 14: (5.0, 0.5), 15: (4.0, -1.0),
        16: (6.5, 0.5), 17: (3.0, -2.0), 18: (4.0, -2.0), 19: (8.0, 0.5),
        20: (8.0, 1.5), 21: (5.5, -2.0), 22: (8.0, -0.5), 23: (6.5, -2.0),
        24: (7.5, -2.0), 25: (8.0, -1.5), 26: (9.0, -1.5),
    }

    fig, ax = plt.subplots(figsize=(10, 5.5))
    edges = list(topo.graph.edges())
    errors = np.array([topo.get_edge_error(u, v) * 100.0 for u, v in edges])

    cmap = plt.cm.RdYlGn_r
    norm = plt.Normalize(vmin=0.5, vmax=5.5)

    for (u, v), err_pct in zip(edges, errors):
        x1, y1 = pos[u]
        x2, y2 = pos[v]
        color = COLOR_BASIC if err_pct >= 3.0 else cmap(norm(err_pct))
        lw = 4.6 if err_pct >= 3.0 else 2.8
        ax.plot([x1, x2], [y1, y2], color=color, linewidth=lw, zorder=1, alpha=0.95)

    xs = [pos[i][0] for i in range(27)]
    ys = [pos[i][1] for i in range(27)]
    ax.scatter(
        xs, ys, s=500, facecolor="#161d2b", edgecolor=COLOR_SABRE, linewidth=2.2, zorder=3
    )
    for q in range(27):
        ax.text(
            pos[q][0], pos[q][1], f"Q{q}",
            ha="center", va="center", fontsize=9.5, fontweight="bold", color=COLOR_TEXT, zorder=4
        )

    sm = plt.cm.ScalarMappable(cmap=cmap, norm=norm)
    sm.set_array([])
    cbar = fig.colorbar(sm, ax=ax, fraction=0.032, pad=0.02)
    cbar.set_label("2Q Gate Error Rate (%)", color=COLOR_TEXT, fontsize=13)
    cbar.ax.yaxis.set_tick_params(color=COLOR_TEXT, labelsize=11)
    plt.setp(plt.getp(cbar.ax.axes, "yticklabels"), color=COLOR_TEXT)

    ax.set_title("IBM 27-Qubit Falcon Heavy-Hex & Heterogeneous Noise", pad=14)
    ax.axis("off")
    ax.set_aspect("equal")
    plt.savefig(out_path, bbox_inches="tight", transparent=True, dpi=300)
    plt.close(fig)


def plot_metric_vs_qubits(
    df: pd.DataFrame,
    metric_col: str,
    ylabel: str,
    title: str,
    out_path: Path,
    annotate_drop: bool = False,
) -> None:
    agg = df.groupby(["num_qubits", "router"])[metric_col].mean().reset_index()
    fig, ax = plt.subplots(figsize=(10, 5.5))

    order = [
        "BasicSwap(Python)",
        "BasicSwap(Qiskit)",
        "StochasticSwap(Python)",
        "StochasticSwap(Qiskit)",
        "Qiskit-SabreSwap",
        "SABRE(decay)",
        "NoiseAware-SABRE",
    ]
    present = [r for r in order if r in agg["router"].unique()]

    for router in present:
        grp = agg[agg["router"] == router].sort_values("num_qubits")
        color = ROUTER_COLORS.get(router, COLOR_TEXT)
        label = ROUTER_LABELS.get(router, router)
        lw = 3.2 if "SABRE" in router else 2.2
        ls = "-" if "SABRE" in router else "--"
        ax.plot(
            grp["num_qubits"],
            grp[metric_col],
            marker="o",
            markersize=8,
            linewidth=lw,
            linestyle=ls,
            color=color,
            label=label,
        )

    # Gold annotation arrow highlighting reduction at max qubit count
    if annotate_drop:
        max_q = int(agg["num_qubits"].max())
        basic_rows = agg[(agg["num_qubits"] == max_q) & (agg["router"].str.startswith("Basic"))]
        sabre_rows = agg[(agg["num_qubits"] == max_q) & (agg["router"] == "SABRE(decay)")]
        if not basic_rows.empty and not sabre_rows.empty:
            y_b = float(basic_rows[metric_col].iloc[0])
            y_s = float(sabre_rows[metric_col].iloc[0])
            if y_b > y_s > 0:
                pct = (1.0 - y_s / y_b) * 100.0
                ax.annotate(
                    f"-{pct:.0f}% vs Basic",
                    xy=(max_q, y_s),
                    xytext=(max_q - 6.5, (y_b + y_s) * 0.55),
                    color=COLOR_GOLD,
                    fontsize=13,
                    fontweight="bold",
                    arrowprops=dict(arrowstyle="->", color=COLOR_GOLD, lw=2.2),
                )

    ax.set_title(title, pad=14)
    ax.set_xlabel("Logical Qubits (n)")
    ax.set_ylabel(ylabel)
    ax.grid(True, linestyle="--", alpha=0.4, color=COLOR_GRID)
    ax.legend(loc="upper left")
    plt.savefig(out_path, bbox_inches="tight", transparent=True, dpi=300)
    plt.close(fig)


def plot_fidelity_comparison(df: pd.DataFrame, out_path: Path) -> None:
    """Plot Log-Fidelity vs Qubits with gold annotation highlighting Noise-Aware gain."""
    agg = df.groupby(["num_qubits", "router"])["log_fidelity"].mean().reset_index()
    fig, ax = plt.subplots(figsize=(10, 5.5))

    order = [
        "BasicSwap(Python)",
        "BasicSwap(Qiskit)",
        "StochasticSwap(Python)",
        "StochasticSwap(Qiskit)",
        "Qiskit-SabreSwap",
        "SABRE(decay)",
        "NoiseAware-SABRE",
    ]
    for router in order:
        if router not in agg["router"].unique():
            continue
        grp = agg[agg["router"] == router].sort_values("num_qubits")
        ax.plot(
            grp["num_qubits"],
            grp["log_fidelity"],
            marker="o",
            markersize=8,
            linewidth=3.2 if "SABRE" in router else 2.2,
            linestyle="-" if "SABRE" in router else "--",
            color=ROUTER_COLORS[router],
            label=ROUTER_LABELS[router],
        )

    # Highlight QFT-27 or max-qubit fidelity lift
    max_q = int(agg["num_qubits"].max())
    na_row = agg[(agg["num_qubits"] == max_q) & (agg["router"] == "NoiseAware-SABRE")]
    sb_row = agg[(agg["num_qubits"] == max_q) & (agg["router"] == "SABRE(decay)")]
    if not na_row.empty and not sb_row.empty:
        y_na = float(na_row["log_fidelity"].iloc[0])
        y_sb = float(sb_row["log_fidelity"].iloc[0])
        ax.annotate(
            "Higher Fidelity\n(Avoids Noisy Couplers)",
            xy=(max_q, y_na),
            xytext=(max_q - 10, max(y_na, y_sb) + 3.0),
            color=COLOR_GOLD,
            fontsize=12.5,
            fontweight="bold",
            arrowprops=dict(arrowstyle="->", color=COLOR_GOLD, lw=2.2),
        )

    ax.set_title("Estimated Log-Fidelity vs. Qubits (Higher = Better)", pad=14)
    ax.set_xlabel("Logical Qubits (n)")
    ax.set_ylabel("Mean Log-Fidelity  ln(F_est)")
    ax.grid(True, linestyle="--", alpha=0.4, color=COLOR_GRID)
    ax.legend(loc="lower left")
    plt.savefig(out_path, bbox_inches="tight", transparent=True, dpi=300)
    plt.close(fig)


def plot_ablation_decay(results_dir: Path, out_path: Path) -> None:
    """Plot Decay (delta) & Look-Ahead Weight (W) ablation in unified 3b1b style."""
    delta_csv = results_dir / "ablation_decay_27q.csv"
    w_csv = results_dir / "ablation_weight_27q.csv"

    if not delta_csv.exists() or not w_csv.exists():
        topo = create_ibm_heavy_hex_27q(seed=42)
        qft_ops = generate_benchmark_circuit("qft", num_qubits=20, seed=42)
        qaoa_ops = generate_benchmark_circuit("qaoa", num_qubits=27, seed=42)

        rows_d = []
        for bname, nq, ops in [("QFT-20", 20, qft_ops), ("QAOA-27", 27, qaoa_ops)]:
            for d in [0.0, 0.001, 0.005, 0.02, 0.05, 0.1]:
                res = SabreRouter(topo, decay_delta=d, num_trials=4, seed=42).route(ops, nq)
                rows_d.append({"benchmark": bname, "delta": d, "num_swaps": res.num_swaps, "routed_depth": res.routed_depth})
        pd.DataFrame(rows_d).to_csv(delta_csv, index=False)

        rows_w = []
        for bname, nq, ops in [("QFT-20", 20, qft_ops), ("QAOA-27", 27, qaoa_ops)]:
            for w in [0.0, 0.25, 0.5, 0.75, 0.95]:
                res = SabreRouter(topo, extended_set_weight=w, num_trials=4, seed=42).route(ops, nq)
                rows_w.append({"benchmark": bname, "weight_W": w, "num_swaps": res.num_swaps, "routed_depth": res.routed_depth})
        pd.DataFrame(rows_w).to_csv(w_csv, index=False)

    df_d = pd.read_csv(delta_csv)
    df_w = pd.read_csv(w_csv)

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(10, 5.5))

    for bname, col in [("QFT-20", COLOR_SABRE), ("QAOA-27", COLOR_NOISE_AWARE)]:
        sub = df_d[df_d["benchmark"] == bname]
        ax1.plot(
            [str(x) for x in sub["delta"]],
            sub["routed_depth"],
            marker="o",
            markersize=7.5,
            linewidth=2.8,
            color=col,
            label=bname,
        )
    ax1.set_title("Decay (δ) vs. Depth", fontsize=16, fontweight="bold", pad=10)
    ax1.set_xlabel("Decay Factor δ")
    ax1.set_ylabel("Routed Circuit Depth")
    ax1.grid(True, linestyle="--", alpha=0.4, color=COLOR_GRID)
    ax1.legend()

    for bname, col in [("QFT-20", COLOR_SABRE), ("QAOA-27", COLOR_NOISE_AWARE)]:
        sub = df_w[df_w["benchmark"] == bname]
        ax2.plot(
            sub["weight_W"],
            sub["num_swaps"],
            marker="s",
            markersize=7.5,
            linewidth=2.8,
            color=col,
            label=bname,
        )
    ax2.axvline(0.5, color=COLOR_GOLD, linestyle="--", linewidth=2.0, label="Default W=0.5")
    ax2.set_title("Look-Ahead (W) vs. SWAPs", fontsize=16, fontweight="bold", pad=10)
    ax2.set_xlabel("Extended Set Weight W")
    ax2.set_ylabel("Inserted SWAP Count")
    ax2.grid(True, linestyle="--", alpha=0.4, color=COLOR_GRID)
    ax2.legend()

    fig.suptitle("SABRE Parameter Ablation Study (IBM 27q Heavy-Hex)", fontsize=18, fontweight="bold", y=1.02)
    plt.tight_layout()
    plt.savefig(out_path, bbox_inches="tight", transparent=True, dpi=300)
    plt.close(fig)


def main() -> None:
    configure_3b1b_style()
    root = Path(__file__).resolve().parent.parent
    img_dir = root / "presentation_bundle" / "images"
    results_dir = root / "results"
    img_dir.mkdir(parents=True, exist_ok=True)
    results_dir.mkdir(parents=True, exist_ok=True)

    csv_path = results_dir / "benchmark_27q_presentation.csv"
    if csv_path.exists():
        df = pd.read_csv(csv_path)
    else:
        df = run_benchmark_suite(
            topology_name="ibm_heavy_hex_27q",
            benchmarks=("qft", "ghz", "qaoa", "random_entangling"),
            qubit_counts=(5, 10, 15, 20, 27),
            num_trials=4,
            seed=42,
            max_workers=max(1, os.cpu_count() or 2),
            output_csv=str(csv_path),
        )

    plot_27q_heavy_hex_topology(img_dir / "topology_27q_heavy_hex.png")
    plot_metric_vs_qubits(
        df,
        metric_col="num_swaps",
        ylabel="Mean Inserted SWAPs",
        title="Inserted SWAP Count vs. Qubits (IBM 27q Heavy-Hex)",
        out_path=img_dir / "exp_swaps_comparison.png",
        annotate_drop=True,
    )
    plot_metric_vs_qubits(
        df,
        metric_col="routed_depth",
        ylabel="Mean Routed Circuit Depth",
        title="Routed Circuit Depth vs. Qubits (IBM 27q Heavy-Hex)",
        out_path=img_dir / "exp_depth_comparison.png",
        annotate_drop=True,
    )
    plot_fidelity_comparison(df, img_dir / "exp_fidelity_comparison.png")
    plot_ablation_decay(results_dir, img_dir / "exp_ablation_decay.png")
    print("Re-exported all 3b1b transparent charts (300 DPI) to:", img_dir)


if __name__ == "__main__":
    main()
