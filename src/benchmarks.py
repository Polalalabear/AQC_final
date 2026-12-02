"""Standard quantum benchmark suite and parallel evaluation pipeline.

Generates standard benchmark circuits (QFT, GHZ, Grover, QAOA, and random
two-qubit entangling circuits) spanning 5 to 127 qubits, and runs parallel
comparisons across:
    - ``basic``: Greedy shortest-path BasicSwap (Qiskit BasicSwap if available,
      else pure-Python shortest-path BasicSwap).
    - ``stochastic``: Randomized layered StochasticSwap (Qiskit StochasticSwap
      if available, else pure-Python stochastic SWAP search).
    - ``qiskit_sabre``: Qiskit built-in ``SabreLayout`` + ``SabreSwap`` pass
      manager (requires ``qiskit>=1.2``).
    - ``sabre``: Pure-Python / NetworkX reproduction of SABRE (Li et al., ASPLOS '19).
    - ``noise_aware_sabre``: Noise-Aware SABRE using ``D_noise`` and fidelity
      selection.
"""

from __future__ import annotations

import argparse
import math
import os
import time
from concurrent.futures import ProcessPoolExecutor, as_completed
from dataclasses import asdict, dataclass
from typing import Any, Callable, Dict, List, Optional, Sequence, Tuple

import networkx as nx
import numpy as np
import pandas as pd

from .sabre_router import (
    GateOp,
    MappingResult,
    NoiseAwareSabreRouter,
    SabreRouter,
    build_circuit_dag,
    circuit_from_qiskit,
    circuit_to_qiskit,
    compute_circuit_depth,
    compute_estimated_fidelity,
    verify_hardware_compliance,
)
from .topology import CouplingTopology, get_topology

try:
    from qiskit.transpiler import CouplingMap, PassManager
    from qiskit.transpiler.passes import (
        ApplyLayout,
        BasicSwap,
        EnlargeWithAncilla,
        FullAncillaAllocation,
        SabreLayout,
        SabreSwap,
        TrivialLayout,
    )

    HAS_QISKIT = True
except ImportError:  # pragma: no cover - optional runtime dependency
    HAS_QISKIT = False

try:
    from qiskit.transpiler.passes import StochasticSwap as _QiskitStochasticSwap
except ImportError:
    _QiskitStochasticSwap = None


# ---------------------------------------------------------------------------
# Benchmark Circuit Generators (5 to 127 qubits)
# ---------------------------------------------------------------------------


def build_qft_circuit(
    num_qubits: int,
    approximation_degree: Optional[int] = None,
) -> List[GateOp]:
    """Generate a Quantum Fourier Transform (QFT) circuit decomposed to 1Q/2Q gates.

    For large qubit counts (``num_qubits > 28``), an approximate QFT cutoff
    (dropping controlled phases smaller than ``pi / 2^10``) can be enabled via
    ``approximation_degree`` to keep gate counts tractable while preserving
    all-to-all entanglement structure.
    """
    if num_qubits < 2:
        raise ValueError("QFT requires at least 2 qubits.")

    if approximation_degree is None:
        # Exact QFT up to 28 qubits; banded AQFT (cutoff=10) for larger chips
        max_span = num_qubits if num_qubits <= 28 else 10
    else:
        max_span = max(1, num_qubits - approximation_degree)

    ops: List[GateOp] = []
    for j in range(num_qubits):
        ops.append(GateOp("h", (j,)))
        upper = min(num_qubits, j + max_span)
        for k in range(j + 1, upper):
            angle = math.pi / (2 ** (k - j))
            # Controlled-phase CP(angle) decomposed into 2 CNOTs + RZ rotations
            ops.append(GateOp("rz", (j,), (angle / 2.0,)))
            ops.append(GateOp("cx", (j, k)))
            ops.append(GateOp("rz", (k,), (-angle / 2.0,)))
            ops.append(GateOp("cx", (j, k)))
            ops.append(GateOp("rz", (k,), (angle / 2.0,)))
    return ops


