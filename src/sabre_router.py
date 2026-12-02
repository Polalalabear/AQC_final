"""Pure-Python / NetworkX implementation of SABRE and Noise-Aware SABRE.

Reproduces the SWAP-based BidiREctional heuristic search algorithm (SABRE) from:
    Gushu Li, Yufei Ding, and Yuan Xie, "Tackling the Qubit Mapping Problem for
    NISQ-Era Quantum Devices", ASPLOS '19 (arXiv:1809.02573).

Key components implemented:
1. Circuit-to-DAG construction over two-qubit gate dependencies with dynamic
   Front Layer (F) and Extended Set (E) maintenance (Section IV-A / IV-D).
2. Look-ahead + decay heuristic cost function (Paper Equation 2) with default
   parameters ``|E| = 20``, ``W = 0.5``, ``delta = 0.001``, decay reset every
   5 search steps or after any two-qubit gate execution (Section V).
3. Bidirectional Forward-Backward-Forward traversal for global initial mapping
   optimization across multiple random trials (Section IV-C2).
4. Noise-Aware SABRE extension replacing hop distance ``D`` with noise-weighted
   distance ``D_noise`` and selecting routes maximizing estimated fidelity.
"""

from __future__ import annotations

import math
import time
from collections import deque
from dataclasses import dataclass
from typing import Any, Dict, List, Optional, Sequence, Set, Tuple

import networkx as nx
import numpy as np

from .topology import CouplingTopology, canonical_edge

try:
    from qiskit import QuantumCircuit as _QiskitQuantumCircuit
except ImportError:  # pragma: no cover - optional runtime dependency
    _QiskitQuantumCircuit = None


@dataclass(frozen=True)
class GateOp:
    """Lightweight representation of a single- or two-qubit quantum gate.

    Attributes:
        name: Gate name (e.g. ``"cx"``, ``"cz"``, ``"swap"``, ``"h"``, ``"rz"``).
        qubits: Tuple of qubit indices (1 index for 1Q gates, 2 for 2Q gates).
        params: Optional tuple of numeric rotation parameters.
    """

    name: str
    qubits: Tuple[int, ...]
    params: Tuple[float, ...] = ()

    @property
    def is_two_qubit(self) -> bool:
        return len(self.qubits) == 2

    @property
    def is_swap(self) -> bool:
        return self.name.lower() == "swap"


@dataclass
class MappingResult:
    """Output bundle and quantitative metrics from a qubit routing run."""

    routed_ops: List[GateOp]
    initial_layout: Dict[int, int]
    final_layout: Dict[int, int]
    num_swaps: int
    original_two_qubit_gates: int
    routed_two_qubit_gates: int
    two_qubit_gate_overhead_ratio: float
    original_depth: int
    routed_depth: int
    estimated_fidelity: float
    log_fidelity: float
    compile_time_sec: float
    router_name: str


def compute_circuit_depth(
    ops: Sequence[GateOp],
    num_qubits: int,
    swap_depth: int = 3,
) -> int:
    """Compute ASAP circuit depth where each SWAP decomposes into 3 CNOT layers.

    Consistent with Li et al. (Section III-A, Fig. 3), where a SWAP gate
    decomposes into 3 consecutive CNOT gates on the same qubit pair.
    """
    qubit_time = [0] * num_qubits
    for op in ops:
        duration = swap_depth if op.is_swap else 1
        start = max(qubit_time[q] for q in op.qubits)
        end = start + duration
        for q in op.qubits:
            qubit_time[q] = end
    return max(qubit_time, default=0)


