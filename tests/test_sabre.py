"""Unit tests and hardware-compliance verification for SABRE & Noise-Aware SABRE."""

from __future__ import annotations

from collections import Counter
from typing import Dict, List, Sequence, Tuple

import networkx as nx
import numpy as np
import pytest

from src.benchmarks import (
    BENCHMARK_BUILDERS,
    generate_benchmark_circuit,
    route_basic_swap,
    route_stochastic_swap,
    run_benchmark_suite,
)
from src.sabre_router import (
    GateOp,
    NoiseAwareSabreRouter,
    SabreRouter,
    build_circuit_dag,
    verify_hardware_compliance,
)
from src.topology import (
    CouplingTopology,
    canonical_edge,
    create_5q_linear_topology,
    create_5q_t_topology,
    create_ibm_heavy_hex_27q,
    create_ibm_heavy_hex_127q,
    create_ibm_tokyo_20q,
    floyd_warshall,
)


def _assert_logical_equivalence(
    orig_ops: Sequence[GateOp],
    routed_ops: Sequence[GateOp],
    initial_layout: Dict[int, int],
    final_layout: Dict[int, int],
    topology: CouplingTopology,
) -> None:
    """Formally verify that routed_ops executes the exact same 2Q gates as orig_ops
    in a valid topological order of the original DAG, while obeying all physical
    coupling constraints.
    """
    assert verify_hardware_compliance(routed_ops, topology)

    # Track physical -> logical mapping starting from initial_layout
    phys_to_log: Dict[int, int] = {pq: lq for lq, pq in initial_layout.items()}

    # Build expected DAG of original two-qubit gates
    n_logical = len(initial_layout)
    dag, two_q_gates, _, _ = build_circuit_dag(orig_ops, n_logical)
    in_deg = {node: dag.in_degree(node) for node in dag.nodes}
    front = {node for node, d in in_deg.items() if d == 0}

    executed_2q = 0
    for op in routed_ops:
        if op.is_swap:
            u, v = op.qubits
            assert topology.is_connected(u, v)
            lq_u = phys_to_log.get(u)
            lq_v = phys_to_log.get(v)
            if lq_u is not None:
                phys_to_log[v] = lq_u
            else:
                phys_to_log.pop(v, None)
            if lq_v is not None:
                phys_to_log[u] = lq_v
            else:
                phys_to_log.pop(u, None)
        elif op.is_two_qubit:
            u, v = op.qubits
            assert topology.is_connected(u, v)
            lq1, lq2 = phys_to_log[u], phys_to_log[v]

            # Match against an available front-layer gate with identical name, qubits & params
            matched_node = None
            for node in front:
                g = two_q_gates[node]
                if g.name == op.name and g.qubits == (lq1, lq2) and g.params == op.params:
                    matched_node = node
                    break
            assert matched_node is not None, (
                f"Executed gate {op.name}({lq1}, {lq2}) is not ready in the original DAG front layer."
            )
            front.remove(matched_node)
            executed_2q += 1
            for succ in dag.successors(matched_node):
                in_deg[succ] -= 1
                if in_deg[succ] == 0:
                    front.add(succ)

    assert executed_2q == len(two_q_gates)
    assert len(front) == 0

    # Verify final layout matches tracked physical->logical state
    for lq, pq in final_layout.items():
        assert phys_to_log[pq] == lq

    # Verify single-qubit gate multiset is preserved
    orig_1q = Counter((op.name, op.params) for op in orig_ops if len(op.qubits) == 1)
    routed_1q = Counter((op.name, op.params) for op in routed_ops if len(op.qubits) == 1)
    assert orig_1q == routed_1q


# ---------------------------------------------------------------------------
# Topology & Distance Matrix Tests
# ---------------------------------------------------------------------------


