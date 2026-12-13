"""The BSB-LAN offline sensor, loaded without Home Assistant."""

import ast
import pathlib
import unittest
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

SOURCE = pathlib.Path(__file__).resolve().parents[1] / (
    "custom_components/atlantic_alfea_controller/binary_sensor.py")
NOW = datetime(2026, 1, 1, 12, tzinfo=timezone.utc)


def load(states):
    tree = ast.parse(SOURCE.read_text())
    node = next(n for n in tree.body if getattr(n, "name", "") == "AlfeaBsbOfflineBinarySensor")
    node.bases, node.body = [], [n for n in node.body if isinstance(n, ast.FunctionDef)
                                 and n.name in ("_sources", "_offline_since", "is_on")]
    registry = SimpleNamespace(async_get=lambda e: SimpleNamespace(platform="mqtt"))
    env = {"er": SimpleNamespace(async_get=lambda h: registry),
           "dt_util": SimpleNamespace(utcnow=lambda: NOW),
           "_OFFLINE_DELAY_SECONDS": 120, "_OFFLINE_MIN_SOURCES": 3}
    exec(compile(ast.Module([node], []), "x", "exec"), env)
    sensor = env[node.name]()
    sensor.hass = SimpleNamespace(states=SimpleNamespace(get=states.get))
    sensor._entry = SimpleNamespace(data={k: k for k in states})
    return sensor


def states(down, up, age=300):
    result = {}
    for index in range(down + up):
        result[f"sensor.p{index}"] = SimpleNamespace(
            state="unavailable" if index < down else "1",
            last_changed=NOW - timedelta(seconds=age))
    return result


class BsbOfflineTest(unittest.TestCase):
    def test_on_when_most_sources_are_down(self):
        self.assertTrue(load(states(8, 2)).is_on)

    def test_off_when_only_some_are_down(self):
        self.assertFalse(load(states(7, 3)).is_on)

    def test_off_during_the_delay(self):
        self.assertFalse(load(states(10, 0, age=60)).is_on)

    def test_off_with_too_few_sources(self):
        self.assertFalse(load(states(2, 0)).is_on)


if __name__ == "__main__":
    unittest.main()
