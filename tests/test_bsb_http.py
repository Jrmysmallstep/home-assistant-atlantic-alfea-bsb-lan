"""Offline tests for the serialised BSB-LAN HTTP helper."""

import asyncio
import importlib.util
from pathlib import Path
import unittest

SOURCE = Path(__file__).resolve().parents[1] / "custom_components/atlantic_alfea_controller/bsb_http.py"
SPEC = importlib.util.spec_from_file_location("bsb_http", SOURCE)
bsb_http = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(bsb_http)
bsb_http.RETRY_DELAY = 0


class Response:
    def __init__(self, session):
        self.session = session

    async def __aenter__(self):
        session = self.session
        session.calls += 1
        session.running += 1
        session.peak = max(session.peak, session.running)
        await asyncio.sleep(0)
        if session.failures:
            session.failures -= 1
            session.running -= 1
            raise TimeoutError
        return self

    async def __aexit__(self, *exc):
        self.session.running -= 1

    def raise_for_status(self):
        pass

    async def json(self, content_type=None):
        return {"ok": True}


class Session:
    def __init__(self, failures=0):
        self.failures = failures
        self.calls = self.running = self.peak = 0

    def get(self, url):
        return Response(self)


class TestBsbHttp(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        bsb_http._LOCKS.clear()

    async def test_requests_are_serialised(self):
        session = Session()
        await asyncio.gather(*(bsb_http.async_get_json(session, "http://bsb", "JQ=700") for _ in range(5)))
        self.assertEqual((session.calls, session.peak), (5, 1))

    async def test_read_retried_once(self):
        session = Session(failures=1)
        self.assertEqual(await bsb_http.async_get_json(session, "http://bsb", "JQ=700"), {"ok": True})
        self.assertEqual(session.calls, 2)

    async def test_second_failure_is_raised(self):
        session = Session(failures=2)
        with self.assertRaises(TimeoutError):
            await bsb_http.async_get_json(session, "http://bsb", "JQ=700")
        self.assertEqual(session.calls, 2)