def test_topologies_structure_and_floyd_warshall() -> None:
    topos = [
        (create_5q_linear_topology(), 5, 4, 2),
        (create_5q_t_topology(), 5, 4, 3),
        (create_ibm_tokyo_20q(), 20, 43, 6),
        (create_ibm_heavy_hex_27q(), 27, 28, 3),
        (create_ibm_heavy_hex_127q(), 127, 144, 3),
    ]
    for topo, exp_n, exp_m, exp_max_deg in topos:
        assert topo.num_qubits == exp_n
        assert topo.graph.number_of_nodes() == exp_n
        assert topo.graph.number_of_edges() == exp_m
        assert nx.is_connected(topo.graph)
        assert max(dict(topo.graph.degree()).values()) <= exp_max_deg

        # Verify hop distance matrix matches NetworkX APSP exactly
        nx_dist = nx.floyd_warshall_numpy(topo.graph, nodelist=range(exp_n))
        np.testing.assert_allclose(topo.distance_matrix, nx_dist, atol=1e-12)

        # Verify noise distance matrix matches weighted NetworkX APSP exactly
        weighted_g = topo.graph.copy()
        for u, v in weighted_g.edges():
            err = topo.get_edge_error(u, v)
            weighted_g[u][v]["weight"] = -np.log(1.0 - err)
        nx_noise = nx.floyd_warshall_numpy(
            weighted_g, nodelist=range(exp_n), weight="weight"
        )
        np.testing.assert_allclose(topo.noise_distance_matrix, nx_noise, atol=1e-10)


def test_floyd_warshall_custom_weights() -> None:
    edges = [(0, 1), (1, 2), (0, 2)]
    weights = {
        canonical_edge(0, 1): 1.0,
        canonical_edge(1, 2): 1.0,
        canonical_edge(0, 2): 5.0,
    }
    d = floyd_warshall(3, edges, edge_weights=weights)
    assert d[0, 2] == pytest.approx(2.0)
    assert d[2, 0] == pytest.approx(2.0)


# ---------------------------------------------------------------------------
# 5-Qubit Local Verification (All Benchmarks & Routers)
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("benchmark_name", sorted(BENCHMARK_BUILDERS.keys()))
@pytest.mark.parametrize("heuristic", ["basic", "lookahead", "decay"])
def test_sabre_5q_compliance_and_equivalence(
    benchmark_name: str, heuristic: str
) -> None:
    topo = create_5q_t_topology(seed=7)
    ops = generate_benchmark_circuit(benchmark_name, num_qubits=5, seed=7)

    router = SabreRouter(topo, heuristic=heuristic, num_trials=3, seed=7)
    res = router.route(ops, num_logical_qubits=5)

    _assert_logical_equivalence(
        ops, res.routed_ops, res.initial_layout, res.final_layout, topo
    )
    assert res.routed_two_qubit_gates == res.original_two_qubit_gates + 3 * res.num_swaps
    assert 0.0 < res.estimated_fidelity <= 1.0


@pytest.mark.parametrize("benchmark_name", sorted(BENCHMARK_BUILDERS.keys()))
def test_baselines_and_noise_aware_5q(benchmark_name: str) -> None:
    topo = create_5q_linear_topology(seed=11)
    ops = generate_benchmark_circuit(benchmark_name, num_qubits=5, seed=11)

    res_basic = route_basic_swap(ops, 5, topo)
    assert verify_hardware_compliance(res_basic.routed_ops, topo)

    res_stoch = route_stochastic_swap(ops, 5, topo, trials=3, seed=11)
    assert verify_hardware_compliance(res_stoch.routed_ops, topo)

    na_router = NoiseAwareSabreRouter(topo, num_trials=5, seed=11)
    res_na = na_router.route(ops, num_logical_qubits=5)
    _assert_logical_equivalence(
        ops, res_na.routed_ops, res_na.initial_layout, res_na.final_layout, topo
    )


