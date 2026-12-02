"""Render three 3Blue1Brown-style Manim animations for the AQC_final presentation.

Exports 1080p 30fps MP4 files directly into ``presentation_bundle/videos/``:
    1. ``01_sabre_formula_sync.mp4`` (~35s): Synchronized SABRE heuristic formula
       with Front Layer (Blue), Extended Set look-ahead (Orange), and SWAP scoring.
    2. ``02_noise_space_warp.mp4`` (~18s): Physical space-warping visualization of
       Noise-Aware SABRE routing around high-error red hotspot couplers.
    3. ``03_superconducting_vs_neutral_atom.mp4`` (~15s): Split-screen comparison
       between superconducting SWAP chains and 2026 neutral-atom optical tweezers.

Usage:
    python scripts/render_3b1b_animations.py
"""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
from pathlib import Path

from manim import (
    BLUE_C,
    DOWN,
    GREEN_C,
    LEFT,
    ORANGE,
    PURPLE_C,
    RED_C,
    RIGHT,
    UP,
    WHITE,
    ArcBetweenPoints,
    Arrow,
    Circle,
    Create,
    CubicBezier,
    DashedLine,
    DoubleArrow,
    FadeIn,
    FadeOut,
    Indicate,
    Line,
    MoveAlongPath,
    ReplacementTransform,
    RoundedRectangle,
    Scene,
    SurroundingRectangle,
    Text,
    Transform,
    VGroup,
    Write,
    config,
)
import numpy as np

# 3Blue1Brown dark palette
BG_HEX = "#0f141e"
PANEL_HEX = "#161d2b"
BORDER_HEX = "#2a3548"
BLUE_3B1B = "#58c4dd"
ORANGE_3B1B = "#ff9f43"
GREEN_3B1B = "#4ade80"
RED_3B1B = "#ff5c5c"
PURPLE_3B1B = "#c084fc"
MUTED_HEX = "#9aa7bd"
TWEEZER_GREEN = "#86efac"

FONT_MAIN = "DejaVu Sans"


def _make_node(
    label: str,
    pos: np.ndarray,
    radius: float = 0.34,
    stroke_color: str = BLUE_3B1B,
    fill_color: str = "#1e293b",
) -> VGroup:
    circle = Circle(
        radius=radius,
        color=stroke_color,
        fill_color=fill_color,
        fill_opacity=1.0,
        stroke_width=3.5,
    )
    txt = Text(label, font=FONT_MAIN, font_size=22, weight="BOLD", color=WHITE)
    grp = VGroup(circle, txt)
    grp.move_to(pos)
    return grp


# ---------------------------------------------------------------------------
# Animation 1: SABRE Formula & Graph Synchronized Highlighting (~35s)
# ---------------------------------------------------------------------------


