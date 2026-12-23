"""Construct a population-checked query bank for the external fitted networks."""

from dataclasses import dataclass
from functools import lru_cache
from itertools import combinations
import json
from heapq import heappop, heappush
from pathlib import Path
import sys

import numpy as np

from ci_benchmark.graph import _d_separated, pc_stable


@dataclass
class Node:
    name: str
    kind: str
    card: int
    parents: tuple[int, ...]
    sd: np.ndarray
    coefficients: np.ndarray


class Network:
    def __init__(self, folder):
        self.nodes = []
        for path in sorted(folder.glob("*.txt")):
            name, kind, card, parents, sd, coeff = path.read_text().splitlines()
            self.nodes.append(Node(name, kind, int(card), tuple(map(int, parents.split())),
                                   np.fromstring(sd, sep=" "), np.fromstring(coeff, sep=" ")))
        self.p = len(self.nodes)
        self.cards = [node.card for node in self.nodes]
        self.edges = [(i, j) for j, node in enumerate(self.nodes) for i in node.parents]
        self.topological = self.ancestral_order(self.p)
        self.ancestor_sets = {}
        self.cliques = {}
        for j in self.topological:
            parents = self.nodes[j].parents
            self.ancestor_sets[j] = (1 << j) | _union(self.ancestor_sets[i] for i in parents)
            self.cliques[j] = tuple(combinations((*parents, j), 2))
        self.gaussian = not any(self.cards)
        self.discrete = all(self.cards)
        if self.gaussian:
            columns, _, matrix = self.gaussian_components(
                (), np.zeros((1, 0), int), self.topological)
            order = [columns[i] for i in range(self.p)]
            covariance = matrix[0][np.ix_(order, order)]
            sd = np.sqrt(covariance.diagonal())
            self.correlation = covariance / sd[:, None] / sd[None, :]
        for node in self.nodes:
            if node.card:
                shape = [node.card, *(self.cards[i] for i in node.parents)]
                node.coefficients = node.coefficients.reshape(shape, order="F")
                if not np.allclose(node.coefficients.sum(axis=0), 1):
                    raise ValueError(f"invalid CPT for {node.name}")
            else:
                node.coefficients = node.coefficients.reshape((len(node.sd), -1))

    def ancestral_order(self, limit):
        """Prioritize vertices with more parents inside the growing ancestral set."""
        indegree = [len(node.parents) for node in self.nodes]
        children = [[] for _ in self.nodes]
        for i, j in self.edges:
            children[i].append(j)
        # Prefer parented children once available. Favor roots that unlock more edges.
        def priority(i):
            return (-len(self.nodes[i].parents), -len(children[i]), i)
        ready = []
        for i, degree in enumerate(indegree):
            if degree == 0:
                heappush(ready, priority(i))
        selected = []
        while ready and len(selected) < limit:
            _, _, i = heappop(ready)
            selected.append(i)
            for j in children[i]:
                indegree[j] -= 1
                if indegree[j] == 0:
                    heappush(ready, priority(j))
        if len(selected) != limit:
            raise ValueError("model is not a DAG")
        return selected

    def ancestors(self, variables):
        mask = _union(self.ancestor_sets[k] for k in variables)
        return [j for j in self.topological if mask & (1 << j)]

    def separated(self, i, j, given):
        adjacent = [0] * self.p
        for k in self.ancestors((i, j, *given)):
            for a, b in self.cliques[k]:
                adjacent[a] |= 1 << b
                adjacent[b] |= 1 << a
        visited = _union(1 << k for k in (i, *given))
        frontier = [i]
        while frontier:
            fresh = adjacent[frontier.pop()] & ~visited
            if fresh & (1 << j):
                return False
            visited |= fresh
            while fresh:
                bit = fresh & -fresh
                frontier.append(bit.bit_length() - 1)
                fresh ^= bit
        return True

    def partial_corr(self, i, j, z):
        r = self.correlation
        if not z:
            return float(r[i, j])
        conditioned = r[np.ix_(z, z)]
        left, right = r[i, list(z)], r[j, list(z)]
        weight = np.linalg.solve(conditioned, np.stack((left, right), axis=1))
        left_var = 1.0 - float(left @ weight[:, 0])
        right_var = 1.0 - float(right @ weight[:, 1])
        return float((r[i, j] - left @ weight[:, 1]) / np.sqrt(left_var * right_var))

    def discrete_effect(self, i, j, z):
        keep = (i, j, *z)
        factors = [((k, *self.nodes[k].parents), self.nodes[k].coefficients)
                   for k in self.ancestors(keep)]
        remaining = {v for variables, _ in factors for v in variables} - set(keep)
        while remaining:
            def scope(v):
                return {k for variables, _ in factors if v in variables for k in variables}
            def score(v):
                return np.prod([self.cards[k] for k in scope(v)], dtype=float), v
            v = min(remaining, key=score)
            variables = tuple(sorted(scope(v)))
            if score(v)[0] > 250_000:
                return 0.0
            joint = _multiply(variables, [(vs, fact) for vs, fact in factors if v in vs])
            factors = [(vs, fact) for vs, fact in factors if v not in vs]
            factors.append((tuple(k for k in variables if k != v), joint.sum(axis=variables.index(v))))
            remaining.remove(v)
        table = _multiply(keep, factors).reshape(self.cards[i], self.cards[j], -1)
        masses = table.sum(axis=(0, 1))
        # Maximum conditional probability residual in a conditioning cell of positive mass.
        present = masses > 1e-8
        conditional = table[:, :, present] / masses[present]
        residual = conditional - conditional.sum(axis=0) * conditional.sum(axis=1, keepdims=True)
        return float(np.max(np.abs(residual), initial=0.0))

    def gaussian_components(self, discrete, states, continuous):
        """Means and covariance matrices given discrete states in a CLG submodel."""
        order = {k: a for a, k in enumerate(continuous)}
        discrete_order = {k: a for a, k in enumerate(discrete)}
        count = len(continuous)
        mean = np.zeros((len(states), count))
        total_effect = np.zeros((len(states), count, count))
        for k in continuous:
            node = self.nodes[k]
            col = order[k]
            dparents = [j for j in node.parents if self.cards[j]]
            gparents = [j for j in node.parents if not self.cards[j]]
            config = np.zeros(len(states), dtype=int)
            stride = 1
            for parent in dparents:
                config += stride * states[:, discrete_order[parent]]
                stride *= self.cards[parent]
            coeff = node.coefficients.reshape((len(node.sd), -1))[config]
            mean[:, col] = coeff[:, 0]
            total_effect[:, col, col] = node.sd[config]
            for v, parent in enumerate(gparents, 1):
                parent_col = order[parent]
                mean[:, col] += coeff[:, v] * mean[:, parent_col]
                total_effect[:, col, :] += coeff[:, v, None] * total_effect[:, parent_col, :]
        return order, mean, total_effect @ total_effect.transpose(0, 2, 1)

    def mixed_effect(self, i, j, z):
        relevant = self.ancestors((i, j, *z))
        discrete = [k for k in relevant if self.cards[k]]
        continuous = [k for k in relevant if not self.cards[k]]
        states = np.zeros((1, 0), dtype=int)
        mass = np.ones(1)
        for col, k in enumerate(discrete):
            card = self.cards[k]
            if len(states) * card > 50_000:
                return 0.0
            node = self.nodes[k]
            weights = node.coefficients[(slice(None), *(states[:, discrete.index(v)] for v in node.parents))]
            weights = np.broadcast_to(weights[:, None] if weights.ndim == 1 else weights,
                                      (card, len(states)))
            children, old = np.nonzero(weights)
            mass = mass[old] * weights[children, old]
            states = np.column_stack((states[old], children))
            if states.shape[1] != col + 1:
                raise ValueError("invalid configuration expansion")
        if not np.isclose(mass.sum(), 1.0, atol=1e-5):
            raise ValueError("discrete ancestral support does not sum to one")
        dcols = {k: a for a, k in enumerate(discrete)}
        gcols, means, covariance = self.gaussian_components(discrete, states, continuous)
        dz = [dcols[k] for k in z if k in dcols]
        cz = [gcols[k] for k in z if k in gcols]
        if dz:
            _, groups = np.unique(states[:, dz], axis=0, return_inverse=True)
        else:
            groups = np.zeros(len(states), dtype=int)
        group_mass = np.bincount(groups, weights=mass)
        effects = []
        for stratum in np.argsort(-group_mass)[:min(8, len(group_mass))]:
            use = groups == stratum
            if group_mass[stratum] <= 1e-8:
                continue
            weights = mass[use] / group_mass[stratum]
            means_s = means[use]
            cov_s = covariance[use]
            if cz:
                # Use a conditioning point centered in the mixture. Skip singular
                # components, since the conditioning density can then need a
                # separate disintegration into strata with different dimensions.
                obs = weights @ means_s[:, cz]
                condition_cov = cov_s[:, cz][:, :, cz]
                if np.any(np.linalg.eigvalsh(condition_cov) <= 1e-12):
                    continue
                sign, logdet = np.linalg.slogdet(condition_cov)
                if np.any(sign != 1):
                    continue
                centered = obs - means_s[:, cz]
                transformed = np.linalg.solve(condition_cov, centered[:, :, None])[:, :, 0]
                likelihood = -0.5 * (logdet + np.sum(centered * transformed, axis=1))
                weights *= np.exp(likelihood - np.max(likelihood))
                weights /= weights.sum()
                gain = np.linalg.solve(condition_cov, cov_s[:, cz, :])
                means_s = means_s + np.einsum("mij,mi->mj", gain, centered)
                cov_s = cov_s - cov_s[:, :, cz] @ gain
            def moments(k):
                if k in dcols:
                    observed = states[use, dcols[k]]
                    value = observed[:, None] == np.arange(self.cards[k])
                    return value, np.zeros(value.shape)
                col = gcols[k]
                return means_s[:, col, None], cov_s[:, col, col, None]
            a, va = moments(i)
            b, vb = moments(j)
            a = a - weights @ a
            b = b - weights @ b
            vi = weights @ (a*a + va)
            vj = weights @ (b*b + vb)
            between = (weights[:, None] * a).T @ b
            if i in gcols and j in gcols:
                between += weights @ cov_s[:, gcols[i], gcols[j]]
            norm = np.sqrt(np.maximum(0.0, vi[:, None] * vj))
            corr = np.divide(between, norm, out=np.zeros_like(between), where=norm > 1e-10)
            effects.append(np.max(np.abs(corr)))
        return float(max(effects, default=0.0))


