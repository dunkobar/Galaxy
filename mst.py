"""Minimum spanning tree of stars (step 2).

Points are (x, y, z) tuples; the graph is complete and the weight of an
edge is the Euclidean distance. Edges are returned as (i, j, length),
where i and j are indexes into the list of points.

prim_mst     - the real implementation, O(n^2).
kruskal_mst  - an independent second implementation, used only by tests
               to cross-check Prim (it is O(n^2 log n)).
"""

import math


def prim_mst(points, start=0):
    """Prim's algorithm on the complete graph, array version.

    best_dist[v] = distance from v to the closest vertex already in the tree
    best_from[v] = which tree vertex that is.
    Each of the n-1 rounds scans all vertices twice (pick the closest
    outside vertex, then update the others): O(n) per round, O(n^2) total.
    `start` only changes tie-breaking; every valid start produces an MST.
    """
    n = len(points)
    if n < 2:
        return []
    if isinstance(start, bool) or not isinstance(start, int) or not 0 <= start < n:
        raise ValueError(f"start must be an integer from 0 to {n - 1}.")

    in_tree = [False] * n
    best_dist = [math.inf] * n
    best_from = [-1] * n

    in_tree[start] = True
    for v in range(n):
        if v != start:
            best_dist[v] = math.dist(points[start], points[v])
            best_from[v] = start

    edges = []
    for _ in range(n - 1):
        # pick the closest vertex that is not in the tree yet
        u = -1
        for v in range(n):
            rank_v = (v - start) % n
            rank_u = (u - start) % n if u != -1 else n
            if not in_tree[v] and (
                    u == -1 or best_dist[v] < best_dist[u] or
                    (best_dist[v] == best_dist[u] and rank_v < rank_u)):
                u = v
        in_tree[u] = True
        edges.append((best_from[u], u, best_dist[u]))
        # u joined the tree, so it may be a closer neighbour for others
        for v in range(n):
            if not in_tree[v]:
                d = math.dist(points[u], points[v])
                if d < best_dist[v]:
                    best_dist[v] = d
                    best_from[v] = u
    return edges


def mst_variants(points, max_variants=64):
    """Return distinct MSTs and whether the set is exhaustive.

    For up to 32 points, enumerate equal-cost edge exchanges from Prim's tree,
    stopping at `max_variants`. Larger graphs use up to 4 Prim start points
    as a bounded sample. Every returned graph is a minimum spanning tree.
    """
    n = len(points)
    if isinstance(max_variants, bool) or not isinstance(max_variants, int) or max_variants < 1:
        raise ValueError("max_variants must be a positive whole number.")
    if n < 2:
        return [[]], True

    if n > 32:
        root_count = min(n, 4)
        roots = [round(i * (n - 1) / (root_count - 1))
                 for i in range(root_count)]
        variants = []
        seen = set()
        for root in roots:
            edges = prim_mst(points, start=root)
            signature = tuple(sorted((min(a, b), max(a, b)) for a, b, _ in edges))
            if signature not in seen:
                seen.add(signature)
                variants.append(edges)
        return variants, False

    all_edges = [
        (math.dist(points[a], points[b]), a, b)
        for a in range(n) for b in range(a + 1, n)
    ]
    variants = [prim_mst(points)]
    seen = {tuple(sorted((min(a, b), max(a, b)) for a, b, _ in variants[0]))}
    pending = [variants[0]]

    while pending:
        tree = pending.pop(0)
        tree_keys = {(min(a, b), max(a, b)) for a, b, _ in tree}
        adjacency = [[] for _ in range(n)]
        for edge in tree:
            a, b, _ = edge
            adjacency[a].append((b, edge))
            adjacency[b].append((a, edge))

        for distance, a, b in all_edges:
            if (a, b) in tree_keys:
                continue
            parents = [None] * n
            parents[a] = (a, None)
            stack = [a]
            while stack and parents[b] is None:
                current = stack.pop()
                for neighbor, edge in adjacency[current]:
                    if parents[neighbor] is None:
                        parents[neighbor] = (current, edge)
                        stack.append(neighbor)

            path = []
            current = b
            while current != a:
                current, edge = parents[current]
                path.append(edge)
            longest = max(edge[2] for edge in path)
            if distance != longest:
                continue

            for removed in path:
                if removed[2] != distance:
                    continue
                removed_key = (min(removed[0], removed[1]),
                               max(removed[0], removed[1]))
                candidate = [
                    edge for edge in tree
                    if (min(edge[0], edge[1]), max(edge[0], edge[1])) != removed_key
                ]
                candidate.append((a, b, distance))
                signature = tuple(sorted(
                    (min(i, j), max(i, j)) for i, j, _ in candidate
                ))
                if signature in seen:
                    continue
                if len(variants) == max_variants:
                    return variants, False
                seen.add(signature)
                variants.append(candidate)
                pending.append(candidate)

    return variants, True


def kruskal_mst(points):
    """Kruskal's algorithm with union-find. Used to cross-check Prim."""
    n = len(points)
    if n < 2:
        return []

    all_edges = []
    for i in range(n):
        for j in range(i + 1, n):
            all_edges.append((math.dist(points[i], points[j]), i, j))
    all_edges.sort()

    parent = list(range(n))

    def find(a):
        while parent[a] != a:
            parent[a] = parent[parent[a]]
            a = parent[a]
        return a

    edges = []
    for d, i, j in all_edges:
        ri, rj = find(i), find(j)
        if ri != rj:
            parent[ri] = rj
            edges.append((i, j, d))
            if len(edges) == n - 1:
                break
    return edges


def total_length(edges):
    return sum(e[2] for e in edges)