class SabreFormulaSync(Scene):
    """Synchronize SABRE Eq. (2) color blocks with Task Queue & Chip Graph."""

    def construct(self) -> None:
        self.camera.background_color = BG_HEX

        # Header
        title = Text(
            "SABRE Heuristic Search: Live Formula Sync",
            font=FONT_MAIN,
            font_size=30,
            weight="BOLD",
            color=WHITE,
        ).to_edge(UP, buff=0.28)

        # ---- Top-Left: Task Queue (musical-note style gate pills) ----
        queue_panel = RoundedRectangle(
            corner_radius=0.18,
            width=4.5,
            height=4.35,
            color=BORDER_HEX,
            fill_color=PANEL_HEX,
            fill_opacity=0.95,
            stroke_width=2,
        ).move_to(LEFT * 4.15 + UP * 0.6)

        queue_title = Text(
            "Task Queue (Circuit DAG)",
            font=FONT_MAIN,
            font_size=20,
            weight="BOLD",
            color=MUTED_HEX,
        ).next_to(queue_panel.get_top(), DOWN, buff=0.18)

        gate_specs = [
            ("CNOT(q0, q4)", "Front F", BLUE_3B1B),
            ("CNOT(q2, q5)", "Front F", BLUE_3B1B),
            ("CNOT(q1, q4)", "Next E", ORANGE_3B1B),
            ("CNOT(q0, q5)", "Next E", ORANGE_3B1B),
            ("CNOT(q2, q3)", "Next E", ORANGE_3B1B),
        ]
        gate_pills = VGroup()
        for idx, (g_str, tag_str, tag_col) in enumerate(gate_specs):
            pill_bg = RoundedRectangle(
                corner_radius=0.12,
                width=3.9,
                height=0.58,
                color=BORDER_HEX,
                fill_color="#1e293b",
                fill_opacity=1.0,
                stroke_width=2,
            )
            g_txt = Text(g_str, font=FONT_MAIN, font_size=18, weight="BOLD", color=WHITE)
            g_txt.align_to(pill_bg.get_left() + RIGHT * 0.22, LEFT)
            badge_bg = RoundedRectangle(
                corner_radius=0.08,
                width=1.15,
                height=0.34,
                color=tag_col,
                fill_color=tag_col,
                fill_opacity=0.22,
                stroke_width=1.5,
            )
            badge_txt = Text(tag_str, font=FONT_MAIN, font_size=13, weight="BOLD", color=tag_col)
            badge = VGroup(badge_bg, badge_txt).align_to(pill_bg.get_right() + LEFT * 0.16, RIGHT)
            pill = VGroup(pill_bg, g_txt, badge)
            gate_pills.add(pill)

        gate_pills.arrange(DOWN, buff=0.14).next_to(queue_title, DOWN, buff=0.2)

        # ---- Top-Right: 2x3 Quantum Chip Coupling Graph ----
        chip_panel = RoundedRectangle(
            corner_radius=0.18,
            width=7.5,
            height=4.35,
            color=BORDER_HEX,
            fill_color=PANEL_HEX,
            fill_opacity=0.95,
            stroke_width=2,
        ).move_to(RIGHT * 2.35 + UP * 0.6)

        chip_title = Text(
            "Quantum Chip Seats (Physical Couplers)",
            font=FONT_MAIN,
            font_size=20,
            weight="BOLD",
            color=MUTED_HEX,
        ).next_to(chip_panel.get_top(), DOWN, buff=0.18)

        # 2x3 grid coordinates inside chip_panel
        grid_coords = {
            0: chip_panel.get_center() + LEFT * 2.1 + UP * 0.65,
            1: chip_panel.get_center() + UP * 0.65,
            2: chip_panel.get_center() + RIGHT * 2.1 + UP * 0.65,
            3: chip_panel.get_center() + LEFT * 2.1 + DOWN * 1.05,
            4: chip_panel.get_center() + DOWN * 1.05,
            5: chip_panel.get_center() + RIGHT * 2.1 + DOWN * 1.05,
        }
        chip_edges_idx = [(0, 1), (1, 2), (3, 4), (4, 5), (0, 3), (1, 4), (2, 5)]
        chip_edges = VGroup(
            *[
                Line(grid_coords[u], grid_coords[v], color="#475569", stroke_width=5)
                for u, v in chip_edges_idx
            ]
        )

        # Seat index captions
        seat_labels = VGroup(
            *[
                Text(f"Seat Q{i}", font=FONT_MAIN, font_size=13, color=MUTED_HEX).next_to(
                    grid_coords[i], DOWN if i >= 3 else UP, buff=0.42
                )
                for i in range(6)
            ]
        )

        # Logical qubits seated: Q0:q0, Q1:q1, Q2:q2, Q3:q3, Q4:q5, Q5:q4
        init_map = {0: "q0", 1: "q1", 2: "q2", 3: "q3", 4: "q5", 5: "q4"}
        q_nodes = {
            name: _make_node(name, grid_coords[seat], radius=0.35, stroke_color="#64748b")
            for seat, name in init_map.items()
        }
        nodes_group = VGroup(*q_nodes.values())

        # ---- Bottom: Persistent Color-Coded SABRE Formula Bar ----
        formula_bar = RoundedRectangle(
            corner_radius=0.16,
            width=12.6,
            height=1.62,
            color=BORDER_HEX,
            fill_color="#111722",
            fill_opacity=0.98,
            stroke_width=2.5,
        ).to_edge(DOWN, buff=0.26)

        h_eq = Text("H =", font=FONT_MAIN, font_size=26, weight="BOLD", color=WHITE)

        decay_box_bg = RoundedRectangle(
            corner_radius=0.1,
            width=1.85,
            height=0.88,
            color=PURPLE_3B1B,
            fill_color=PURPLE_3B1B,
            fill_opacity=0.14,
            stroke_width=2,
        )
        decay_txt = Text("max(decay)", font=FONT_MAIN, font_size=18, weight="BOLD", color=PURPLE_3B1B)
        decay_sub = Text("anti-loop", font=FONT_MAIN, font_size=12, color=MUTED_HEX)
        decay_box = VGroup(decay_box_bg, VGroup(decay_txt, decay_sub).arrange(DOWN, buff=0.04))

        times_txt = Text("×  [", font=FONT_MAIN, font_size=24, color=WHITE)

        front_box_bg = RoundedRectangle(
            corner_radius=0.1,
            width=3.65,
            height=1.08,
            color=BLUE_3B1B,
            fill_color=BLUE_3B1B,
            fill_opacity=0.14,
            stroke_width=2.5,
        )
        front_f_txt = Text("(1 / |F|) Σ  D(Front)", font=FONT_MAIN, font_size=20, weight="BOLD", color=BLUE_3B1B)
        front_sub = Text("Current Tasks (NOW)", font=FONT_MAIN, font_size=13, color=BLUE_3B1B)
        front_box = VGroup(front_box_bg, VGroup(front_f_txt, front_sub).arrange(DOWN, buff=0.06))

        plus_txt = Text("+", font=FONT_MAIN, font_size=26, weight="BOLD", color=WHITE)

        ext_box_bg = RoundedRectangle(
            corner_radius=0.1,
            width=4.05,
            height=1.08,
            color=ORANGE_3B1B,
            fill_color=ORANGE_3B1B,
            fill_opacity=0.14,
            stroke_width=2.5,
        )
        ext_f_txt = Text("W · (1 / |E|) Σ  D(Next)", font=FONT_MAIN, font_size=20, weight="BOLD", color=ORANGE_3B1B)
        ext_sub = Text("Look-Ahead 3 Steps (W = 0.5)", font=FONT_MAIN, font_size=13, color=ORANGE_3B1B)
        ext_box = VGroup(ext_box_bg, VGroup(ext_f_txt, ext_sub).arrange(DOWN, buff=0.06))

        close_txt = Text("]", font=FONT_MAIN, font_size=24, color=WHITE)

        formula_row = VGroup(
            h_eq, decay_box, times_txt, front_box, plus_txt, ext_box, close_txt
        ).arrange(RIGHT, buff=0.18).move_to(formula_bar.get_center())

        # =========================================================
        # Scene Timeline (~35 seconds total)
        # =========================================================

        # [0-5s] Intro layout
        self.play(Write(title), run_time=1.0)
        self.play(
            FadeIn(queue_panel),
            FadeIn(queue_title),
            FadeIn(chip_panel),
            FadeIn(chip_title),
            Create(chip_edges),
            FadeIn(seat_labels),
            FadeIn(nodes_group),
            run_time=1.8,
        )
        self.play(FadeIn(gate_pills, lag_ratio=0.12), FadeIn(formula_bar), FadeIn(formula_row), run_time=1.6)
        self.wait(0.8)

        # [5-13.5s] BLUE SYNC: Front Layer (Current Tasks)
        front_focus_q = SurroundingRectangle(
            VGroup(gate_pills[0], gate_pills[1]), color=BLUE_3B1B, buff=0.08, stroke_width=3
        )
        front_focus_f = SurroundingRectangle(front_box, color=BLUE_3B1B, buff=0.06, stroke_width=4)

        arc_f1 = ArcBetweenPoints(
            q_nodes["q0"].get_center(), q_nodes["q4"].get_center(), angle=-0.35, color=BLUE_3B1B, stroke_width=5
        )
        lbl_f1 = Text("D = 3", font=FONT_MAIN, font_size=18, weight="BOLD", color=BLUE_3B1B).move_to(
            arc_f1.point_from_proportion(0.5) + UP * 0.25
        )
        arc_f2 = ArcBetweenPoints(
            q_nodes["q2"].get_center(), q_nodes["q5"].get_center(), angle=0.35, color=BLUE_3B1B, stroke_width=5
        )
        lbl_f2 = Text("D = 2", font=FONT_MAIN, font_size=18, weight="BOLD", color=BLUE_3B1B).move_to(
            arc_f2.point_from_proportion(0.5) + DOWN * 0.28
        )

        blue_calc = Text(
            "Front Cost = (3 + 2) / 2 = 2.50",
            font=FONT_MAIN,
            font_size=18,
            weight="BOLD",
            color=BLUE_3B1B,
        ).next_to(chip_panel.get_bottom(), UP, buff=0.18)

        self.play(
            Create(front_focus_q),
            Create(front_focus_f),
            q_nodes["q0"][0].animate.set_stroke(BLUE_3B1B, width=5),
            q_nodes["q4"][0].animate.set_stroke(BLUE_3B1B, width=5),
            q_nodes["q2"][0].animate.set_stroke(BLUE_3B1B, width=5),
            q_nodes["q5"][0].animate.set_stroke(BLUE_3B1B, width=5),
            run_time=1.2,
        )
        self.play(Create(arc_f1), FadeIn(lbl_f1), Create(arc_f2), FadeIn(lbl_f2), run_time=1.5)
        self.play(Write(blue_calc), Indicate(front_box, color=BLUE_3B1B), run_time=1.4)
        self.wait(3.2)

        # Fade blue arcs before orange sync
        self.play(
            FadeOut(arc_f1),
            FadeOut(lbl_f1),
            FadeOut(arc_f2),
            FadeOut(lbl_f2),
            FadeOut(front_focus_q),
            FadeOut(front_focus_f),
            FadeOut(blue_calc),
            run_time=0.8,
        )

        # [13.5-21.5s] ORANGE SYNC: Extended Set (Look-Ahead 3 Steps)
        ext_focus_q = SurroundingRectangle(
            VGroup(gate_pills[2], gate_pills[3], gate_pills[4]), color=ORANGE_3B1B, buff=0.08, stroke_width=3
        )
        ext_focus_f = SurroundingRectangle(ext_box, color=ORANGE_3B1B, buff=0.06, stroke_width=4)

        arc_e1 = DashedLine(
            q_nodes["q1"].get_center(), q_nodes["q4"].get_center(), color=ORANGE_3B1B, stroke_width=4
        )
        arc_e2 = DashedLine(
            q_nodes["q0"].get_center(), q_nodes["q5"].get_center(), color=ORANGE_3B1B, stroke_width=4
        )
        arc_e3 = DashedLine(
            q_nodes["q2"].get_center(), q_nodes["q3"].get_center(), color=ORANGE_3B1B, stroke_width=4
        )
        orange_calc = Text(
            "Look-Ahead = 0.5 × (2 + 2 + 3) / 3 = 1.17   →   H = 3.67",
            font=FONT_MAIN,
            font_size=17,
            weight="BOLD",
            color=ORANGE_3B1B,
        ).next_to(chip_panel.get_bottom(), UP, buff=0.18)

        self.play(
            Create(ext_focus_q),
            Create(ext_focus_f),
            q_nodes["q1"][0].animate.set_stroke(ORANGE_3B1B, width=5),
            q_nodes["q3"][0].animate.set_stroke(ORANGE_3B1B, width=5),
            run_time=1.1,
        )
        self.play(Create(arc_e1), Create(arc_e2), Create(arc_e3), run_time=1.4)
        self.play(Write(orange_calc), Indicate(ext_box, color=ORANGE_3B1B), run_time=1.4)
        self.wait(3.0)

        self.play(
            FadeOut(arc_e1),
            FadeOut(arc_e2),
            FadeOut(arc_e3),
            FadeOut(ext_focus_q),
            FadeOut(ext_focus_f),
            FadeOut(orange_calc),
            run_time=0.8,
        )

        # [21.5-30.5s] Candidate SWAP Evaluation & Smooth Swap Execution
        swap_banner = Text(
            "Evaluate Candidate SWAPs:   SWAP(Q1, Q4) → H = 2.50 (Best!)   |   SWAP(Q0, Q3) → H = 3.17",
            font=FONT_MAIN,
            font_size=16,
            weight="BOLD",
            color=GREEN_3B1B,
        ).next_to(chip_panel.get_bottom(), UP, buff=0.18)

        cand_edge = Line(grid_coords[1], grid_coords[4], color=GREEN_3B1B, stroke_width=8)
        self.play(Create(cand_edge), Write(swap_banner), run_time=1.4)
        self.wait(1.6)

        # Smoothly swap q1 (at Q1) and q5 (at Q4)
        p_q1 = q_nodes["q1"].get_center()
        p_q5 = q_nodes["q5"].get_center()
        path_1_to_4 = ArcBetweenPoints(p_q1, p_q5, angle=0.65)
        path_4_to_1 = ArcBetweenPoints(p_q5, p_q1, angle=0.65)

        self.play(
            MoveAlongPath(q_nodes["q1"], path_1_to_4),
            MoveAlongPath(q_nodes["q5"], path_4_to_1),
            run_time=2.2,
        )
        self.play(FadeOut(cand_edge), run_time=0.5)

        # [30.5-35s] Now CNOT(q2, q5) is adjacent on Q2-Q1 -> Execute!
        exec_edge = Line(grid_coords[1], grid_coords[2], color=GREEN_3B1B, stroke_width=8)
        exec_msg = Text(
            "CNOT(q2, q5) is now adjacent on Q1–Q2  →  EXECUTED!",
            font=FONT_MAIN,
            font_size=18,
            weight="BOLD",
            color=GREEN_3B1B,
        ).next_to(chip_panel.get_bottom(), UP, buff=0.18)

        self.play(
            ReplacementTransform(swap_banner, exec_msg),
            Create(exec_edge),
            q_nodes["q2"][0].animate.set_stroke(GREEN_3B1B, width=5),
            q_nodes["q5"][0].animate.set_stroke(GREEN_3B1B, width=5),
            gate_pills[1][0].animate.set_stroke(GREEN_3B1B, width=4),
            run_time=1.5,
        )
        self.play(Indicate(gate_pills[1], color=GREEN_3B1B), run_time=1.0)
        self.wait(2.5)