def compute_estimated_fidelity(
    ops: Sequence[GateOp],
    topology: CouplingTopology,
) -> Tuple[float, float]:
    """Compute estimated circuit fidelity and its natural logarithm.

    Each two-qubit gate on physical edge ``e`` contributes ``(1 - eps_e)``,
    each SWAP on edge ``e`` (3 CNOTs) contributes ``(1 - eps_e)^3``, and each
    single-qubit gate contributes ``(1 - eps_1q)``.

    Returns:
        Tuple ``(estimated_fidelity, log_fidelity)``.
    """
    log_fid = 0.0
    log_1q = math.log(1.0 - topology.single_qubit_error_rate)
    for op in ops:
        if len(op.qubits) == 1:
            log_fid += log_1q
        elif len(op.qubits) == 2:
            u, v = op.qubits
            err = topology.get_edge_error(u, v)
            factor = 3 if op.is_swap else 1
            log_fid += factor * math.log(1.0 - err)
    est_fid = math.exp(log_fid) if log_fid > -700.0 else 0.0
    return est_fid, log_fid


def verify_hardware_compliance(
    ops: Sequence[GateOp],
    topology: CouplingTopology,
) -> bool:
    """Return True iff every two-qubit gate in ``ops`` acts on a connected edge."""
    for op in ops:
        if len(op.qubits) == 2:
            u, v = op.qubits
            if u < 0 or u >= topology.num_qubits or v < 0 or v >= topology.num_qubits:
                return False
            if not topology.is_connected(u, v):
                return False
        elif len(op.qubits) == 1:
            q = op.qubits[0]
            if q < 0 or q >= topology.num_qubits:
                return False
        else:
            return False
    return True


def circuit_from_qiskit(qc: Any) -> Tuple[List[GateOp], int]:
    """Convert a Qiskit ``QuantumCircuit`` into a list of :class:`GateOp`.

    Multi-qubit gates with >2 qubits should be decomposed before calling this
    function. Non-unitary directives such as ``barrier`` and ``measure`` are
    ignored for routing.
    """
    qubit_index = {q: idx for idx, q in enumerate(qc.qubits)}
    ops: List[GateOp] = []
    for inst in qc.data:
        name = inst.operation.name.lower()
        if name in {"barrier", "measure", "reset", "delay"}:
            continue
        q_indices = tuple(qubit_index[q] for q in inst.qubits)
        if len(q_indices) > 2:
            raise ValueError(
                f"Gate '{name}' acts on {len(q_indices)} qubits; decompose to 1Q/2Q gates first."
            )
        params = tuple(float(p) for p in inst.operation.params)
        ops.append(GateOp(name=name, qubits=q_indices, params=params))
    return ops, qc.num_qubits


def circuit_to_qiskit(
    ops: Sequence[GateOp],
    num_qubits: int,
    decompose_swaps: bool = False,
) -> Any:
    """Convert a list of :class:`GateOp` into a Qiskit ``QuantumCircuit``."""
    if _QiskitQuantumCircuit is None:
        raise ImportError("Qiskit is required for circuit_to_qiskit().")

    qc = _QiskitQuantumCircuit(num_qubits)
    for op in ops:
        name = op.name.lower()
        qs = op.qubits
        ps = op.params
        if name == "swap":
            if decompose_swaps:
                qc.cx(qs[0], qs[1])
                qc.cx(qs[1], qs[0])
                qc.cx(qs[0], qs[1])
            else:
                qc.swap(qs[0], qs[1])
        elif name in {"cx", "cnot"}:
            qc.cx(qs[0], qs[1])
        elif name == "cz":
            qc.cz(qs[0], qs[1])
        elif name == "cp":
            qc.cp(ps[0], qs[0], qs[1])
        elif name == "rzz":
            qc.rzz(ps[0], qs[0], qs[1])
        elif name == "crz":
            qc.crz(ps[0], qs[0], qs[1])
        elif name == "h":
            qc.h(qs[0])
        elif name == "x":
            qc.x(qs[0])
        elif name == "y":
            qc.y(qs[0])
        elif name == "z":
            qc.z(qs[0])
        elif name == "s":
            qc.s(qs[0])
        elif name == "sdg":
            qc.sdg(qs[0])
        elif name == "t":
            qc.t(qs[0])
        elif name == "tdg":
            qc.tdg(qs[0])
        elif name == "sx":
            qc.sx(qs[0])
        elif name == "rx":
            qc.rx(ps[0], qs[0])
        elif name == "ry":
            qc.ry(ps[0], qs[0])
        elif name == "rz":
            qc.rz(ps[0], qs[0])
        elif name == "p":
            qc.p(ps[0], qs[0])
        elif name == "u":
            qc.u(ps[0], ps[1], ps[2], qs[0])
        elif len(qs) == 1:
            qc.rz(ps[0] if ps else 0.0, qs[0])
        elif len(qs) == 2:
            qc.cx(qs[0], qs[1])
    return qc


