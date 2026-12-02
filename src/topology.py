"""Hardware coupling graph topologies and distance matrices for NISQ devices.

Implements:
- Undirected coupling graphs for 5-qubit, 20-qubit (IBM Q20 Tokyo from the SABRE
  paper), 27-qubit (IBM Falcon Heavy-Hex), and 127-qubit (IBM Eagle Heavy-Hex)
  quantum processors.
- All-Pairs Shortest Path (APSP) distance matrix ``D`` via the Floyd-Warshall
  algorithm (Section IV-A of Li et al., ASPLOS '19).
- Noise-weighted shortest-path distance matrix ``D_noise`` parameterized by
  per-edge two-qubit gate error rates using additive negative log-fidelity
  weights ``w(u, v) = -ln(1 - eps_{u, v})``.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, Iterable, List, Optional, Sequence, Tuple

import networkx as nx
import numpy as np

Edge = Tuple[int, int]


def canonical_edge(u: int, v: int) -> Edge:
    """Return an undirected edge in canonical sorted order ``(min(u, v), max(u, v))``."""
    return (u, v) if u <= v else (v, u)


def floyd_warshall(
    num_qubits: int,
    edges: Iterable[Edge],
    edge_weights: Optional[Dict[Edge, float]] = None,
) -> np.ndarray:
    """Compute the All-Pairs Shortest Path (APSP) distance matrix via Floyd-Warshall.

    Follows Section IV-A of Li et al. (ASPLOS '19): each edge in the unweighted
    coupling graph has distance 1 (representing one SWAP required to move a
    logical qubit across that edge), yielding ``O(N^3)`` preprocessing time.

    Args:
        num_qubits: Total number of physical qubits ``N``.
        edges: Iterable of undirected physical coupling edges ``(u, v)``.
        edge_weights: Optional mapping from canonical edge ``(u, v)`` to positive
            edge weight. If omitted, every edge has unit weight ``1.0``.

    Returns:
        A symmetric ``(N, N)`` ``np.float64`` array ``D`` where ``D[i, j]`` is
        the shortest-path distance between physical qubits ``i`` and ``j``.
    """
    dist = np.full((num_qubits, num_qubits), np.inf, dtype=np.float64)
    np.fill_diagonal(dist, 0.0)

    for u, v in edges:
        e = canonical_edge(u, v)
        w = 1.0 if edge_weights is None else float(edge_weights[e])
        if w <= 0.0:
            raise ValueError(f"Edge weight for {e} must be positive, got {w}.")
        if w < dist[u, v]:
            dist[u, v] = w
            dist[v, u] = w

    # Vectorized Floyd-Warshall inner update: O(N^3), fast in NumPy for N <= 127+
    for k in range(num_qubits):
        via_k = dist[:, k : k + 1] + dist[k : k + 1, :]
        np.minimum(dist, via_k, out=dist)

    return dist


def generate_realistic_edge_errors(
    edges: Sequence[Edge],
    seed: int = 42,
    base_low: float = 0.005,
    base_high: float = 0.018,
    hotspot_fraction: float = 0.15,
    hotspot_low: float = 0.030,
    hotspot_high: float = 0.060,
) -> Dict[Edge, float]:
    """Generate realistic heterogeneous NISQ two-qubit gate error rates.

    Real superconducting processors exhibit significant spatial variation in
    two-qubit gate fidelity, with most couplers near median error (~0.5%-1.8%)
    and a subset of "hotspot" couplers exhibiting elevated error (~3%-6%).

    Args:
        edges: Sequence of undirected coupling edges.
        seed: Random seed for reproducibility.
        base_low: Lower bound for nominal edge error rate.
        base_high: Upper bound for nominal edge error rate.
        hotspot_fraction: Fraction of edges designated as noisy hotspots.
        hotspot_low: Lower bound for hotspot edge error rate.
        hotspot_high: Upper bound for hotspot edge error rate.

    Returns:
        Dictionary mapping canonical edge ``(u, v)`` to error rate in ``(0, 1)``.
    """
    rng = np.random.default_rng(seed)
    canon_edges = sorted({canonical_edge(u, v) for u, v in edges})
    n_edges = len(canon_edges)
    errors = rng.uniform(base_low, base_high, size=n_edges)

    n_hotspots = max(1, int(round(n_edges * hotspot_fraction))) if n_edges > 2 else 0
    if n_hotspots > 0:
        hotspot_indices = rng.choice(n_edges, size=n_hotspots, replace=False)
        errors[hotspot_indices] = rng.uniform(
            hotspot_low, hotspot_high, size=n_hotspots
        )

    return {
        edge: float(np.clip(err, 1e-6, 0.99))
        for edge, err in zip(canon_edges, errors)
    }


@dataclass
class CouplingTopology:
    """Quantum device coupling graph with hop and noise-weighted distance matrices.

    Attributes:
        name: Human-readable topology identifier.
        num_qubits: Number of physical qubits ``N``.
        graph: Undirected NetworkX graph representing symmetric two-qubit coupling.
        edge_error_rates: Mapping from canonical edge ``(u, v)`` to two-qubit
            gate error rate ``eps_{u, v} in (0, 1)``.
        single_qubit_error_rate: Average single-qubit gate error rate.
        distance_matrix: ``(N, N)`` hop-count shortest-path matrix ``D``.
        noise_distance_matrix: ``(N, N)`` noise-weighted shortest-path matrix
            ``D_noise`` computed with edge weights ``-ln(1 - eps_{u, v})``.
    """

    name: str
    num_qubits: int
    graph: nx.Graph
    edge_error_rates: Dict[Edge, float]
    single_qubit_error_rate: float = 1e-3
    distance_matrix: np.ndarray = field(init=False)
    noise_distance_matrix: np.ndarray = field(init=False)
    _adj_sets: List[set[int]] = field(init=False, repr=False)
    _adj_lists: List[Tuple[int, ...]] = field(init=False, repr=False)

    def __post_init__(self) -> None:
        edges = [canonical_edge(u, v) for u, v in self.graph.edges()]
        if len(self.graph.nodes) != self.num_qubits:
            raise ValueError(
                f"Expected {self.num_qubits} nodes, got {len(self.graph.nodes)}."
            )
        if not nx.is_connected(self.graph):
            raise ValueError(f"Coupling graph '{self.name}' must be connected.")

        # Validate & normalize edge error rates
        normalized_errors: Dict[Edge, float] = {}
        for e in edges:
            if e not in self.edge_error_rates:
                raise ValueError(f"Missing error rate for edge {e}.")
            err = float(self.edge_error_rates[e])
            if not (0.0 < err < 1.0):
                raise ValueError(f"Edge error rate for {e} must be in (0, 1), got {err}.")
            normalized_errors[e] = err
        self.edge_error_rates = normalized_errors

        # Precompute unweighted hop distance matrix D (Floyd-Warshall)
        self.distance_matrix = floyd_warshall(self.num_qubits, edges)

        # Precompute noise-weighted distance matrix D_noise (Floyd-Warshall)
        # Edge weight = -ln(1 - eps_e), proportional to additive log-infidelity
        noise_weights: Dict[Edge, float] = {
            e: float(-np.log(1.0 - err)) for e, err in self.edge_error_rates.items()
        }
        self.noise_distance_matrix = floyd_warshall(
            self.num_qubits, edges, edge_weights=noise_weights
        )

        # Fast adjacency lookup structures for inner routing loops
        self._adj_sets = [set(self.graph.neighbors(i)) for i in range(self.num_qubits)]
        self._adj_lists = [
            tuple(sorted(self.graph.neighbors(i))) for i in range(self.num_qubits)
        ]

    def is_connected(self, u: int, v: int) -> bool:
        """Return True iff physical qubits ``u`` and ``v`` share a coupler."""
        return v in self._adj_sets[u]

    def neighbors(self, u: int) -> Tuple[int, ...]:
        """Return the sorted tuple of physical neighbors of qubit ``u``."""
        return self._adj_lists[u]

    def get_edge_error(self, u: int, v: int) -> float:
        """Return the two-qubit gate error rate on physical edge ``(u, v)``."""
        return self.edge_error_rates[canonical_edge(u, v)]

    def to_coupling_map(self) -> List[List[int]]:
        """Return a bidirectional edge list compatible with ``qiskit.transpiler.CouplingMap``."""
        coupling_map: List[List[int]] = []
        for u, v in sorted(canonical_edge(a, b) for a, b in self.graph.edges()):
            coupling_map.append([u, v])
            coupling_map.append([v, u])
        return coupling_map


def _build_topology(
    name: str,
    num_qubits: int,
    edges: Sequence[Edge],
    edge_error_rates: Optional[Dict[Edge, float]] = None,
    single_qubit_error_rate: float = 1e-3,
    seed: int = 42,
) -> CouplingTopology:
    """Construct a :class:`CouplingTopology` from node count and edge list."""
    graph = nx.Graph()
    graph.add_nodes_from(range(num_qubits))
    canon_edges = [canonical_edge(u, v) for u, v in edges]
    graph.add_edges_from(canon_edges)

    if edge_error_rates is None:
        errors = generate_realistic_edge_errors(canon_edges, seed=seed)
    else:
        errors = {canonical_edge(u, v): float(err) for (u, v), err in edge_error_rates.items()}

    return CouplingTopology(
        name=name,
        num_qubits=num_qubits,
        graph=graph,
        edge_error_rates=errors,
        single_qubit_error_rate=single_qubit_error_rate,
    )


def create_5q_linear_topology(
    edge_error_rates: Optional[Dict[Edge, float]] = None,
    seed: int = 42,
) -> CouplingTopology:
    """Create a 5-qubit linear nearest-neighbor chain ``0-1-2-3-4``."""
    edges = [(0, 1), (1, 2), (2, 3), (3, 4)]
    return _build_topology("5q_linear", 5, edges, edge_error_rates, seed=seed)


def create_5q_t_topology(
    edge_error_rates: Optional[Dict[Edge, float]] = None,
    seed: int = 42,
) -> CouplingTopology:
    """Create a 5-qubit IBM T-shaped topology (e.g., ibmq_vigo / ibmq_valencia)."""
    edges = [(0, 1), (1, 2), (1, 3), (3, 4)]
    return _build_topology("5q_t", 5, edges, edge_error_rates, seed=seed)


def create_ibm_tokyo_20q(
    edge_error_rates: Optional[Dict[Edge, float]] = None,
    seed: int = 42,
) -> CouplingTopology:
    """Create the 20-qubit IBM Q20 Tokyo topology evaluated in the SABRE paper (Fig. 2)."""
    edges: List[Edge] = [
        # Horizontal edges (4 rows of 5 qubits)
        (0, 1), (1, 2), (2, 3), (3, 4),
        (5, 6), (6, 7), (7, 8), (8, 9),
        (10, 11), (11, 12), (12, 13), (13, 14),
        (15, 16), (16, 17), (17, 18), (18, 19),
        # Vertical edges
        (0, 5), (1, 6), (2, 7), (3, 8), (4, 9),
        (5, 10), (6, 11), (7, 12), (8, 13), (9, 14),
        (10, 15), (11, 16), (12, 17), (13, 18), (14, 19),
        # Diagonal couplers in Q20 Tokyo
        (1, 7), (2, 6), (3, 9), (4, 8),
        (5, 11), (6, 10), (7, 13), (8, 12),
        (11, 17), (12, 16), (13, 19), (14, 18),
    ]
    return _build_topology("ibm_tokyo_20q", 20, edges, edge_error_rates, seed=seed)


def create_ibm_heavy_hex_27q(
    edge_error_rates: Optional[Dict[Edge, float]] = None,
    seed: int = 42,
) -> CouplingTopology:
    """Create the 27-qubit IBM Falcon Heavy-Hex coupling topology.

    Matches the standard IBM Falcon 27-qubit architecture (e.g., ``ibmq_toronto``,
    ``ibm_hanoi``, ``ibm_cairo``, ``ibm_kolkata``) with 27 qubits, 28 couplers,
    max degree 3, and two 12-qubit heavy-hex cycles.
    """
    edges: List[Edge] = [
        (0, 1), (1, 2), (1, 4),
        (2, 3), (3, 5),
        (4, 7), (6, 7), (7, 10),
        (5, 8), (8, 9), (8, 11),
        (10, 12), (12, 13), (12, 15),
        (11, 14), (13, 14), (14, 16),
        (15, 18), (17, 18), (18, 21),
        (16, 19), (19, 20), (19, 22),
        (21, 23), (23, 24), (24, 25),
        (22, 25), (25, 26),
    ]
    return _build_topology("ibm_heavy_hex_27q", 27, edges, edge_error_rates, seed=seed)


def create_ibm_heavy_hex_127q(
    edge_error_rates: Optional[Dict[Edge, float]] = None,
    seed: int = 42,
) -> CouplingTopology:
    """Create the 127-qubit IBM Eagle Heavy-Hex coupling topology.

    Matches the standard IBM Eagle r3 127-qubit processor layout (e.g.,
    ``ibm_brisbane``, ``ibm_sherbrooke``, ``ibm_kyoto``, ``ibm_osaka``) with
    127 physical qubits, 144 couplers, and max degree 3.
    """
    edges: List[Edge] = []

    # 7 horizontal qubit chains
    horizontal_rows: List[Tuple[int, int]] = [
        (0, 13),     # Row 0: 14 qubits (0..13)
        (18, 32),    # Row 2: 15 qubits (18..32)
        (37, 51),    # Row 4: 15 qubits (37..51)
        (56, 70),    # Row 6: 15 qubits (56..70)
        (75, 89),    # Row 8: 15 qubits (75..89)
        (94, 108),   # Row 10: 15 qubits (94..108)
        (113, 126),  # Row 12: 14 qubits (113..126)
    ]
    for start, end in horizontal_rows:
        for q in range(start, end):
            edges.append((q, q + 1))

    # 6 vertical bridge rows (4 bridge qubits each, connecting alternating columns)
    bridges: List[Tuple[int, int, int]] = [
        # (bridge_qubit, upper_qubit, lower_qubit)
        # Bridge 0-2
        (14, 0, 18), (15, 4, 22), (16, 8, 26), (17, 12, 30),
        # Bridge 2-4
        (33, 20, 39), (34, 24, 43), (35, 28, 47), (36, 32, 51),
        # Bridge 4-6
        (52, 37, 56), (53, 41, 60), (54, 45, 64), (55, 49, 68),
        # Bridge 6-8
        (71, 58, 77), (72, 62, 81), (73, 66, 85), (74, 70, 89),
        # Bridge 8-10
        (90, 75, 94), (91, 79, 98), (92, 83, 102), (93, 87, 106),
        # Bridge 10-12
        (109, 96, 114), (110, 100, 118), (111, 104, 122), (112, 108, 126),
    ]
    for bridge_q, upper_q, lower_q in bridges:
        edges.append((upper_q, bridge_q))
        edges.append((bridge_q, lower_q))

    return _build_topology("ibm_heavy_hex_127q", 127, edges, edge_error_rates, seed=seed)


def get_topology(
    name: str,
    edge_error_rates: Optional[Dict[Edge, float]] = None,
    seed: int = 42,
) -> CouplingTopology:
    """Factory function to construct a named :class:`CouplingTopology`.

    Supported names:
        ``"5q_linear"``, ``"5q_t"``, ``"ibm_tokyo_20q"``,
        ``"ibm_heavy_hex_27q"``, ``"ibm_heavy_hex_127q"``.
    """
    builders = {
        "5q_linear": create_5q_linear_topology,
        "5q_t": create_5q_t_topology,
        "ibm_tokyo_20q": create_ibm_tokyo_20q,
        "ibm_heavy_hex_27q": create_ibm_heavy_hex_27q,
        "ibm_heavy_hex_127q": create_ibm_heavy_hex_127q,
    }
    key = name.lower()
    if key not in builders:
        raise ValueError(
            f"Unknown topology '{name}'. Choose from: {', '.join(sorted(builders))}."
        )
    return builders[key](edge_error_rates=edge_error_rates, seed=seed)