# ---------------------------------------------------------------------------
# Animation 2: Noise-Aware Space Warping (~18s)
# ---------------------------------------------------------------------------


class NoiseSpaceWarp(Scene):
    """Visualize edge error rates as physical space distortion (Noise-Aware SABRE)."""

    def construct(self) -> None:
        self.camera.background_color = BG_HEX

        title = Text(
            "Noise-Aware SABRE: Warping Space by Error Rate",
            font=FONT_MAIN,
            font_size=30,
            weight="BOLD",
            color=WHITE,
        ).to_edge(UP, buff=0.32)

        subtitle = Text(
            "Standard SABRE sees hops only  →  picks the shortest geometric line",
            font=FONT_MAIN,
            font_size=19,
            color=MUTED_HEX,
        ).next_to(title, DOWN, buff=0.18)

        # 3x3 uniform grid positions
        xs = [-3.2, 0.0, 3.2]
        ys = [1.55, 0.0, -1.55]
        coords = {}
        idx = 0
        for r in range(3):
            for c in range(3):
                coords[idx] = np.array([xs[c], ys[r], 0.0])
                idx += 1

        grid_edges_idx = [
            (0, 1), (1, 2),
            (3, 4), (4, 5),
            (6, 7), (7, 8),
            (0, 3), (3, 6),
            (1, 4), (4, 7),
            (2, 5), (5, 8),
        ]

        edges_map = {}
        for u, v in grid_edges_idx:
            edges_map[(u, v)] = Line(coords[u], coords[v], color="#475569", stroke_width=4)

        nodes_map = {}
        for i in range(9):
            lbl = "qA" if i == 3 else ("qB" if i == 5 else f"Q{i}")
            col = BLUE_3B1B if i == 3 else (ORANGE_3B1B if i == 5 else "#64748b")
            nodes_map[i] = _make_node(lbl, coords[i], radius=0.36, stroke_color=col)

        self.play(Write(title), FadeIn(subtitle), run_time=1.2)
        self.play(
            Create(VGroup(*edges_map.values())),
            FadeIn(VGroup(*nodes_map.values())),
            run_time=1.4,
        )

        # Step 1: Standard SABRE geometric shortest path (Q3 -> Q4 -> Q5)
        std_path = VGroup(
            Line(coords[3], coords[4], color=GREEN_3B1B, stroke_width=8),
            Line(coords[4], coords[5], color=GREEN_3B1B, stroke_width=8),
        )
        std_badge = Text(
            "Standard SABRE: 2 hops (Q3 → Q4 → Q5)",
            font=FONT_MAIN,
            font_size=20,
            weight="BOLD",
            color=GREEN_3B1B,
        ).to_edge(DOWN, buff=0.36)

        self.play(Create(std_path), FadeIn(std_badge), run_time=1.4)
        self.wait(1.2)

        # Step 2: Reveal hardware noise hotspot on Q3-Q4 and Q4-Q5
        noise_sub = Text(
            "Overlay Real Hardware Noise: Middle couplers are 5.2% Error Hotspots!",
            font=FONT_MAIN,
            font_size=19,
            weight="BOLD",
            color=RED_3B1B,
        ).next_to(title, DOWN, buff=0.18)

        hot_err_1 = Text("ε = 5.2%", font=FONT_MAIN, font_size=16, weight="BOLD", color=RED_3B1B).move_to(
            (coords[3] + coords[4]) / 2 + UP * 0.3
        )
        hot_err_2 = Text("ε = 5.2%", font=FONT_MAIN, font_size=16, weight="BOLD", color=RED_3B1B).move_to(
            (coords[4] + coords[5]) / 2 + UP * 0.3
        )
        clean_err = Text("Top highway: ε = 0.6%", font=FONT_MAIN, font_size=16, weight="BOLD", color=GREEN_3B1B).move_to(
            coords[1] + UP * 0.62
        )

        self.play(
            ReplacementTransform(subtitle, noise_sub),
            edges_map[(3, 4)].animate.set_color(RED_3B1B).set_stroke(width=8),
            edges_map[(4, 5)].animate.set_color(RED_3B1B).set_stroke(width=8),
            FadeOut(std_path),
            FadeIn(hot_err_1),
            FadeIn(hot_err_2),
            FadeIn(clean_err),
            run_time=1.5,
        )
        self.wait(1.0)

        # Step 3: Physical SPACE WARP! Stretch Q4 downward so red edges become huge!
        warp_sub = Text(
            "Noise-Weighted Metric  w = -ln(1 - ε): High-error roads stretch physically!",
            font=FONT_MAIN,
            font_size=19,
            weight="BOLD",
            color=ORANGE_3B1B,
        ).next_to(title, DOWN, buff=0.18)

        warped_q4 = coords[4] + DOWN * 1.95
        warped_q7 = coords[7] + DOWN * 1.15

        new_e_34 = Line(coords[3], warped_q4, color=RED_3B1B, stroke_width=8)
        new_e_45 = Line(warped_q4, coords[5], color=RED_3B1B, stroke_width=8)
        new_e_14 = Line(coords[1], warped_q4, color="#64748b", stroke_width=3)
        new_e_47 = Line(warped_q4, warped_q7, color="#64748b", stroke_width=3)
        new_e_67 = Line(coords[6], warped_q7, color="#475569", stroke_width=4)
        new_e_78 = Line(warped_q7, coords[8], color="#475569", stroke_width=4)

        self.play(
            ReplacementTransform(noise_sub, warp_sub),
            nodes_map[4].animate.move_to(warped_q4),
            nodes_map[7].animate.move_to(warped_q7),
            nodes_map[4][0].animate.set_stroke(RED_3B1B, width=4),
            Transform(edges_map[(3, 4)], new_e_34),
            Transform(edges_map[(4, 5)], new_e_45),
            Transform(edges_map[(1, 4)], new_e_14),
            Transform(edges_map[(4, 7)], new_e_47),
            Transform(edges_map[(6, 7)], new_e_67),
            Transform(edges_map[(7, 8)], new_e_78),
            hot_err_1.animate.move_to((coords[3] + warped_q4) / 2 + LEFT * 0.72),
            hot_err_2.animate.move_to((warped_q4 + coords[5]) / 2 + RIGHT * 0.72),
            run_time=2.4,
        )
        self.wait(1.0)

        # Step 4: Green path gracefully curves around the red canyon via Q3->Q0->Q1->Q2->Q5
        detour_path = VGroup(
            Line(coords[3], coords[0], color=GREEN_3B1B, stroke_width=8),
            Line(coords[0], coords[1], color=GREEN_3B1B, stroke_width=8),
            Line(coords[1], coords[2], color=GREEN_3B1B, stroke_width=8),
            Line(coords[2], coords[5], color=GREEN_3B1B, stroke_width=8),
        )
        result_badge = Text(
            "Noise-Aware SABRE detours cleanly  →  Estimated Fidelity: 73% → 91% (+18%)",
            font=FONT_MAIN,
            font_size=19,
            weight="BOLD",
            color=GREEN_3B1B,
        ).to_edge(DOWN, buff=0.36)

        self.play(
            Create(detour_path),
            ReplacementTransform(std_badge, result_badge),
            run_time=2.2,
        )
        self.play(Indicate(detour_path, color=GREEN_3B1B), run_time=1.0)
        self.wait(2.5)