def test_noise_aware_prefers_low_error_path() -> None:
    """On a 4-qubit ring with one very noisy coupler, Noise-Aware SABRE should
    avoid the noisy coupler and achieve strictly higher estimated fidelity.
    """
    graph = nx.Graph([(0, 1), (1, 2), (2, 3), (3, 0)])
    errors = {
        canonical_edge(0, 1): 0.005,
        canonical_edge(1, 2): 0.005,
        canonical_edge(2, 3): 0.005,
        canonical_edge(3, 0): 0.250,  # severe hotspot coupler
    }
    topo = CouplingTopology("ring_4q_hotspot", 4, graph, errors)

    # Repeated CNOTs between logical qubits 0 and 3
    ops = [GateOp("cx", (0, 3)) for _ in range(8)]
    fixed_init = [0, 1, 2, 3]  # puts (q0, q3) directly across noisy edge (0, 3)

    # Allow bidirectional optimization to find a clean edge
    sabre = SabreRouter(topo, num_trials=5, seed=42)
    na_sabre = NoiseAwareSabreRouter(topo, num_trials=5, seed=42)

    res_std = sabre.route(ops, num_logical_qubits=4)
    res_na = na_sabre.route(ops, num_logical_qubits=4)

    _assert_logical_equivalence(
        ops, res_std.routed_ops, res_std.initial_layout, res_std.final_layout, topo
    )
    _assert_logical_equivalence(
        ops, res_na.routed_ops, res_na.initial_layout, res_na.final_layout, topo
    )
    # Noise-Aware SABRE must avoid placing all 8 CNOTs on the 25% error edge
    assert res_na.estimated_fidelity > (1.0 - 0.25) ** 8
    assert res_na.estimated_fidelity >= res_std.estimated_fidelity - 1e-9

    # Also verify direct routing from fixed layout without bidirectional search
    res_na_fixed = na_sabre.route(ops, num_logical_qubits=4, initial_layout=fixed_init)
    assert verify_hardware_compliance(res_na_fixed.routed_ops, topo)


# ---------------------------------------------------------------------------
# 27-Qubit IBM Falcon Heavy-Hex Verification
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("benchmark_name", ["qft", "ghz", "grover", "qaoa", "random_entangling"])
def test_27q_heavy_hex_sabre_and_noise_aware(benchmark_name: str) -> None:
    topo = create_ibm_heavy_hex_27q(seed=42)
    ops = generate_benchmark_circuit(benchmark_name, num_qubits=27, seed=42)

    sabre = SabreRouter(topo, num_trials=2, seed=42)
    res_std = sabre.route(ops, num_logical_qubits=27)
    _assert_logical_equivalence(
        ops, res_std.routed_ops, res_std.initial_layout, res_std.final_layout, topo
    )

    na_sabre = NoiseAwareSabreRouter(topo, num_trials=2, seed=42)
    res_na = na_sabre.route(ops, num_logical_qubits=27)
    _assert_logical_equivalence(
        ops, res_na.routed_ops, res_na.initial_layout, res_na.final_layout, topo
    )


# ---------------------------------------------------------------------------
# 127-Qubit Heavy-Hex Scalability Smoke Test & Parallel Runner Test
# ---------------------------------------------------------------------------


def test_127q_heavy_hex_scalability_smoke() -> None:
    topo = create_ibm_heavy_hex_127q(seed=42)
    ops = generate_benchmark_circuit("qaoa", num_qubits=127, seed=42)

    router = NoiseAwareSabreRouter(topo, num_trials=1, seed=42)
    res = router.route(ops, num_logical_qubits=127)
    assert verify_hardware_compliance(res.routed_ops, topo)
    assert res.num_swaps >= 0


@pytest.mark.parametrize("benchmark_name", ["qaoa", "random_entangling"])
def test_127q_noise_aware_swap_count_regression(benchmark_name: str) -> None:
    """Wide circuits (|F| ~ 30) must not make the SWAP noise penalty dominate.

    Before normalizing the penalty by |F|, Noise-Aware SABRE oscillated on the
    least-noisy edge until the anti-oscillation fallback fired, inserting
    ~40x more SWAPs than hop-based SABRE on 127q QAOA.
    """
    topo = create_ibm_heavy_hex_127q(seed=42)
    ops = generate_benchmark_circuit(benchmark_name, num_qubits=127, seed=42)

    base = SabreRouter(topo, num_trials=1, seed=42).route(ops, 127)
    noisy = NoiseAwareSabreRouter(topo, num_trials=1, seed=42).route(ops, 127)
    assert verify_hardware_compliance(noisy.routed_ops, topo)
    assert noisy.num_swaps <= 1.5 * base.num_swaps


def test_parallel_benchmark_runner(tmp_path) -> None:
    csv_path = tmp_path / "bench_test.csv"
    df = run_benchmark_suite(
        topology_name="ibm_heavy_hex_27q",
        benchmarks=("ghz", "qaoa"),
        qubit_counts=(5, 10),
        routers=("basic", "stochastic", "sabre", "noise_aware_sabre"),
        num_trials=2,
        seed=42,
        max_workers=2,
        output_csv=str(csv_path),
    )
    assert csv_path.exists()
    assert len(df) == 2 * 2 * 4
    assert bool(df["hardware_compliant"].all())
