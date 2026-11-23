"""Glue between the web page (JavaScript) and the core modules.

Runs inside Pyodide in the browser, but is plain Python, so it is tested
with unittest like everything else. Every method returns a JSON *string*
(simple and safe to pass across the Python/JavaScript boundary).

The session exposes snapshots, demo data, star editing, and CSV save/load/import
to the browser UI.
"""

import hashlib
import json
import math
import random
from dataclasses import asdict

from Analysis import clamp_k, cluster_labels, compute_stats
from Galaxy import Galaxy, GalaxyError
from mst import mst_variants
from storage import StorageError, export_csv_text, import_csv_text, load_csv_text

MAX_DEMO_STARS = 1000


def _ok(**extra):
    return json.dumps({"ok": True, **extra}, allow_nan=False)


def _err(message):
    return json.dumps({"ok": False, "error": message})


def _as_int(value):
    """int for whole numbers (JS sends numbers as int or float), else None."""
    if isinstance(value, bool):
        return None
    if isinstance(value, int):
        return value
    if isinstance(value, float) and value.is_integer():
        return int(value)
    return None


def _mst_identifier(stars, edges):
    """Return a stable ID for one tree over a canonical ordered star set."""
    star_data = [
        [name] + [0.0 if coordinate == 0 else coordinate for coordinate in coords]
        for name, coords in stars
    ]
    edge_data = sorted(
        sorted((stars[a][0], stars[b][0]))
        for a, b, _ in edges
    )
    payload = json.dumps(
        {"stars": star_data, "edges": edge_data},
        ensure_ascii=False,
        allow_nan=False,
        separators=(",", ":"),
    )
    digest = hashlib.sha256(payload.encode("utf-8")).hexdigest()[:12].upper()
    return "MST-" + digest