# ---------------------------------------------------------------------------
# Animation 3: Superconducting SWAPs vs. 2026 Neutral-Atom Optical Tweezers (~15s)
# ---------------------------------------------------------------------------


class SuperconductingVsNeutralAtom(Scene):
    """Split-screen contrast between fixed-seat SWAP routing and optical tweezers."""

    def construct(self) -> None:
        self.camera.background_color = BG_HEX

        divider = DashedLine(UP * 3.6, DOWN * 3.6, color=BORDER_HEX, stroke_width=3)

        left_title = Text(
            "Superconducting QPU (Fixed Seats)",
            font=FONT_MAIN,
            font_size=22,
            weight="BOLD",
            color=BLUE_3B1B,
        ).move_to(LEFT * 3.55 + UP * 3.25)

        right_title = Text(
            "2026 Neutral Atom (Optical Tweezers)",
            font=FONT_MAIN,
            font_size=22,
            weight="BOLD",
            color=GREEN_3B1B,
        ).move_to(RIGHT * 3.55 + UP * 3.25)

        # Build 3x3 grids on left and right
        def build_grid(center_x: float, draw_couplers: bool):
            xs = [center_x - 1.75, center_x, center_x + 1.75]
            ys = [1.5, 0.0, -1.5]
            pts = {}
            idx = 0
            for r in range(3):
                for c in range(3):
                    pts[idx] = np.array([xs[c], ys[r], 0.0])
                    idx += 1

            bg_lines = VGroup()
            if draw_couplers:
                for u, v in [
                    (0, 1), (1, 2), (3, 4), (4, 5), (6, 7), (7, 8),
                    (0, 3), (3, 6), (1, 4), (4, 7), (2, 5), (5, 8),
                ]:
                    bg_lines.add(Line(pts[u], pts[v], color="#475569", stroke_width=4))
            else:
                # Subtle optical lattice trap sites
                for p in pts.values():
                    bg_lines.add(
                        Circle(radius=0.42, color="#1f2d3d", stroke_width=1.5).move_to(p)
                    )

            nodes = {}
            for i in range(9):
                if i == 6:
                    lbl, col = "qA", BLUE_3B1B
                elif i == 2:
                    lbl, col = "qB", ORANGE_3B1B
                else:
                    lbl, col = f"q{i}", "#64748b"
                nodes[i] = _make_node(lbl, pts[i], radius=0.31, stroke_color=col)
            return pts, bg_lines, nodes

        l_pts, l_bg, l_nodes = build_grid(-3.55, draw_couplers=True)
        r_pts, r_bg, r_nodes = build_grid(3.55, draw_couplers=False)

        l_counter = Text(
            "Inserted SWAPs: 0  (0 extra CNOTs)",
            font=FONT_MAIN,
            font_size=18,
            weight="BOLD",
            color=MUTED_HEX,
        ).move_to(LEFT * 3.55 + DOWN * 2.85)

        r_counter = Text(
            "Inserted SWAPs: 0  (Free-Space Move)",
            font=FONT_MAIN,
            font_size=18,
            weight="BOLD",
            color=GREEN_3B1B,
        ).move_to(RIGHT * 3.55 + DOWN * 2.85)

        self.play(
            Create(divider),
            Write(left_title),
            Write(right_title),
            FadeIn(l_bg),
            FadeIn(r_bg),
            FadeIn(VGroup(*l_nodes.values())),
            FadeIn(VGroup(*r_nodes.values())),
            FadeIn(l_counter),
            FadeIn(r_counter),
            run_time=1.8,
        )
        self.wait(0.6)

        # ---- Right Side: Pale-Green Optical Tweezer grabs qA and glides smoothly ----
        tweezer = Circle(
            radius=0.44,
            color=TWEEZER_GREEN,
            fill_color=TWEEZER_GREEN,
            fill_opacity=0.22,
            stroke_width=4,
        ).move_to(r_pts[6])

        # Smooth curved path through free space from bottom-left (6) to next to qB (2)
        target_spot = r_pts[2] + LEFT * 0.85
        glide_curve = CubicBezier(
            r_pts[6],
            r_pts[6] + UP * 1.4 + RIGHT * 0.5,
            target_spot + DOWN * 0.4 + LEFT * 1.0,
            target_spot,
        )

        self.play(FadeIn(tweezer, scale=1.4), run_time=0.7)

        # ---- Simultaneous: Left does 3 SWAPs step-by-step while Right glides directly ----
        # SWAP 1: qA (at 6) <-> q7 (at 7)
        c1 = Text("Inserted SWAPs: 1  (+3 CNOTs)", font=FONT_MAIN, font_size=18, weight="BOLD", color=ORANGE_3B1B).move_to(l_counter)
        self.play(
            MoveAlongPath(l_nodes[6], ArcBetweenPoints(l_pts[6], l_pts[7], angle=0.6)),
            MoveAlongPath(l_nodes[7], ArcBetweenPoints(l_pts[7], l_pts[6], angle=0.6)),
            ReplacementTransform(l_counter, c1),
            MoveAlongPath(VGroup(r_nodes[6], tweezer), glide_curve),
            run_time=2.6,
        )

        # Right side already arrived! Entangle qA & qB on right while left keeps swapping!
        r_entangle = Line(target_spot, r_pts[2], color=GREEN_3B1B, stroke_width=7)
        r_done = Text(
            "Done! 0 SWAPs — Optical Tweezer Direct CZ",
            font=FONT_MAIN,
            font_size=18,
            weight="BOLD",
            color=GREEN_3B1B,
        ).move_to(r_counter)

        # SWAP 2: qA (at 7) <-> q4 (at 4)
        c2 = Text("Inserted SWAPs: 2  (+6 CNOTs)", font=FONT_MAIN, font_size=18, weight="BOLD", color=ORANGE_3B1B).move_to(c1)
        self.play(
            MoveAlongPath(l_nodes[6], ArcBetweenPoints(l_pts[7], l_pts[4], angle=0.6)),
            MoveAlongPath(l_nodes[4], ArcBetweenPoints(l_pts[4], l_pts[7], angle=0.6)),
            ReplacementTransform(c1, c2),
            Create(r_entangle),
            ReplacementTransform(r_counter, r_done),
            run_time=2.2,
        )

        # SWAP 3: qA (at 4) <-> q1 (at 1) -> now adjacent to qB at 2
        c3 = Text("Inserted SWAPs: 3  (+9 CNOTs!)", font=FONT_MAIN, font_size=18, weight="BOLD", color=RED_3B1B).move_to(c2)
        self.play(
            MoveAlongPath(l_nodes[6], ArcBetweenPoints(l_pts[4], l_pts[1], angle=0.6)),
            MoveAlongPath(l_nodes[1], ArcBetweenPoints(l_pts[1], l_pts[4], angle=0.6)),
            ReplacementTransform(c2, c3),
            run_time=2.2,
        )

        l_entangle = Line(l_pts[1], l_pts[2], color=BLUE_3B1B, stroke_width=7)
        self.play(
            Create(l_entangle),
            Indicate(r_entangle, color=GREEN_3B1B),
            run_time=1.3,
        )
        self.wait(2.5)