def _union(bits):
    mask = 0
    for bit in bits:
        mask |= bit
    return mask


def _multiply(scope, factors):
    """Align arrays to one scope, retaining requested output axes."""
    joint = 1.0
    for variables, potential in factors:
        order = sorted(range(len(variables)), key=lambda index: scope.index(variables[index]))
        shape = [1] * len(scope)
        for i, size in zip(variables, potential.shape):
            shape[scope.index(i)] = size
        joint = joint * potential.transpose(order).reshape(shape)
    return joint


def _truth(network, given):
    i, j, z = given
    if network.separated(i, j, z):
        if network.gaussian and abs(network.partial_corr(i, j, z)) > 1e-10:
            raise ValueError("d-separation is inconsistent with the Gaussian covariance")
        return True, None, "d-separation"
    if network.gaussian:
        return False, abs(network.partial_corr(i, j, z)), "Gaussian partial correlation"
    if network.discrete:
        return False, network.discrete_effect(i, j, z), "CPT conditional probability residual"
    return False, network.mixed_effect(i, j, z), "conditional Gaussian mixture correlation"


def query_bank(network, seed=2026122319, per_class=4):
    """Select balanced, frozen queries before any test sees any sample."""
    rng = np.random.default_rng(seed)
    pairs = list(combinations(range(network.p), 2))
    bank = []

    def diversify(candidates, count):
        pair_count, shape_count = {}, {}
        selected = []
        for _ in range(count):
            def signature(row):
                i, j, z = row["i"], row["j"], row["z"]
                shape = bool(network.cards[i]) + bool(network.cards[j]), sum(
                    bool(network.cards[k]) for k in z)
                return (i, j), shape

            def priority(row):
                pair, shape = signature(row)
                return pair_count.get(pair, 0), shape_count.get(shape, 0)

            row = min(candidates, key=priority)
            candidates.remove(row)
            selected.append(row)
            pair, shape = signature(row)
            pair_count[pair] = pair_count.get(pair, 0) + 1
            shape_count[shape] = shape_count.get(shape, 0) + 1
        return selected

    for order in range(3):
        found = {True: [], False: []}
        target = 2 * per_class
        seen = set()
        # Random proposals, with deduplication. Enumerate the small query universes.
        def proposals():
            if network.p <= 27:
                keys = [(i, j, z) for i, j in pairs for z in combinations(
                    [k for k in range(network.p) if k not in (i, j)], order)]
                return (keys[index] for index in rng.permutation(len(keys)))
            def sample():
                for _ in range(8000):
                    nodes = rng.choice(network.p, order + 2, replace=False)
                    i, j = sorted(nodes[:2])
                    yield int(i), int(j), nodes[2:]
            return sample()
        for i, j, raw_z in proposals():
            z = tuple(sorted(map(int, raw_z)))
            key = i, j, z
            if key in seen:
                continue
            seen.add(key)
            null = network.separated(i, j, z)
            if len(found[null]) >= target:
                continue
            label, effect, proof = _truth(network, key)
            if not label and (not np.isfinite(effect) or effect < 1e-7):
                continue
            if null != _d_separated(network.edges, i, j, z):
                raise ValueError(f"independent d-separation check failed at {key}")
            found[label].append(dict(i=i, j=j, z=list(z), is_null=label, proof=proof, effect=effect))
            if all(len(values) == target for values in found.values()):
                break
        count = min(per_class, *map(len, found.values()))
        if count:
            bank.extend(diversify(found[True], count) + diversify(found[False], count))
    return bank