class Session:
    """The galaxy the page is currently showing."""

    def __init__(self):
        self.galaxy = Galaxy("Untitled")
        self.k = 1            # number of clusters wanted (used from step 5d)
        self._tree = None     # cached MST; reset whenever the stars change
        self._tree_variants = None
        self._tree_variants_complete = False

    # ---------------------------------------------------------- changes

    def clear(self):
        self.galaxy = Galaxy("Untitled")
        self._tree = None
        self._tree_variants = None
        self._tree_variants_complete = False
        return _ok()

    def _change(self, operation, *args):
        """Run a galaxy change; on success forget the cached tree.

        A rejected change leaves the galaxy untouched (Galaxy guarantees
        this), so the cache stays valid and the user sees the reason.
        """
        try:
            operation(*args)
        except GalaxyError as e:
            return _err(str(e))
        self._tree = None
        self._tree_variants = None
        self._tree_variants_complete = False
        return _ok()

    def add_star(self, name, x, y, z):
        return self._change(self.galaxy.add_star, name, x, y, z)

    def remove_star(self, name):
        return self._change(self.galaxy.remove_star, name)

    def edit_star(self, name, x, y, z, new_name=None):
        return self._change(self.galaxy.edit_star, name, x, y, z, new_name)

    def export_csv(self):
        return _ok(csv=export_csv_text(self.galaxy))

    def import_csv(self, text):
        working = Galaxy(self.galaxy.name)
        for name, (x, y, z) in self.galaxy.stars():
            working.add_star(name, x, y, z)
        try:
            result = import_csv_text(working, text)
        except StorageError as e:
            return _err(str(e))
        if result.added:
            self.galaxy = working
            self._tree = None
            self._tree_variants = None
            self._tree_variants_complete = False
        return _ok(
            added=result.added,
            skipped=[{"line": line, "error": reason}
                     for line, reason in result.skipped],
        )

    def load_csv(self, text, name="Untitled"):
        try:
            galaxy, result = load_csv_text(text, name)
        except StorageError as e:
            return _err(str(e))
        self.galaxy = galaxy
        self._tree = None
        self._tree_variants = None
        self._tree_variants_complete = False
        return _ok(loaded=result.added)

    def load_demo(self, count, seed=1):
        """Replace the galaxy with `count` random stars in a few clumps.

        Temporary testing aid. The same seed gives the same galaxy.
        """
        count, seed = _as_int(count), _as_int(seed)
        if count is None or not 0 <= count <= MAX_DEMO_STARS:
            return _err(f"Star count must be a whole number from 0 to {MAX_DEMO_STARS}.")
        if seed is None:
            return _err("Seed must be a whole number.")

        rng = random.Random(seed)
        centers = [tuple(rng.uniform(-50, 50) for _ in range(3))
                   for _ in range(max(1, count // 25))]
        galaxy = Galaxy("Demo galaxy")
        while len(galaxy) < count:
            cx, cy, cz = rng.choice(centers)
            try:
                galaxy.add_star(f"S{len(galaxy) + 1}",
                                cx + rng.gauss(0, 6),
                                cy + rng.gauss(0, 6),
                                cz + rng.gauss(0, 6))
            except GalaxyError:
                continue  # (practically impossible) same spot twice: retry
        self.galaxy = galaxy
        self._tree = None
        self._tree_variants = None
        self._tree_variants_complete = False
        return _ok()

    def load_preset(self, preset):
        """Replace the current galaxy with a deterministic presentation scenario."""
        rng = random.Random(23)
        if preset == "triangle":
            galaxy = Galaxy("Three-star triangle")
            for name, coords in (
                    ("A", (0, 0, 0)),
                    ("B", (10, 0, 0)),
                    ("C", (5, 5 * math.sqrt(3), 0))):
                galaxy.add_star(name, *coords)
        elif preset == "square":
            galaxy = Galaxy("Four-star square")
            for name, coords in (
                    ("Northwest", (0, 0, 0)),
                    ("Northeast", (10, 0, 0)),
                    ("Southeast", (10, 10, 0)),
                    ("Southwest", (0, 10, 0))):
                galaxy.add_star(name, *coords)
        elif preset == "clusters":
            galaxy = Galaxy("Three clusters and a bridge")
            centers = [(-30, 0, 0), (0, 0, 12), (30, 0, 0)]
            for group, (cx, cy, cz) in enumerate(centers, start=1):
                for star in range(1, 13):
                    galaxy.add_star(
                        f"C{group}-{star:02d}",
                        cx + rng.uniform(-5, 5),
                        cy + rng.uniform(-5, 5),
                        cz + rng.uniform(-5, 5),
                    )
        elif preset == "milky_way":
            galaxy = Galaxy("Milky Way-inspired (synthetic)")
            star_number = 0
            for _ in range(36):
                star_number += 1
                angle = rng.uniform(0, 2 * math.pi)
                radius = abs(rng.gauss(0, 2.2))
                galaxy.add_star(
                    f"MW-{star_number:03d}",
                    radius * math.cos(angle),
                    radius * math.sin(angle),
                    rng.gauss(0, 0.6),
                )
            for arm in range(4):
                for _ in range(32):
                    star_number += 1
                    radius = rng.uniform(5, 35)
                    angle = (arm * math.pi / 2 +
                             0.32 * math.log(radius / 5) +
                             rng.gauss(0, 0.14))
                    galaxy.add_star(
                        f"MW-{star_number:03d}",
                        radius * math.cos(angle),
                        radius * math.sin(angle),
                        rng.gauss(0, max(0.15, 0.9 - radius * 0.018)),
                    )
        else:
            return _err("Unknown demo scenario.")

        self.galaxy = galaxy
        self._tree = None
        self._tree_variants = None
        self._tree_variants_complete = False
        return _ok()

    # ---------------------------------------------------------- queries

    def _get_tree_variants(self):
        if self._tree_variants is None:
            stars = sorted(self.galaxy.stars(), key=lambda star: star[0])
            names = [name for name, _ in stars]
            points = [coords for _, coords in stars]
            self._tree_variants, self._tree_variants_complete = mst_variants(points)
            self._tree = [
                (names[a], names[b], distance)
                for a, b, distance in self._tree_variants[0]
            ]
        return self._tree_variants

    def snapshot(self):
        """Everything the page needs to draw: stars, tree, clusters, stats.

        Edges are [i, j, length] where i and j index into "stars".
        """
        stars = self.galaxy.stars()
        canonical_stars = sorted(stars, key=lambda star: star[0])
        names = [name for name, _ in stars]
        index = {name: i for i, name in enumerate(names)}
        variants = self._get_tree_variants()
        edges = self._tree
        variant_edges = [
            [
                [index[canonical_stars[a][0]], index[canonical_stars[b][0]], distance]
                for a, b, distance in variant
            ]
            for variant in variants
        ]
        k = clamp_k(self.k, len(names))
        labels = cluster_labels([name for name, _ in canonical_stars], edges, k)
        stats = compute_stats(names, edges, labels)
        shortest_edge = min(edges, key=lambda edge: edge[2]) if edges else None
        if shortest_edge and index[shortest_edge[0]] > index[shortest_edge[1]]:
            shortest_edge = (shortest_edge[1], shortest_edge[0], shortest_edge[2])
        variant_ids = [
            _mst_identifier(canonical_stars, variant)
            for variant in variants
        ]
        return json.dumps({
            "name": self.galaxy.name,
            "k": k,
            "max_k": max(1, len(names)),
            "stars": [{"name": name, "x": c[0], "y": c[1], "z": c[2],
                       "cluster": labels[name]} for name, c in stars],
            "edges": [[index[a], index[b], d] for a, b, d in edges],
            "mst_variants": variant_edges,
            "mst_variant_ids": variant_ids,
            "mst_variants_complete": self._tree_variants_complete,
            "shortest_edge": (
                {"a": shortest_edge[0], "b": shortest_edge[1],
                 "length": shortest_edge[2]}
                if shortest_edge else None
            ),
            "stats": asdict(stats),
        }, allow_nan=False)