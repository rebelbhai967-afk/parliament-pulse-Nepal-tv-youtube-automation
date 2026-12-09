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
        if url == "https://digital.parliament.gov.np/baithak-detail/hr-session":
            return FakeResponse(
                "<html><body><h1>प्रतिनिधि सभा बैठक</h1></body></html>"
            )
        raise AssertionError(f"Unexpected URL requested: {url}")


class DiscoverFallbackTests(unittest.TestCase):
    def test_digital_meeting_house_comes_from_detail_not_parent_navigation(self):
        class DetailSession:
            def get(self, url, **kwargs):
                return FakeResponse(
                    "<html><head><title>कृषि समिति बैठक</title></head>"
                    "<body><h1>कृषि तथा प्राकृतिक स्रोत समिति</h1>"
                    "<h2>प्रतिनिधि सभा समिति</h2></body></html>"
                )
        candidate = (
            "https://digital.parliament.gov.np/baithak-detail/example",
            "कृषि तथा प्राकृतिक स्रोत समिति",
            "राष्ट्रिय सभा राष्ट्रिय सभा बैठक नेभिगेसन",
        )
        result = discover._inspect_digital_candidate(DetailSession(), {}, candidate)
        self.assertEqual(result[3], "House of Representatives")

    def test_digital_house_classifies_explicit_house_affiliated_committees(self):
        self.assertEqual(discover.digital_house("प्रतिनिधि सभा समिति"), "House of Representatives")
        self.assertEqual(discover.digital_house("राष्ट्रिय सभा समिति"), "National Assembly")
        self.assertEqual(discover.digital_house("संयुक्त संसद बैठक"), "")
        self.assertEqual(discover.digital_house("प्रतिनिधि सभा समिति राष्ट्रिय सभा"), "House of Representatives")
        self.assertEqual(discover.digital_house("राष्ट्रिय सभा बैठक प्रतिनिधि सभा"), "National Assembly")
        self.assertEqual(discover.digital_house("कृषि तथा प्राकृतिक स्रोत समिति"), "")
    def test_digital_archive_is_kept_as_reserve_when_legacy_has_both_houses(self):
        legacy = [
            {
                "source_id": "national_assembly",
                "house": "National Assembly",
                "title": "NA legacy",
                "url": "https://na.example.test/session",
                "platform": "legacy_parliament",
            },
            {
                "source_id": "house_of_representatives",
                "house": "House of Representatives",
                "title": "HR legacy",
                "url": "https://hr.example.test/session",
                "platform": "legacy_parliament",
            },
        ]
        digital = [
            {
                "source_id": "national_assembly",
                "house": "National Assembly",
                "title": "NA digital reserve",
                "url": "https://digital.example.test/na",
                "platform": "digital_parliament",
            },
            {
                "source_id": "house_of_representatives",
                "house": "House of Representatives",
                "title": "HR digital reserve",
                "url": "https://digital.example.test/hr",
                "platform": "digital_parliament",
            },
        ]
        with tempfile.TemporaryDirectory() as temp_dir, patch.object(
            discover.requests, "Session", FakeSession
        ), patch.object(discover, "discover_legacy", return_value=legacy), patch.object(
            discover, "discover_digital", return_value=digital
        ):
            output = Path(temp_dir) / "collections.json"
            discover.discover(output)
            payload = json.loads(output.read_text(encoding="utf-8"))
            self.assertEqual(len(payload["collections"]), 4)
            self.assertEqual(
                {item["platform"] for item in payload["collections"]},
                {"legacy_parliament", "digital_parliament"},
            )
            self.assertEqual(
                {item["house"] for item in payload["collections"]},
                {"National Assembly", "House of Representatives"},
            )

    def test_national_assembly_dedicated_archive_is_added_when_general_archive_fails(self):
        class NationalArchiveFallbackSession(FakeSession):
            def get(self, url, **kwargs):
                if url == "https://na.parliament.gov.np/np/videos":
                    import requests
                    raise requests.ConnectionError("general archive unavailable")
                if url == "https://hr.parliament.gov.np/en/videos":
                    return FakeResponse('<a href="/en/videos/hr-session">House archive</a>')
                raise AssertionError(f"Unexpected URL requested: {url}")

        with patch.object(discover.requests, "Session", NationalArchiveFallbackSession), patch.object(
            discover, "discover_digital", return_value=[]
        ), patch.object(discover.time, "sleep", lambda *_: None):
            with tempfile.TemporaryDirectory() as temp_dir:
                output = Path(temp_dir) / "collections.json"
                discover.discover(output)
                payload = json.loads(output.read_text(encoding="utf-8"))

        na = [x for x in payload["collections"] if x["house"] == "National Assembly"]
        self.assertEqual(len(na), 1)
        self.assertEqual(na[0]["url"], "https://na.parliament.gov.np/en/videos/National-Assembly-Nepal")
        self.assertEqual(na[0]["platform"], "legacy_parliament")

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