def make_truth(folder, destination):
    network = Network(folder)
    source = folder.name
    graph = sorted(tuple(sorted(e)) for e in network.edges)
    search_nodes = sorted(network.ancestral_order(min(12, network.p)))
    index = {node: col for col, node in enumerate(search_nodes)}
    search_graph = sorted((index[i], index[j]) for i, j in graph if i in index and j in index)
    if any(i not in index for i, j in network.edges if j in index):
        raise ValueError("search nodes are not ancestral")

    def oracle(i, j, z):
        query = search_nodes[i], search_nodes[j], tuple(search_nodes[k] for k in z)
        label = network.separated(*query)
        if label != _d_separated(network.edges, *query):
            raise ValueError(f"independent d-separation check failed at {query}")
        return float(label)

    fit = pc_stable(len(search_nodes), oracle, 0.05, 2)
    bank = query_bank(network)
    if not bank:
        raise ValueError(f"unable to verify any balanced truth stratum for {source}")
    output = dict(source=source, names=[node.name for node in network.nodes],
                  types=[node.kind for node in network.nodes], graph=graph,
                  search_nodes=search_nodes, search_graph=search_graph,
                  search_oracle=sorted(fit.skeleton), search_oracle_queries=sum(fit.calls_by_order),
                  oracle_kind="graph d-separation", bank=bank)
    path = destination / f"{source}.json"
    path.write_text(json.dumps(output, indent=2, allow_nan=False) + "\n")
    print(source, [sum(len(row["z"]) == q for row in bank) for q in range(3)],
          len(search_graph), len(fit.skeleton), fit.calls_by_order, flush=True)


if __name__ == "__main__":
    model_dir, truth_dir = map(Path, sys.argv[1:])
    truth_dir.mkdir()
    for source_dir in sorted(model_dir.iterdir()):
        make_truth(source_dir, truth_dir)
