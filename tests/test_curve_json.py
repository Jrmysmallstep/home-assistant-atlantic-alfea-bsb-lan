"""Décodage de la loi d'eau, chargé sans Home Assistant."""

import ast
import pathlib
import unittest

SOURCE = pathlib.Path(__file__).resolve().parents[1] / (
    "custom_components/atlantic_alfea_controller/curve_json.py")


def load():
    tree = ast.parse(SOURCE.read_text())
    keep = [n for n in tree.body if getattr(n, "name", "") in ("number", "parse_curves")
            or (isinstance(n, ast.Assign) and n.targets[0].id == "CURVE_FIELDS")]
    env = {}
    header = ast.parse("from __future__ import annotations").body
    exec(compile(ast.Module(header + keep, []), "x", "exec"), env)
    return env["parse_curves"]


class CurveTest(unittest.TestCase):
    def test_only_circuits_with_a_slope(self):
        curves = load()({"720": {"value": "0.50", "error": 0}, "721": {"value": "-1", "error": 0},
                         "1020": {"value": "---", "error": 0}, "740": {"value": "20", "error": 7}})
        self.assertEqual(list(curves), ["1"])
        self.assertEqual(curves["1"]["pente"], 0.5)
        self.assertEqual(curves["1"]["decalage"], -1.0)
        self.assertIsNone(curves["1"]["t_depart_min"])


if __name__ == "__main__":
    unittest.main()