def build_ghz_circuit(num_qubits: int, variant: str = "star") -> List[GateOp]:
    """Generate an ``n``-qubit GHZ state preparation circuit.

    Args:
        num_qubits: Number of logical qubits.
        variant: ``"star"`` (all qubits entangled directly with ``q0``, stressing
            routing on low-degree Heavy-Hex chips) or ``"ladder"`` (nearest-
            neighbor chain ``cx(i, i+1)``).
    """
    if num_qubits < 2:
        raise ValueError("GHZ requires at least 2 qubits.")
    ops: List[GateOp] = [GateOp("h", (0,))]
    if variant == "star":
        for i in range(1, num_qubits):
            ops.append(GateOp("cx", (0, i)))
    elif variant == "ladder":
        for i in range(num_qubits - 1):
            ops.append(GateOp("cx", (i, i + 1)))
    else:
        raise ValueError(f"Unknown GHZ variant '{variant}'.")
    return ops


def _append_toffoli_decomposed(
    ops: List[GateOp], c1: int, c2: int, target: int
) -> None:
    """Append the standard 6-CNOT decomposition of a Toffoli gate (Paper Fig. 1)."""
    ops.append(GateOp("h", (target,)))
    ops.append(GateOp("cx", (c2, target)))
    ops.append(GateOp("tdg", (target,)))
    ops.append(GateOp("cx", (c1, target)))
    ops.append(GateOp("t", (target,)))
    ops.append(GateOp("cx", (c2, target)))
    ops.append(GateOp("tdg", (target,)))
    ops.append(GateOp("cx", (c1, target)))
    ops.append(GateOp("t", (c2,)))
    ops.append(GateOp("t", (target,)))
    ops.append(GateOp("h", (target,)))
    ops.append(GateOp("cx", (c1, c2)))
    ops.append(GateOp("t", (c1,)))
    ops.append(GateOp("tdg", (c2,)))
    ops.append(GateOp("cx", (c1, c2)))


def build_grover_circuit(
    num_qubits: int,
    num_iterations: int = 1,
) -> List[GateOp]:
    """Generate a scalable ``n``-qubit Grover search circuit (oracle + diffuser).

    Uses a linear-depth ladder decomposition for multi-controlled phase flip
    so the circuit scales cleanly from 5 to 127 qubits.
    """
    if num_qubits < 3:
        raise ValueError("Grover benchmark requires at least 3 qubits.")

    ops: List[GateOp] = [GateOp("h", (q,)) for q in range(num_qubits)]

    for _ in range(num_iterations):
        # Phase oracle marking |11...1> via cascaded Toffoli / parity-ladder pattern
        for q in range(0, num_qubits - 2):
            _append_toffoli_decomposed(ops, q, q + 1, q + 2)
        ops.append(GateOp("z", (num_qubits - 1,)))
        for q in range(num_qubits - 3, -1, -1):
            _append_toffoli_decomposed(ops, q, q + 1, q + 2)

        # Grover diffusion operator: H -> X -> multi-controlled Z -> X -> H
        for q in range(num_qubits):
            ops.append(GateOp("h", (q,)))
            ops.append(GateOp("x", (q,)))
        for q in range(0, num_qubits - 2):
            _append_toffoli_decomposed(ops, q, q + 1, q + 2)
        ops.append(GateOp("z", (num_qubits - 1,)))
        for q in range(num_qubits - 3, -1, -1):
            _append_toffoli_decomposed(ops, q, q + 1, q + 2)
        for q in range(num_qubits):
            ops.append(GateOp("x", (q,)))
            ops.append(GateOp("h", (q,)))

    return ops


def build_qaoa_circuit(
    num_qubits: int,
    p: int = 1,
    graph_degree: int = 3,
    seed: int = 42,
) -> List[GateOp]:
    """Generate a Max-Cut QAOA circuit on a random ``d``-regular/sparse graph."""
    if num_qubits < 3:
        raise ValueError("QAOA requires at least 3 qubits.")

    rng = np.random.default_rng(seed)
    deg = min(graph_degree, num_qubits - 1)
    if (num_qubits * deg) % 2 == 1:
        deg = max(2, deg - 1)

    problem_graph = nx.random_regular_graph(deg, num_qubits, seed=seed)
    edges = sorted(problem_graph.edges())

    gammas = rng.uniform(0.1, math.pi, size=p)
    betas = rng.uniform(0.1, math.pi / 2.0, size=p)

    ops: List[GateOp] = [GateOp("h", (q,)) for q in range(num_qubits)]
    for layer in range(p):
        gamma = float(gammas[layer])
        beta = float(betas[layer])
        for u, v in edges:
            # RZZ(2 * gamma) = CX(u, v) -> RZ(2 * gamma, v) -> CX(u, v)
            ops.append(GateOp("cx", (u, v)))
            ops.append(GateOp("rz", (v,), (2.0 * gamma,)))
            ops.append(GateOp("cx", (u, v)))
        for q in range(num_qubits):
            ops.append(GateOp("rx", (q,), (2.0 * beta,)))
    return ops


