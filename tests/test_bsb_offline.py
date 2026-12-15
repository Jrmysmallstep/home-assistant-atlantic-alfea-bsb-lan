"""The BSB-LAN offline sensor, loaded without Home Assistant."""

import ast
import pathlib
import unittest
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

SOURCE = pathlib.Path(__file__).resolve().parents[1] / (
    "custom_components/atlantic_alfea_controller/binary_sensor.py")
NOW = datetime(2026, 1, 1, 12, tzinfo=timezone.utc)
CALLS = []
ISSUES = SimpleNamespace(
    IssueSeverity=SimpleNamespace(ERROR="error"),
    async_create_issue=lambda *a, **k: CALLS.append(("create", a[2], k)),
    async_delete_issue=lambda *a: CALLS.append(("delete", a[2])))


def load(states):
    tree = ast.parse(SOURCE.read_text())
    node = next(n for n in tree.body if getattr(n, "name", "") == "AlfeaBsbOfflineBinarySensor")
    node.bases, node.body = [], [n for n in node.body if isinstance(n, ast.FunctionDef)
                                 and n.name in ("_sources", "_offline_since", "is_on", "_issue_id", "_sync_repair_issue")]
    registry = SimpleNamespace(async_get=lambda e: SimpleNamespace(platform="mqtt"))
    env = {"er": SimpleNamespace(async_get=lambda h: registry),
           "dt_util": SimpleNamespace(utcnow=lambda: NOW, as_local=lambda d: d),
           "_OFFLINE_DELAY_SECONDS": 120, "_OFFLINE_MIN_SOURCES": 3,
           "callback": lambda f: f, "DOMAIN": "alfea", "ir": ISSUES}
    exec(compile(ast.Module([node], []), "x", "exec"), env)
    sensor = env[node.name]()
    sensor.hass = SimpleNamespace(states=SimpleNamespace(get=states.get))
    sensor._entry = SimpleNamespace(data={k: k for k in states}, entry_id="e1")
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

    def test_repair_issue_created_then_deleted(self):
        CALLS.clear()
        down = load(states(8, 2))
        down._sync_repair_issue()
        self.assertEqual(CALLS[0][:2], ("create", "bsb_lan_offline_e1"))
        self.assertEqual(CALLS[0][2]["translation_key"], "bsb_lan_offline")
        CALLS.clear()
        load(states(0, 10))._sync_repair_issue()
        self.assertEqual(CALLS, [("delete", "bsb_lan_offline_e1")])


if __name__ == "__main__":
    unittest.main()