# ---------------------------------------------------------------------------
# Standalone Render Orchestrator
# ---------------------------------------------------------------------------


def _ensure_ffmpeg_on_path(project_root: Path) -> None:
    """Ensure ``ffmpeg`` is discoverable by Manim (uses imageio-ffmpeg fallback)."""
    if shutil.which("ffmpeg") is not None:
        return
    try:
        import imageio_ffmpeg

        ffmpeg_src = Path(imageio_ffmpeg.get_ffmpeg_exe())
        shim_dir = project_root / ".manim_bin"
        shim_dir.mkdir(exist_ok=True)
        shim_exe = shim_dir / ("ffmpeg.exe" if os.name == "nt" else "ffmpeg")
        if not shim_exe.exists():
            shutil.copy2(ffmpeg_src, shim_exe)
        os.environ["PATH"] = str(shim_dir) + os.pathsep + os.environ.get("PATH", "")
    except Exception as exc:  # pragma: no cover
        raise RuntimeError(
            "FFmpeg not found on PATH and imageio-ffmpeg fallback failed. "
            "Install FFmpeg or run `pip install imageio-ffmpeg`."
        ) from exc


def render_all() -> None:
    project_root = Path(__file__).resolve().parent.parent
    _ensure_ffmpeg_on_path(project_root)

    out_dir = project_root / "presentation_bundle" / "videos"
    out_dir.mkdir(parents=True, exist_ok=True)
    media_dir = project_root / ".manim_media"

    scenes = [
        ("SabreFormulaSync", "01_sabre_formula_sync.mp4"),
        ("NoiseSpaceWarp", "02_noise_space_warp.mp4"),
        ("SuperconductingVsNeutralAtom", "03_superconducting_vs_neutral_atom.mp4"),
    ]

    script_path = Path(__file__).resolve()
    for scene_cls, out_name in scenes:
        print(f"\n=== Rendering {scene_cls} -> {out_name} (1080p, 30fps) ===")
        cmd = [
            sys.executable,
            "-m",
            "manim",
            "--format=mp4",
            "--resolution=1920,1080",
            "--fps=30",
            f"--media_dir={media_dir}",
            f"--output_file={out_name}",
            str(script_path),
            scene_cls,
        ]
        subprocess.run(cmd, check=True)

        # Locate rendered mp4 inside media_dir and copy into presentation_bundle/videos/
        matches = list(media_dir.rglob(out_name))
        if not matches:
            raise FileNotFoundError(f"Expected rendered video {out_name} in {media_dir}")
        shutil.copy2(matches[0], out_dir / out_name)
        print(f"Exported: {out_dir / out_name}")


if __name__ == "__main__":
    render_all()