def build_random_entangling_circuit(
    num_qubits: int,
    num_layers: Optional[int] = None,
    seed: int = 42,
) -> List[GateOp]:
    """Generate a random two-qubit entangling circuit with all-to-all CNOT pairs."""
    if num_qubits < 2:
        raise ValueError("Random entangling circuit requires at least 2 qubits.")

    rng = np.random.default_rng(seed)
    layers = num_layers if num_layers is not None else min(10, max(4, num_qubits // 2))

    ops: List[GateOp] = []
    for _ in range(layers):
        for q in range(num_qubits):
            ops.append(GateOp("rx", (q,), (float(rng.uniform(0, 2 * math.pi)),)))
            ops.append(GateOp("rz", (q,), (float(rng.uniform(0, 2 * math.pi)),)))
        perm = rng.permutation(num_qubits)
        for i in range(0, num_qubits - 1, 2):
            ops.append(GateOp("cx", (int(perm[i]), int(perm[i + 1]))))
    return ops


BENCHMARK_BUILDERS: Dict[str, Callable[[int, int], List[GateOp]]] = {
    "qft": lambda n, seed: build_qft_circuit(n),
    "ghz": lambda n, seed: build_ghz_circuit(n, variant="star"),
    "grover": lambda n, seed: build_grover_circuit(n, num_iterations=1),
    "qaoa": lambda n, seed: build_qaoa_circuit(n, p=1, seed=seed),
    "random_entangling": lambda n, seed: build_random_entangling_circuit(n, seed=seed),
}


def generate_benchmark_circuit(
    benchmark_name: str,
    num_qubits: int,
    seed: int = 42,
) -> List[GateOp]:
    """Construct a named benchmark circuit on ``num_qubits`` logical qubits."""
    key = benchmark_name.lower()
    if key not in BENCHMARK_BUILDERS:
        raise ValueError(
            f"Unknown benchmark '{benchmark_name}'. "
            f"Choose from: {', '.join(sorted(BENCHMARK_BUILDERS))}."
        )
    return BENCHMARK_BUILDERS[key](num_qubits, seed)


# ---------------------------------------------------------------------------
# Baseline Routers (BasicSwap, StochasticSwap, Qiskit SabreSwap)
# ---------------------------------------------------------------------------


def _build_mapping_result(
    routed_ops: List[GateOp],
    orig_ops: Sequence[GateOp],
    num_logical_qubits: int,
    topology: CouplingTopology,
    initial_layout: Dict[int, int],
    final_layout: Dict[int, int],
    compile_time_sec: float,
    router_name: str,
) -> MappingResult:
    orig_2q = sum(1 for op in orig_ops if op.is_two_qubit)
    num_swaps = sum(1 for op in routed_ops if op.is_swap)
    routed_2q = orig_2q + 3 * num_swaps
    overhead = (3.0 * num_swaps) / orig_2q if orig_2q > 0 else 0.0
    orig_depth = compute_circuit_depth(orig_ops, num_logical_qubits, swap_depth=3)
    routed_depth = compute_circuit_depth(routed_ops, topology.num_qubits, swap_depth=3)
    est_fid, log_fid = compute_estimated_fidelity(routed_ops, topology)

    return MappingResult(
        routed_ops=routed_ops,
        initial_layout=initial_layout,
        final_layout=final_layout,
        num_swaps=num_swaps,
        original_two_qubit_gates=orig_2q,
        routed_two_qubit_gates=routed_2q,
        two_qubit_gate_overhead_ratio=overhead,
        original_depth=orig_depth,
        routed_depth=routed_depth,
        estimated_fidelity=est_fid,
        log_fidelity=log_fid,
        compile_time_sec=compile_time_sec,
        router_name=router_name,
    )


def route_basic_swap(
    ops: Sequence[GateOp],
    num_logical_qubits: int,
    topology: CouplingTopology,
) -> MappingResult:
    """Route using greedy shortest-path BasicSwap (Qiskit BasicSwap if installed)."""
    t0 = time.perf_counter()

    if HAS_QISKIT:
        qc = circuit_to_qiskit(ops, num_logical_qubits)
        cmap = CouplingMap(topology.to_coupling_map())
        pm = PassManager(
            [
                TrivialLayout(cmap),
                FullAncillaAllocation(cmap),
                EnlargeWithAncilla(),
                ApplyLayout(),
                BasicSwap(cmap),
            ]
        )
        routed_qc = pm.run(qc)
        routed_ops, _ = circuit_from_qiskit(routed_qc)
        elapsed = time.perf_counter() - t0
        trivial = {q: q for q in range(num_logical_qubits)}
        return _build_mapping_result(
            routed_ops=routed_ops,
            orig_ops=ops,
            num_logical_qubits=num_logical_qubits,
            topology=topology,
            initial_layout=trivial,
            final_layout=trivial,
            compile_time_sec=elapsed,
            router_name="BasicSwap(Qiskit)",
        )

    # Pure-Python greedy shortest-path BasicSwap fallback
    layout = list(range(num_logical_qubits))
    inv_layout = [-1] * topology.num_qubits
    for lq, pq in enumerate(layout):
        inv_layout[pq] = lq

    routed_ops: List[GateOp] = []
    for op in ops:
        if len(op.qubits) == 1:
            routed_ops.append(GateOp(op.name, (layout[op.qubits[0]],), op.params))
            continue

        q1, q2 = op.qubits
        p1, p2 = layout[q1], layout[q2]
        if not topology.is_connected(p1, p2):
            path = nx.shortest_path(topology.graph, source=p1, target=p2)
            # Swap q1 along path until adjacent to p2
            for idx in range(len(path) - 2):
                u, v = path[idx], path[idx + 1]
                lq_u, lq_v = inv_layout[u], inv_layout[v]
                inv_layout[u], inv_layout[v] = lq_v, lq_u
                if lq_u != -1:
                    layout[lq_u] = v
                if lq_v != -1:
                    layout[lq_v] = u
                routed_ops.append(GateOp("swap", (u, v)))
        routed_ops.append(GateOp(op.name, (layout[q1], layout[q2]), op.params))

    elapsed = time.perf_counter() - t0
    return _build_mapping_result(
        routed_ops=routed_ops,
        orig_ops=ops,
        num_logical_qubits=num_logical_qubits,
        topology=topology,
        initial_layout={q: q for q in range(num_logical_qubits)},
        final_layout={lq: pq for lq, pq in enumerate(layout)},
        compile_time_sec=elapsed,
        router_name="BasicSwap(Python)",
    )


def route_stochastic_swap(
    ops: Sequence[GateOp],
    num_logical_qubits: int,
    topology: CouplingTopology,
    trials: int = 10,
    seed: int = 42,
) -> MappingResult:
    """Route using StochasticSwap (Qiskit pass if present, else pure-Python)."""
    t0 = time.perf_counter()

    if HAS_QISKIT and _QiskitStochasticSwap is not None:
        qc = circuit_to_qiskit(ops, num_logical_qubits)
        cmap = CouplingMap(topology.to_coupling_map())
        pm = PassManager(
            [
                TrivialLayout(cmap),
                FullAncillaAllocation(cmap),
                EnlargeWithAncilla(),
                ApplyLayout(),
                _QiskitStochasticSwap(cmap, trials=trials, seed=seed),
            ]
        )
        routed_qc = pm.run(qc)
        routed_ops, _ = circuit_from_qiskit(routed_qc)
        elapsed = time.perf_counter() - t0
        trivial = {q: q for q in range(num_logical_qubits)}
        return _build_mapping_result(
            routed_ops=routed_ops,
            orig_ops=ops,
            num_logical_qubits=num_logical_qubits,
            topology=topology,
            initial_layout=trivial,
            final_layout=trivial,
            compile_time_sec=elapsed,
            router_name="StochasticSwap(Qiskit)",
        )

    # Pure-Python randomized layered stochastic router (Section VII baseline)
    rng = np.random.default_rng(seed)
    dag, two_q_gates, pre_1q, trail_1q = build_circuit_dag(ops, num_logical_qubits)
    dist = topology.distance_matrix.tolist()
    adj_sets = topology._adj_sets
    adj_lists = topology._adj_lists
    num_nodes = len(two_q_gates)

    best_ops: Optional[List[GateOp]] = None
    best_swaps = math.inf
    best_final_layout: List[int] = list(range(num_logical_qubits))

    # Run several randomized trials and pick fewest SWAPs
    n_attempts = max(1, min(trials, 5))
    for _ in range(n_attempts):
        layout = list(range(num_logical_qubits))
        inv_layout = [-1] * topology.num_qubits
        for lq, pq in enumerate(layout):
            inv_layout[pq] = lq

        routed_ops: List[GateOp] = []
        in_deg = [dag.in_degree(i) for i in range(num_nodes)]
        succs = [tuple(dag.successors(i)) for i in range(num_nodes)]
        front = [i for i in range(num_nodes) if in_deg[i] == 0]
        swaps = 0

        while front:
            executable = [
                n
                for n in front
                if layout[two_q_gates[n].qubits[1]]
                in adj_sets[layout[two_q_gates[n].qubits[0]]]
            ]
            if executable:
                exec_set = set(executable)
                front = [n for n in front if n not in exec_set]
                for n in executable:
                    for op1 in pre_1q[n]:
                        routed_ops.append(
                            GateOp(op1.name, (layout[op1.qubits[0]],), op1.params)
                        )
                    op2 = two_q_gates[n]
                    routed_ops.append(
                        GateOp(
                            op2.name,
                            (layout[op2.qubits[0]], layout[op2.qubits[1]]),
                            op2.params,
                        )
                    )
                    for s in succs[n]:
                        in_deg[s] -= 1
                        if in_deg[s] == 0:
                            front.append(s)
                continue

            # Stochastic selection among edges incident to a random front gate
            chosen_gate = two_q_gates[front[int(rng.integers(0, len(front)))]]
            q1, q2 = chosen_gate.qubits
            p1, p2 = layout[q1], layout[q2]
            cur_d = dist[p1][p2]
            improving_edges: List[Tuple[int, int]] = []
            for nbr in adj_lists[p1]:
                if dist[nbr][p2] < cur_d:
                    improving_edges.append((p1, nbr))
            for nbr in adj_lists[p2]:
                if dist[p1][nbr] < cur_d:
                    improving_edges.append((p2, nbr))

            u, v = improving_edges[int(rng.integers(0, len(improving_edges)))]
            lq_u, lq_v = inv_layout[u], inv_layout[v]
            inv_layout[u], inv_layout[v] = lq_v, lq_u
            if lq_u != -1:
                layout[lq_u] = v
            if lq_v != -1:
                layout[lq_v] = u
            routed_ops.append(GateOp("swap", (u, v)))
            swaps += 1

        for op1 in trail_1q:
            routed_ops.append(GateOp(op1.name, (layout[op1.qubits[0]],), op1.params))

        if swaps < best_swaps:
            best_swaps = swaps
            best_ops = routed_ops
            best_final_layout = layout

    elapsed = time.perf_counter() - t0
    assert best_ops is not None
    return _build_mapping_result(
        routed_ops=best_ops,
        orig_ops=ops,
        num_logical_qubits=num_logical_qubits,
        topology=topology,
        initial_layout={q: q for q in range(num_logical_qubits)},
        final_layout={lq: pq for lq, pq in enumerate(best_final_layout)},
        compile_time_sec=elapsed,
        router_name="StochasticSwap(Python)",
    )


def route_qiskit_sabre(
    ops: Sequence[GateOp],
    num_logical_qubits: int,
    topology: CouplingTopology,
    seed: int = 42,
) -> MappingResult:
    """Route using Qiskit's built-in ``SabreLayout`` + ``SabreSwap`` passes."""
    if not HAS_QISKIT:
        raise ImportError(
            "Qiskit (>=1.2) is not installed; cannot run 'qiskit_sabre' router."
        )

    t0 = time.perf_counter()
    qc = circuit_to_qiskit(ops, num_logical_qubits)
    cmap = CouplingMap(topology.to_coupling_map())
    pm = PassManager(
        [
            SabreLayout(cmap, seed=seed, skip_routing=True),
            FullAncillaAllocation(cmap),
            EnlargeWithAncilla(),
            ApplyLayout(),
            SabreSwap(cmap, heuristic="decay", seed=seed),
        ]
    )
    routed_qc = pm.run(qc)
    routed_ops, _ = circuit_from_qiskit(routed_qc)
    elapsed = time.perf_counter() - t0

    return _build_mapping_result(
        routed_ops=routed_ops,
        orig_ops=ops,
        num_logical_qubits=num_logical_qubits,
        topology=topology,
        initial_layout={},
        final_layout={},
        compile_time_sec=elapsed,
        router_name="Qiskit-SabreSwap",
    )


# ---------------------------------------------------------------------------
# Parallel Benchmark Runner
# ---------------------------------------------------------------------------


@dataclass
class BenchmarkRecord:
    """Single row of quantitative benchmark results."""

    topology: str
    benchmark: str
    num_qubits: int
    router: str
    original_2q_gates: int
    num_swaps: int
    routed_2q_gates: int
    two_qubit_overhead_pct: float
    original_depth: int
    routed_depth: int
    depth_ratio: float
    estimated_fidelity: float
    log_fidelity: float
    compile_time_sec: float
    hardware_compliant: bool


def _evaluate_single_task(
    task: Tuple[str, str, int, str, int, int],
) -> BenchmarkRecord:
    """Top-level worker function for ``ProcessPoolExecutor``."""
    topology_name, benchmark_name, num_qubits, router_key, num_trials, seed = task

    topology = get_topology(topology_name, seed=seed)
    ops = generate_benchmark_circuit(benchmark_name, num_qubits, seed=seed)

    if router_key == "basic":
        res = route_basic_swap(ops, num_qubits, topology)
    elif router_key == "stochastic":
        res = route_stochastic_swap(ops, num_qubits, topology, seed=seed)
    elif router_key == "qiskit_sabre":
        res = route_qiskit_sabre(ops, num_qubits, topology, seed=seed)
    elif router_key == "sabre":
        router = SabreRouter(topology, num_trials=num_trials, seed=seed)
        res = router.route(ops, num_qubits)
    elif router_key == "noise_aware_sabre":
        router = NoiseAwareSabreRouter(topology, num_trials=num_trials, seed=seed)
        res = router.route(ops, num_qubits)
    else:
        raise ValueError(f"Unknown router key '{router_key}'.")

    compliant = verify_hardware_compliance(res.routed_ops, topology)
    depth_ratio = (
        res.routed_depth / res.original_depth if res.original_depth > 0 else 1.0
    )

    return BenchmarkRecord(
        topology=topology.name,
        benchmark=benchmark_name,
        num_qubits=num_qubits,
        router=res.router_name,
        original_2q_gates=res.original_two_qubit_gates,
        num_swaps=res.num_swaps,
        routed_2q_gates=res.routed_two_qubit_gates,
        two_qubit_overhead_pct=round(res.two_qubit_gate_overhead_ratio * 100.0, 2),
        original_depth=res.original_depth,
        routed_depth=res.routed_depth,
        depth_ratio=round(depth_ratio, 4),
        estimated_fidelity=res.estimated_fidelity,
        log_fidelity=round(res.log_fidelity, 6),
        compile_time_sec=round(res.compile_time_sec, 6),
        hardware_compliant=compliant,
    )


def run_benchmark_suite(
    topology_name: str = "ibm_heavy_hex_27q",
    benchmarks: Sequence[str] = ("qft", "ghz", "grover", "qaoa", "random_entangling"),
    qubit_counts: Sequence[int] = (5, 10, 15, 20, 27),
    routers: Optional[Sequence[str]] = None,
    num_trials: int = 5,
    seed: int = 42,
    max_workers: Optional[int] = None,
    output_csv: Optional[str] = None,
) -> pd.DataFrame:
    """Run all ``(benchmark, num_qubits, router)`` combinations in parallel.

    Args:
        topology_name: Target hardware coupling topology name.
        benchmarks: Benchmark circuit family names.
        qubit_counts: Logical qubit counts to evaluate (filtered to ``<= N``).
        routers: Router keys to compare. Defaults to all available routers
            (automatically skips ``qiskit_sabre`` if Qiskit is not installed).
        num_trials: Number of random bidirectional trials for SABRE routers.
        seed: Base random seed for reproducibility.
        max_workers: Number of parallel worker processes (defaults to CPU count).
        output_csv: Optional file path to save the resulting DataFrame as CSV.

    Returns:
        ``pandas.DataFrame`` containing all benchmark metrics.
    """
    topo = get_topology(topology_name, seed=seed)
    valid_qubits = [n for n in qubit_counts if 3 <= n <= topo.num_qubits]
    if not valid_qubits:
        raise ValueError(
            f"No valid qubit counts in {qubit_counts} for topology '{topology_name}' "
            f"(num_qubits={topo.num_qubits})."
        )

    if routers is None:
        router_list = ["basic", "stochastic", "sabre", "noise_aware_sabre"]
        if HAS_QISKIT:
            router_list.insert(2, "qiskit_sabre")
    else:
        router_list = list(routers)
        if "qiskit_sabre" in router_list and not HAS_QISKIT:
            router_list.remove("qiskit_sabre")

    tasks: List[Tuple[str, str, int, str, int, int]] = [
        (topology_name, bench, n, r, num_trials, seed)
        for bench in benchmarks
        for n in valid_qubits
        for r in router_list
    ]

    workers = max_workers if max_workers is not None else max(1, os.cpu_count() or 1)
    records: List[BenchmarkRecord] = []

    if workers == 1 or len(tasks) == 1:
        for task in tasks:
            records.append(_evaluate_single_task(task))
    else:
        with ProcessPoolExecutor(max_workers=workers) as executor:
            futures = [executor.submit(_evaluate_single_task, t) for t in tasks]
            for fut in as_completed(futures):
                records.append(fut.result())

    df = pd.DataFrame([asdict(rec) for rec in records])
    df.sort_values(
        by=["topology", "benchmark", "num_qubits", "router"],
        inplace=True,
        ignore_index=True,
    )

    if output_csv:
        parent = os.path.dirname(output_csv)
        if parent:
            os.makedirs(parent, exist_ok=True)
        df.to_csv(output_csv, index=False)

    return df


def _parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Run SABRE vs. Baseline & Noise-Aware SABRE benchmark suite."
    )
    parser.add_argument(
        "--topology",
        type=str,
        default="ibm_heavy_hex_27q",
        help="Topology name (5q_t, ibm_tokyo_20q, ibm_heavy_hex_27q, ibm_heavy_hex_127q).",
    )
    parser.add_argument(
        "--benchmarks",
        nargs="+",
        default=["qft", "ghz", "grover", "qaoa", "random_entangling"],
        help="Benchmark circuit names.",
    )
    parser.add_argument(
        "--qubits",
        nargs="+",
        type=int,
        default=[5, 10, 15, 20, 27],
        help="Qubit counts to evaluate.",
    )
    parser.add_argument(
        "--routers",
        nargs="+",
        default=None,
        help="Routers to compare (basic, stochastic, qiskit_sabre, sabre, noise_aware_sabre).",
    )
    parser.add_argument("--trials", type=int, default=5, help="SABRE random trials.")
    parser.add_argument("--workers", type=int, default=None, help="Parallel worker processes.")
    parser.add_argument("--seed", type=int, default=42, help="Random seed.")
    parser.add_argument(
        "--output",
        type=str,
        default="results/benchmark_results.csv",
        help="Output CSV path.",
    )
    return parser.parse_args()


if __name__ == "__main__":
    args = _parse_args()
    results_df = run_benchmark_suite(
        topology_name=args.topology,
        benchmarks=args.benchmarks,
        qubit_counts=args.qubits,
        routers=args.routers,
        num_trials=args.trials,
        seed=args.seed,
        max_workers=args.workers,
        output_csv=args.output,
    )
    print(results_df.to_string(index=False))
    print(f"\nSaved {len(results_df)} benchmark rows to {args.output}")