def build_circuit_dag(
    ops: Sequence[GateOp],
    num_logical_qubits: int,
) -> Tuple[nx.DiGraph, Dict[int, GateOp], Dict[int, List[GateOp]], List[GateOp]]:
    """Build the two-qubit dependency DAG and track interleaved single-qubit gates.

    Follows Section IV-A of Li et al. (ASPLOS '19): two-qubit gates form DAG
    vertices with directed edges capturing per-qubit execution order. Single-
    qubit gates do not introduce cross-qubit dependencies and are attached to
    the immediately following two-qubit gate on the same logical qubit (or to
    ``trailing_1q`` if no subsequent two-qubit gate acts on that qubit).

    Returns:
        Tuple ``(dag, two_q_gates, pre_1q_gates, trailing_1q)``:
        - ``dag``: ``nx.DiGraph`` over integer node IDs ``0..M-1``.
        - ``two_q_gates``: maps node ID -> :class:`GateOp`.
        - ``pre_1q_gates``: maps node ID -> list of 1Q gates that must execute
          before that 2Q gate.
        - ``trailing_1q``: list of 1Q gates occurring after the last 2Q gate on
          their respective logical qubits.
    """
    dag = nx.DiGraph()
    two_q_gates: Dict[int, GateOp] = {}
    pre_1q_gates: Dict[int, List[GateOp]] = {}

    last_2q_on_qubit: List[Optional[int]] = [None] * num_logical_qubits
    pending_1q: List[List[GateOp]] = [[] for _ in range(num_logical_qubits)]

    node_id = 0
    for op in ops:
        if len(op.qubits) == 1:
            q = op.qubits[0]
            pending_1q[q].append(op)
        elif len(op.qubits) == 2:
            q1, q2 = op.qubits
            dag.add_node(node_id)
            two_q_gates[node_id] = op

            # Attach pending single-qubit gates on q1 and q2 to this 2Q gate
            attached: List[GateOp] = []
            if pending_1q[q1]:
                attached.extend(pending_1q[q1])
                pending_1q[q1].clear()
            if pending_1q[q2]:
                attached.extend(pending_1q[q2])
                pending_1q[q2].clear()
            pre_1q_gates[node_id] = attached

            prev1 = last_2q_on_qubit[q1]
            prev2 = last_2q_on_qubit[q2]
            if prev1 is not None:
                dag.add_edge(prev1, node_id)
            if prev2 is not None and prev2 != prev1:
                dag.add_edge(prev2, node_id)

            last_2q_on_qubit[q1] = node_id
            last_2q_on_qubit[q2] = node_id
            node_id += 1
        else:
            raise ValueError(f"Unsupported gate arity {len(op.qubits)} for {op}.")

    trailing_1q: List[GateOp] = []
    for q in range(num_logical_qubits):
        trailing_1q.extend(pending_1q[q])

    return dag, two_q_gates, pre_1q_gates, trailing_1q


