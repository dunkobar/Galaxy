import json
import unittest

from bridge import Session
from Galaxy import Galaxy, GalaxyError
from mst import kruskal_mst, mst_variants, prim_mst, total_length
from storage import export_csv_text, import_csv_text, load_csv_text


class GalaxyStarTests(unittest.TestCase):
    def test_add_rejects_duplicate_names_coordinates_and_bad_numbers(self):
        galaxy = Galaxy()
        galaxy.add_star("Vega", 1, 2, 3)

        rejected = [
            (("Vega", 4, 5, 6), "A star named 'Vega' already exists."),
            (("Altair", 1, 2, 3), "Star 'Vega' is already at those coordinates."),
            (("Deneb", "not-a-number", 0, 0), "Coordinate x must be a number."),
            (("Deneb", "inf", 0, 0), "Coordinate x must be finite."),
        ]
        for args, message in rejected:
            with self.subTest(message=message):
                with self.assertRaisesRegex(GalaxyError, message):
                    galaxy.add_star(*args)

        self.assertEqual(galaxy.stars(), [("Vega", (1.0, 2.0, 3.0))])

    def test_edit_can_rename_and_reject_duplicate_name_or_coordinates(self):
        galaxy = Galaxy()
        galaxy.add_star("Vega", 1, 2, 3)
        galaxy.add_star("Altair", 4, 5, 6)

        with self.assertRaisesRegex(GalaxyError, "A star named 'Altair' already exists"):
            galaxy.edit_star("Vega", 7, 8, 9, "Altair")
        with self.assertRaisesRegex(GalaxyError, "Star 'Altair' is already at those coordinates"):
            galaxy.edit_star("Vega", 4, 5, 6, "Vega")

        galaxy.edit_star("Vega", 7, 8, 9, "Sirius")
        self.assertEqual(galaxy.stars(), [
            ("Sirius", (7.0, 8.0, 9.0)),
            ("Altair", (4.0, 5.0, 6.0)),
        ])

    def test_bridge_returns_validation_messages_as_json(self):
        session = Session()
        session.add_star("Vega", 1, 2, 3)

        result = json.loads(session.add_star("Altair", "bad", 0, 0))
        self.assertEqual(result, {
            "ok": False,
            "error": "Coordinate x must be a number.",
        })

        result = json.loads(session.edit_star("Vega", 4, 5, 6, "Sirius"))
        self.assertTrue(result["ok"])
        self.assertEqual(json.loads(session.snapshot())["stars"][0]["name"], "Sirius")

    def test_snapshot_identifies_shortest_tree_edge(self):
        session = Session()
        session.add_star("Vega", 0, 0, 0)
        session.add_star("Altair", 1, 0, 0)
        session.add_star("Deneb", 4, 0, 0)

        snapshot = json.loads(session.snapshot())
        self.assertEqual(snapshot["shortest_edge"], {
            "a": "Vega",
            "b": "Altair",
            "length": 1.0,
        })

        for star_count in (0, 1):
            session = Session()
            if star_count:
                session.add_star("Vega", 0, 0, 0)
            snapshot = json.loads(session.snapshot())
            self.assertIsNone(snapshot["shortest_edge"])

    def test_csv_export_load_and_import_preserve_data_and_report_bad_rows(self):
        source = Galaxy()
        source.add_star("Vega, Alpha", 1.25, 2, 3)
        csv_text = export_csv_text(source)

        loaded, load_result = load_csv_text("\ufeff" + csv_text, "Loaded")
        self.assertEqual(load_result.added, 1)
        self.assertEqual(loaded.stars(), source.stars())

        target = Galaxy()
        result = import_csv_text(
            target,
            "name,x,y,z\nAltair,4,5,6\nBad,nope,0,0\n",
        )
        self.assertEqual(result.added, 1)
        self.assertEqual(result.skipped, [(3, "Coordinate x must be a number.")])

    def test_csv_load_rejects_bad_file_without_replacing_current_galaxy(self):
        session = Session()
        session.add_star("Vega", 1, 2, 3)

        result = json.loads(session.load_csv(
            "name,x,y,z\nAltair,4,5,6\nBad,nope,0,0\n", "Broken"
        ))
        self.assertFalse(result["ok"])
        snapshot = json.loads(session.snapshot())
        self.assertEqual(snapshot["name"], "Untitled")
        self.assertEqual([star["name"] for star in snapshot["stars"]], ["Vega"])

    def test_bridge_csv_export_and_import_report_skipped_rows(self):
        session = Session()
        session.add_star("Vega", 1, 2, 3)
        exported = json.loads(session.export_csv())
        self.assertIn("name,x,y,z", exported["csv"])
        self.assertIn("Vega,1.0,2.0,3.0", exported["csv"])

        imported = json.loads(session.import_csv(
            "name,x,y,z\nAltair,4,5,6\nDuplicate,1,2,3\n"
        ))
        self.assertEqual(imported["added"], 1)
        self.assertEqual(imported["skipped"], [{
            "line": 3,
            "error": "Star 'Vega' is already at those coordinates.",
        }])
        self.assertEqual(len(json.loads(session.snapshot())["stars"]), 2)


