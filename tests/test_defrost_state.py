"""Defrost detection from the BSB 8006 general state (offline)."""
import ast
from pathlib import Path
import unittest

SOURCE = Path(__file__).resolve().parents[1] / "custom_components/atlantic_alfea_controller/helpers.py"
TREE = ast.parse(SOURCE.read_text(encoding="utf-8"))
ASSIGNS = [n for n in TREE.body if isinstance(n, ast.Assign) and any(getattr(t, "id", "") == "_BSB_STATUS_RE" for t in n.targets)]
FUNCS = [n for n in TREE.body if isinstance(n, ast.FunctionDef) and n.name in ("split_bsb_status", "generator_is_defrosting")]
NS = {"re": __import__("re"), "__annotations__": {}}
exec(compile(ast.Module(body=ASSIGNS + FUNCS, type_ignores=[]), str(SOURCE), "exec"), NS)
defrosting = NS["generator_is_defrosting"]


class DefrostStateTests(unittest.TestCase):
    def test_active_defrost(self):
        self.assertTrue(defrosting("Dégivrage actif"))
        self.assertTrue(defrosting("24 - Dégivrage actif"))
        self.assertTrue(defrosting("degivrage actif"))

    def test_other_states(self):
        self.assertFalse(defrosting("Compresseur en marche"))
        self.assertFalse(defrosting("Mode froid"))

    def test_unknown(self):
        self.assertIsNone(defrosting(None))
        self.assertIsNone(defrosting(""))


if __name__ == "__main__":
    unittest.main()