class SabreRouter:
    """SABRE: SWAP-based BidiREctional heuristic search router (Li et al., ASPLOS '19).

    Default hyperparameters match Section V ("Algorithm Configuration") of the
    paper:
        - ``extended_set_size = 20`` (``|E| = 20``)
        - ``extended_set_weight = 0.5`` (``W = 0.5``)
        - ``decay_delta = 0.001`` (``delta = 0.001``)
        - ``decay_reset_interval = 5`` (reset every 5 search steps or after 2Q gate)
        - ``num_trials = 5`` (5 random initial mappings, best reported)
        - ``bidirectional_rounds = 1`` (forward -> backward -> forward = 3 traversals)
    """

    def __init__(
        self,
        topology: CouplingTopology,
        extended_set_size: int = 20,
        extended_set_weight: float = 0.5,
        decay_delta: float = 0.001,
        decay_reset_interval: int = 5,
        num_trials: int = 5,
        bidirectional_rounds: int = 1,
        heuristic: str = "decay",
        seed: int = 42,
    ) -> None:
        if heuristic not in {"basic", "lookahead", "decay"}:
            raise ValueError(
                f"Unknown heuristic '{heuristic}'. Choose from 'basic', 'lookahead', 'decay'."
            )
        self.topology = topology
        self.extended_set_size = extended_set_size
        self.extended_set_weight = extended_set_weight
        self.decay_delta = decay_delta
        self.decay_reset_interval = decay_reset_interval
        self.num_trials = max(1, num_trials)
        self.bidirectional_rounds = max(0, bidirectional_rounds)
        self.heuristic = heuristic
        self.seed = seed

        # Cache distance matrix as nested Python lists for fast inner-loop indexing
        self._dist_list: List[List[float]] = self._select_distance_matrix().tolist()
        self._hop_list: List[List[float]] = self.topology.distance_matrix.tolist()

    @property
    def router_name(self) -> str:
        return f"SABRE({self.heuristic})"

    def _select_distance_matrix(self) -> np.ndarray:
        """Return the distance matrix used by the heuristic (hop distance D for SABRE)."""
        return self.topology.distance_matrix

    def _swap_edge_penalty(self, u: int, v: int) -> float:
        """Optional per-SWAP additive penalty (0.0 for standard hop-based SABRE)."""
        return 0.0

    def _is_better_result(self, candidate: MappingResult, incumbent: MappingResult) -> bool:
        """Compare two trial results; standard SABRE minimizes SWAPs then depth."""
        if candidate.num_swaps != incumbent.num_swaps:
            return candidate.num_swaps < incumbent.num_swaps
        return candidate.routed_depth < incumbent.routed_depth

    def _get_extended_set(
        self,
        front_layer: Sequence[int],
        successors_map: List[Tuple[int, ...]],
        executed: List[bool],
    ) -> List[int]:
        """Collect up to ``extended_set_size`` closest DAG successors of ``F``."""
        if self.extended_set_size <= 0 or self.heuristic == "basic":
            return []

        front_set = set(front_layer)
        visited: Set[int] = set(front_set)
        queue: deque[int] = deque()
        for node in front_layer:
            for succ in successors_map[node]:
                if not executed[succ] and succ not in visited:
                    visited.add(succ)
                    queue.append(succ)

        extended: List[int] = []
        while queue and len(extended) < self.extended_set_size:
            curr = queue.popleft()
            extended.append(curr)
            for succ in successors_map[curr]:
                if not executed[succ] and succ not in visited:
                    visited.add(succ)
                    queue.append(succ)

        return extended

    def _obtain_candidate_swaps(
        self,
        front_layer: Sequence[int],
        gate_qubits: List[Tuple[int, int]],
        layout: List[int],
    ) -> List[Tuple[int, int]]:
        """Return unique physical edges incident to at least one qubit in ``F``."""
        adj_lists = self.topology._adj_lists
        seen: Set[Tuple[int, int]] = set()
        candidates: List[Tuple[int, int]] = []
        for node in front_layer:
            q1, q2 = gate_qubits[node]
            for phys in (layout[q1], layout[q2]):
                for nbr in adj_lists[phys]:
                    edge = (phys, nbr) if phys < nbr else (nbr, phys)
                    if edge not in seen:
                        seen.add(edge)
                        candidates.append(edge)
        return candidates

    def _evaluate_swap(
        self,
        u: int,
        v: int,
        front_pairs: List[Tuple[int, int]],
        ext_pairs: List[Tuple[int, int]],
        layout: List[int],
        inv_layout: List[int],
        decay: List[float],
    ) -> float:
        """Compute heuristic cost H for candidate SWAP on physical edge ``(u, v)``.

        Implements Equation (1) (basic) and Equation (2) (look-ahead + decay)
        from Li et al. (ASPLOS '19).
        """
        dist = self._dist_list

        # Temporarily apply SWAP (u, v) to logical->physical layout in-place
        lq_u = inv_layout[u]
        lq_v = inv_layout[v]
        if lq_u != -1:
            layout[lq_u] = v
        if lq_v != -1:
            layout[lq_v] = u

        # Front-layer distance sum
        front_sum = 0.0
        for q1, q2 in front_pairs:
            front_sum += dist[layout[q1]][layout[q2]]

        if self.heuristic == "basic":
            score = front_sum
        else:
            cost = front_sum / len(front_pairs)
            if ext_pairs:
                ext_sum = 0.0
                for q1, q2 in ext_pairs:
                    ext_sum += dist[layout[q1]][layout[q2]]
                cost += self.extended_set_weight * (ext_sum / len(ext_pairs))

            if self.heuristic == "decay":
                d_factor = decay[u] if decay[u] >= decay[v] else decay[v]
                score = d_factor * cost
            else:
                score = cost

        # Normalize the per-SWAP noise penalty by |F| so it lives on the same
        # scale as the averaged front-layer cost. Without this, on wide circuits
        # (|F| ~ 30 on 127q QAOA) a distance-reducing SWAP changes the cost by
        # only ~1/|F| while penalty differences between edges stay O(0.1-1),
        # so the router keeps picking the least-noisy edge regardless of
        # progress and oscillates until the anti-oscillation fallback fires.
        penalty = self._swap_edge_penalty(u, v)
        if penalty:
            score += penalty / len(front_pairs)

        # Revert temporary SWAP in-place
        if lq_u != -1:
            layout[lq_u] = u
        if lq_v != -1:
            layout[lq_v] = v

        return score

    def _run_single_pass(
        self,
        dag: nx.DiGraph,
        two_q_gates: Dict[int, GateOp],
        pre_1q_gates: Dict[int, List[GateOp]],
        trailing_1q: Sequence[GateOp],
        num_logical_qubits: int,
        initial_layout: Sequence[int],
        rng: np.random.Generator,
        emit_circuit: bool = True,
    ) -> Tuple[List[GateOp], List[int], int]:
        """Execute Algorithm 1 (one traversal over the circuit DAG).

        Returns:
            Tuple ``(routed_ops, final_layout, num_swaps)``.
        """
        num_phys = self.topology.num_qubits
        num_nodes = len(two_q_gates)

        layout = list(initial_layout)
        inv_layout = [-1] * num_phys
        for lq, pq in enumerate(layout):
            inv_layout[pq] = lq

        routed_ops: List[GateOp] = []
        if num_nodes == 0:
            if emit_circuit:
                for op in trailing_1q:
                    routed_ops.append(
                        GateOp(op.name, (layout[op.qubits[0]],), op.params)
                    )
            return routed_ops, layout, 0

        # Pre-extract fast adjacency arrays for the DAG
        successors_map: List[Tuple[int, ...]] = [
            tuple(dag.successors(i)) for i in range(num_nodes)
        ]
        in_degree: List[int] = [dag.in_degree(i) for i in range(num_nodes)]
        gate_qubits: List[Tuple[int, int]] = [
            (two_q_gates[i].qubits[0], two_q_gates[i].qubits[1])
            for i in range(num_nodes)
        ]
        executed: List[bool] = [False] * num_nodes
        front_layer: List[int] = [i for i in range(num_nodes) if in_degree[i] == 0]

        decay: List[float] = [1.0] * num_phys
        decay_steps = 0
        num_swaps = 0
        swaps_since_progress = 0
        escape_threshold = max(20, 2 * num_phys)

        adj_sets = self.topology._adj_sets
        hop_dist = self._hop_list

        while front_layer:
            # Step 1: Collect all gates in F executable under current mapping
            executable: List[int] = []
            for node in front_layer:
                q1, q2 = gate_qubits[node]
                if layout[q2] in adj_sets[layout[q1]]:
                    executable.append(node)

            if executable:
                exec_set = set(executable)
                front_layer = [n for n in front_layer if n not in exec_set]

                for node in executable:
                    executed[node] = True
                    if emit_circuit:
                        for op1 in pre_1q_gates[node]:
                            routed_ops.append(
                                GateOp(op1.name, (layout[op1.qubits[0]],), op1.params)
                            )
                        op2 = two_q_gates[node]
                        routed_ops.append(
                            GateOp(
                                op2.name,
                                (layout[op2.qubits[0]], layout[op2.qubits[1]]),
                                op2.params,
                            )
                        )

                    for succ in successors_map[node]:
                        in_degree[succ] -= 1
                        if in_degree[succ] == 0:
                            front_layer.append(succ)

                # Reset decay after executing any two-qubit gate (Paper Sec. V)
                if decay_steps > 0:
                    decay = [1.0] * num_phys
                    decay_steps = 0
                swaps_since_progress = 0
                continue

            # Step 2: No gate in F is directly executable -> search candidate SWAPs
            candidates = self._obtain_candidate_swaps(front_layer, gate_qubits, layout)

            if swaps_since_progress >= escape_threshold:
                # Anti-oscillation fallback: strictly reduce hop distance of
                # the closest gate in F so termination is mathematically guaranteed.
                target_node = min(
                    front_layer,
                    key=lambda n: hop_dist[layout[gate_qubits[n][0]]][
                        layout[gate_qubits[n][1]]
                    ],
                )
                tq1, tq2 = gate_qubits[target_node]
                best_edge = min(
                    candidates,
                    key=lambda e: self._hop_distance_after_swap(
                        e[0], e[1], tq1, tq2, layout, inv_layout, hop_dist
                    ),
                )
            else:
                front_pairs = [gate_qubits[n] for n in front_layer]
                ext_nodes = self._get_extended_set(
                    front_layer, successors_map, executed
                )
                ext_pairs = [gate_qubits[n] for n in ext_nodes]

                best_score = math.inf
                best_edges: List[Tuple[int, int]] = []
                for u, v in candidates:
                    score = self._evaluate_swap(
                        u, v, front_pairs, ext_pairs, layout, inv_layout, decay
                    )
                    if score < best_score - 1e-12:
                        best_score = score
                        best_edges = [(u, v)]
                    elif abs(score - best_score) <= 1e-12:
                        best_edges.append((u, v))

                if len(best_edges) == 1:
                    best_edge = best_edges[0]
                else:
                    best_edge = best_edges[int(rng.integers(0, len(best_edges)))]

            # Step 3: Commit chosen SWAP, update mapping & decay
            u, v = best_edge
            lq_u = inv_layout[u]
            lq_v = inv_layout[v]
            inv_layout[u], inv_layout[v] = lq_v, lq_u
            if lq_u != -1:
                layout[lq_u] = v
            if lq_v != -1:
                layout[lq_v] = u

            if emit_circuit:
                routed_ops.append(GateOp("swap", (u, v)))
            num_swaps += 1
            swaps_since_progress += 1

            decay_steps += 1
            if (
                self.decay_reset_interval > 0
                and decay_steps >= self.decay_reset_interval
            ):
                decay = [1.0] * num_phys
                decay_steps = 0
            else:
                decay[u] += self.decay_delta
                decay[v] += self.decay_delta

        # Emit trailing single-qubit gates on final physical locations
        if emit_circuit:
            for op in trailing_1q:
                routed_ops.append(GateOp(op.name, (layout[op.qubits[0]],), op.params))

        return routed_ops, layout, num_swaps

    @staticmethod
    def _hop_distance_after_swap(
        u: int,
        v: int,
        q1: int,
        q2: int,
        layout: List[int],
        inv_layout: List[int],
        hop_dist: List[List[float]],
    ) -> float:
        p1 = layout[q1]
        p2 = layout[q2]
        if p1 == u:
            p1 = v
        elif p1 == v:
            p1 = u
        if p2 == u:
            p2 = v
        elif p2 == v:
            p2 = u
        return hop_dist[p1][p2]

    def _generate_random_layout(
        self,
        num_logical_qubits: int,
        rng: np.random.Generator,
    ) -> List[int]:
        """Sample a random injective logical->physical mapping."""
        return rng.choice(
            self.topology.num_qubits, size=num_logical_qubits, replace=False
        ).tolist()

    def route(
        self,
        ops: Sequence[GateOp],
        num_logical_qubits: int,
        initial_layout: Optional[Sequence[int]] = None,
    ) -> MappingResult:
        """Route a quantum circuit onto ``self.topology`` using bidirectional SABRE.

        Args:
            ops: Sequence of 1-qubit and 2-qubit :class:`GateOp` instructions.
            num_logical_qubits: Number of logical qubits ``n <= N``.
            initial_layout: Optional fixed initial layout ``layout[logical] = physical``.
                If provided, runs a single trial starting from this layout.

        Returns:
            :class:`MappingResult` containing the hardware-compliant routed
            circuit and quantitative evaluation metrics.
        """
        if num_logical_qubits > self.topology.num_qubits:
            raise ValueError(
                f"Circuit requires {num_logical_qubits} qubits, but topology "
                f"'{self.topology.name}' only has {self.topology.num_qubits}."
            )

        t0 = time.perf_counter()

        # Forward DAG and reversed DAG (Section IV-C2)
        fwd_dag, fwd_2q, fwd_pre1q, fwd_trail1q = build_circuit_dag(
            ops, num_logical_qubits
        )
        rev_ops = [op for op in reversed(ops) if op.is_two_qubit]
        rev_dag, rev_2q, rev_pre1q, rev_trail1q = build_circuit_dag(
            rev_ops, num_logical_qubits
        )

        orig_2q_count = len(fwd_2q)
        orig_depth = compute_circuit_depth(ops, num_logical_qubits, swap_depth=3)

        rng = np.random.default_rng(self.seed)
        trials = 1 if initial_layout is not None else self.num_trials

        best_result: Optional[MappingResult] = None

        for _ in range(trials):
            cur_layout = (
                list(initial_layout)
                if initial_layout is not None
                else self._generate_random_layout(num_logical_qubits, rng)
            )

            # Bidirectional forward-backward traversal to optimize initial mapping
            for _round in range(self.bidirectional_rounds):
                _, fwd_final, _ = self._run_single_pass(
                    fwd_dag,
                    fwd_2q,
                    fwd_pre1q,
                    fwd_trail1q,
                    num_logical_qubits,
                    cur_layout,
                    rng,
                    emit_circuit=False,
                )
                _, rev_final, _ = self._run_single_pass(
                    rev_dag,
                    rev_2q,
                    rev_pre1q,
                    rev_trail1q,
                    num_logical_qubits,
                    fwd_final,
                    rng,
                    emit_circuit=False,
                )
                cur_layout = rev_final

            # Final forward traversal emitting the hardware-compliant circuit
            routed_ops, final_layout, num_swaps = self._run_single_pass(
                fwd_dag,
                fwd_2q,
                fwd_pre1q,
                fwd_trail1q,
                num_logical_qubits,
                cur_layout,
                rng,
                emit_circuit=True,
            )

            routed_2q = orig_2q_count + 3 * num_swaps
            overhead_ratio = (
                (3.0 * num_swaps) / orig_2q_count if orig_2q_count > 0 else 0.0
            )
            routed_depth = compute_circuit_depth(
                routed_ops, self.topology.num_qubits, swap_depth=3
            )
            est_fid, log_fid = compute_estimated_fidelity(routed_ops, self.topology)

            candidate = MappingResult(
                routed_ops=routed_ops,
                initial_layout={lq: pq for lq, pq in enumerate(cur_layout)},
                final_layout={lq: pq for lq, pq in enumerate(final_layout)},
                num_swaps=num_swaps,
                original_two_qubit_gates=orig_2q_count,
                routed_two_qubit_gates=routed_2q,
                two_qubit_gate_overhead_ratio=overhead_ratio,
                original_depth=orig_depth,
                routed_depth=routed_depth,
                estimated_fidelity=est_fid,
                log_fidelity=log_fid,
                compile_time_sec=0.0,
                router_name=self.router_name,
            )

            if best_result is None or self._is_better_result(candidate, best_result):
                best_result = candidate

        assert best_result is not None
        best_result.compile_time_sec = time.perf_counter() - t0
        return best_result

    def route_qiskit_circuit(
        self,
        qc: Any,
        decompose_swaps: bool = False,
    ) -> Tuple[Any, MappingResult]:
        """Convenience wrapper that accepts and returns a Qiskit ``QuantumCircuit``."""
        ops, n_qubits = circuit_from_qiskit(qc)
        result = self.route(ops, num_logical_qubits=n_qubits)
        routed_qc = circuit_to_qiskit(
            result.routed_ops,
            num_qubits=self.topology.num_qubits,
            decompose_swaps=decompose_swaps,
        )
        return routed_qc, result


