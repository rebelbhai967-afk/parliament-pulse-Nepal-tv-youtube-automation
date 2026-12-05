import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from src import discover


class FakeResponse:
    def __init__(self, text="", status=200):
        self.text = text
        self.status_code = status
        self.ok = 200 <= status < 400

    def raise_for_status(self):
        if not self.ok:
            import requests
            raise requests.HTTPError(f"HTTP {self.status_code}")


class FakeSession:
    def __init__(self):
        self.headers = {}

    def get(self, url, **kwargs):
        if url == "https://na.parliament.gov.np/np/videos":
            return FakeResponse(
                '<a href="/np/videos/na-session">National Assembly video archive</a>'
            )
        if url == "https://hr.parliament.gov.np/en/videos":
            import requests
            raise requests.ConnectionError("temporary archive outage")
        if url == discover.DIGITAL_URL:
            return FakeResponse(
                '<div>House of Representatives '
                '<a href="/baithak-detail/hr-session">Official meeting</a></div>'
            )
        raise AssertionError(f"Unexpected URL requested: {url}")


class DiscoverFallbackTests(unittest.TestCase):
    def test_partial_legacy_archive_is_preserved_and_missing_house_is_filled(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            output = Path(temp_dir) / "collections.json"
            with patch.object(discover.requests, "Session", FakeSession), patch.object(
                discover.time, "sleep", lambda *_: None
            ):
                discover.discover(output)

            payload = json.loads(output.read_text(encoding="utf-8"))
            by_house = {item["house"]: item for item in payload["collections"]}

            self.assertEqual(
                set(by_house),
                {"National Assembly", "House of Representatives"},
            )
            self.assertEqual(by_house["National Assembly"]["platform"], "legacy_parliament")
            self.assertEqual(by_house["House of Representatives"]["platform"], "digital_parliament")
            self.assertEqual(payload["platform"], "mixed_official")


if __name__ == "__main__":
    unittest.main()