class MinimumSpanningTreeTests(unittest.TestCase):
    @staticmethod
    def assert_is_tree(test_case, points, edges):
        parent = list(range(len(points)))

        def find(vertex):
            while parent[vertex] != vertex:
                parent[vertex] = parent[parent[vertex]]
                vertex = parent[vertex]
            return vertex

        test_case.assertEqual(len(edges), max(0, len(points) - 1))
        for a, b, _ in edges:
            root_a, root_b = find(a), find(b)
            test_case.assertNotEqual(
                root_a, root_b, f"edge {(a, b)} would create a cycle"
            )
            parent[root_a] = root_b
        if points:
            test_case.assertEqual(len({find(i) for i in range(len(points))}), 1)

    def test_prim_connects_all_points_without_creating_a_cycle(self):
        points = [(0, 0, 0), (1, 0, 0), (1, 1, 0), (0, 1, 0), (0.5, 0.5, 1)]
        edges = prim_mst(points)
        self.assert_is_tree(self, points, edges)

    def test_start_star_tie_breaks_show_distinct_equal_cost_msts(self):
        points = [(0, 0, 0), (1, 0, 0), (1, 1, 0), (0, 1, 0)]
        variants, complete = mst_variants(points)
        self.assertTrue(complete)
        self.assertEqual(len(variants), 4)
        minimum_length = total_length(kruskal_mst(points))
        for edges in variants:
            with self.subTest(edges=edges):
                self.assert_is_tree(self, points, edges)
                self.assertAlmostEqual(total_length(edges), minimum_length)

        capped, complete = mst_variants(points, max_variants=2)
        self.assertEqual(len(capped), 2)
        self.assertFalse(complete)

    def test_session_snapshot_exposes_mst_variants_and_rebuilds_after_edits(self):
        session = Session()
        for i, (x, y, z) in enumerate(
                [(0, 0, 0), (1, 0, 0), (1, 1, 0), (0, 1, 0)]):
            session.add_star(f"S{i}", x, y, z)

        snapshot = json.loads(session.snapshot())
        self.assertGreater(len(snapshot["mst_variants"]), 1)
        self.assertTrue(snapshot["mst_variants_complete"])
        session.add_star("S4", 2, 2, 0)
        updated = json.loads(session.snapshot())
        self.assertEqual(len(updated["mst_variants"][0]), 4)

    def test_mst_and_ids_are_stable_for_same_stars_in_any_insertion_order(self):
        stars = [
            ("Northwest", 0, 0, 0),
            ("Northeast", 10, 0, 0),
            ("Southeast", 10, 10, 0),
            ("Southwest", 0, 10, 0),
        ]
        sessions = []
        for order in (stars, list(reversed(stars))):
            session = Session()
            for name, x, y, z in order:
                session.add_star(name, x, y, z)
            sessions.append(json.loads(session.snapshot()))

        def named_variants(snapshot):
            names = [star["name"] for star in snapshot["stars"]]
            return [
                tuple(sorted(tuple(sorted((names[a], names[b]))) for a, b, _ in edges))
                for edges in snapshot["mst_variants"]
            ]

        self.assertEqual(sessions[0]["mst_variant_ids"], sessions[1]["mst_variant_ids"])
        self.assertEqual(named_variants(sessions[0]), named_variants(sessions[1]))
        self.assertEqual(
            len(set(sessions[0]["mst_variant_ids"])),
            len(sessions[0]["mst_variant_ids"]),
        )

    def test_presentation_presets_include_ties_clusters_and_synthetic_spiral(self):
        session = Session()

        self.assertTrue(json.loads(session.load_preset("triangle"))["ok"])
        triangle = json.loads(session.snapshot())
        self.assertEqual(len(triangle["stars"]), 3)
        self.assertEqual(len(triangle["mst_variants"]), 3)

        self.assertTrue(json.loads(session.load_preset("square"))["ok"])
        self.assertEqual(len(json.loads(session.snapshot())["mst_variants"]), 4)

        self.assertTrue(json.loads(session.load_preset("clusters"))["ok"])
        self.assertEqual(len(json.loads(session.snapshot())["stars"]), 36)

        self.assertTrue(json.loads(session.load_preset("milky_way"))["ok"])
        spiral = json.loads(session.snapshot())
        self.assertEqual(len(spiral["stars"]), 164)
        self.assertIn("synthetic", spiral["name"])
        self.assertFalse(spiral["mst_variants_complete"])

        rejected = json.loads(session.load_preset("unknown"))
        self.assertFalse(rejected["ok"])


if __name__ == "__main__":
    unittest.main()