class NoiseAwareSabreRouter(SabreRouter):
    """Noise-Aware SABRE router incorporating per-edge two-qubit gate error rates.

    Extends :class:`SabreRouter` in three ways:
    1. Replaces the hop distance matrix ``D`` with the noise-weighted shortest-
       path distance matrix ``D_noise`` (edge weight ``-ln(1 - eps_e)``).
    2. Penalizes candidate SWAPs on high-error edges proportional to
       ``-3 * ln(1 - eps_e)`` (a SWAP decomposes into 3 CNOTs).
    3. Selects the best trial across bidirectional attempts by maximizing
       expected circuit fidelity (highest ``log_fidelity``).
    """

    def __init__(
        self,
        topology: CouplingTopology,
        extended_set_size: int = 20,
        extended_set_weight: float = 0.5,
        decay_delta: float = 0.001,
        decay_reset_interval: int = 5,
        num_trials: int = 5,
        bidirectional_rounds: int = 1,
        heuristic: str = "decay",
        noise_alpha: float = 0.5,
        swap_noise_weight: float = 0.25,
        seed: int = 42,
    ) -> None:
        self.noise_alpha = noise_alpha
        self.swap_noise_weight = swap_noise_weight
        edge_log_loss = [
            -math.log(1.0 - err) for err in topology.edge_error_rates.values()
        ]
        self._mean_edge_loss = float(np.mean(edge_log_loss)) if edge_log_loss else 1.0
        self._edge_swap_cost: Dict[Tuple[int, int], float] = {
            e: float(-math.log(1.0 - err) / self._mean_edge_loss)
            for e, err in topology.edge_error_rates.items()
        }
        super().__init__(
            topology=topology,
            extended_set_size=extended_set_size,
            extended_set_weight=extended_set_weight,
            decay_delta=decay_delta,
            decay_reset_interval=decay_reset_interval,
            num_trials=num_trials,
            bidirectional_rounds=bidirectional_rounds,
            heuristic=heuristic,
            seed=seed,
        )

    @property
    def router_name(self) -> str:
        return "NoiseAware-SABRE"

    def _select_distance_matrix(self) -> np.ndarray:
        norm_noise = self.topology.noise_distance_matrix / self._mean_edge_loss
        return (1.0 - self.noise_alpha) * self.topology.distance_matrix + (
            self.noise_alpha * norm_noise
        )

    def _swap_edge_penalty(self, u: int, v: int) -> float:
        if self.swap_noise_weight <= 0.0:
            return 0.0
        return self.swap_noise_weight * self._edge_swap_cost[canonical_edge(u, v)]

    def _is_better_result(self, candidate: MappingResult, incumbent: MappingResult) -> bool:
        """Select trial with highest estimated fidelity (log-fidelity), then fewest SWAPs."""
        if abs(candidate.log_fidelity - incumbent.log_fidelity) > 1e-12:
            return candidate.log_fidelity > incumbent.log_fidelity
        return candidate.num_swaps < incumbent.num_swaps
