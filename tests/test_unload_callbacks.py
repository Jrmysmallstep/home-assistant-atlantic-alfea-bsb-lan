"""Home Assistant attend une coroutine si un rappel on_unload renvoie une valeur."""

import ast
import pathlib
import unittest

SOURCE = pathlib.Path(__file__).resolve().parents[1] / (
    "custom_components/atlantic_alfea_controller/__init__.py")


class UnloadCallbacksTest(unittest.TestCase):
    def test_no_lambda_returning_a_popped_value(self):
        bad = [
            node.lineno for node in ast.walk(ast.parse(SOURCE.read_text()))
            if isinstance(node, ast.Call)
            and getattr(node.func, "attr", "") == "async_on_unload"
            and isinstance(node.args[0], ast.Lambda)
        ]
        self.assertEqual(bad, [])


if __name__ == "__main__":
    unittest.main()
