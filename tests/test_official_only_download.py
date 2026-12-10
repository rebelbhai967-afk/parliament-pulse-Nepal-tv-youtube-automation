import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock

from src.download_multi import discover_collection_pages, download, source_from_page, video_pages


class FakeResponse:
    def __enter__(self):
        return self

    def __exit__(self, *_):
        return False

    def raise_for_status(self):
        return None

    def iter_content(self, _chunk_size):
        yield b"official-video"


class OfficialOnlyDownloadTests(unittest.TestCase):
    def test_session_keeps_tls_certificate_verification_enabled(self):
        from src.download_multi import session
        self.assertIs(session().verify, True)

    def test_youtube_sources_are_rejected_before_network_access(self):
        session = Mock()
        with tempfile.TemporaryDirectory() as directory:
            target = Path(directory) / "video.mp4"
            with self.assertRaisesRegex(RuntimeError, "Only HTTPS media hosted"):
                download("https://www.youtube.com/watch?v=abc123", target, session)
        session.get.assert_not_called()

    def test_non_parliament_hosts_are_rejected(self):
        session = Mock()
        with tempfile.TemporaryDirectory() as directory:
            target = Path(directory) / "video.mp4"
            with self.assertRaisesRegex(RuntimeError, "Only HTTPS media hosted"):
                download("https://cdn.example.com/video.mp4", target, session)
        session.get.assert_not_called()

    def test_official_parliament_https_media_is_downloaded(self):
        session = Mock()
        session.get.return_value = FakeResponse()
        with tempfile.TemporaryDirectory() as directory:
            target = Path(directory) / "video.mp4"
            download("https://digital.parliament.gov.np/media/video.mp4", target, session)
            self.assertEqual(target.read_bytes(), b"official-video")
        session.get.assert_called_once()



class FakePageResponse:
    def __init__(self, text):
        self.text = text

    def raise_for_status(self):
        return None


class OfficialPageDiscoveryTests(unittest.TestCase):
    def test_untrusted_archive_tls_error_skips_only_that_collection(self):
        import requests
        session = Mock()
        session.get.side_effect = requests.exceptions.SSLError("certificate verify failed")
        collection = {
            "url": "https://na.parliament.gov.np/en/videos/National-Assembly-Nepal",
            "title": "National Assembly official archive",
            "house": "National Assembly",
        }
        self.assertEqual(discover_collection_pages(collection, session), [])
        session.get.assert_called_once()
    def test_digital_page_youtube_link_is_not_a_video_fallback(self):
        session = Mock()
        session.get.return_value = FakePageResponse(
            '<html><a href="https://www.youtube.com/watch?v=abc123">Watch</a></html>'
        )
        collection = {
            "url": "https://digital.parliament.gov.np/baithak-detail/test",
            "title": "Official meeting",
        }
        pages = video_pages(collection, session)
        self.assertEqual(len(pages), 1)
        self.assertEqual(pages[0]["page"], collection["url"])
        self.assertNotIn("youtube.com", str(pages))

    def test_digital_page_without_direct_mp4_is_kept_for_player_inspection(self):
        session = Mock()
        session.get.return_value = FakePageResponse(
            '<html><h1>National Assembly meeting</h1>'
            '<iframe src="https://player.example.com/embed/123"></iframe></html>'
        )
        collection = {
            "url": "https://digital.parliament.gov.np/baithak-detail/test",
            "title": "Official meeting",
        }
        pages = video_pages(collection, session)
        self.assertEqual(len(pages), 1)
        self.assertEqual(pages[0]["page"], collection["url"])
        self.assertNotIn("source", pages[0])

    def test_source_parser_extracts_official_video_element_url(self):
        session = Mock()
        session.get.return_value = FakePageResponse(
            '<html><h1>National Assembly meeting</h1>'
            '<video><source src="/media/session.mp4" type="video/mp4"></video></html>'
        )
        source, title, _speaker = source_from_page(
            "https://digital.parliament.gov.np/baithak-detail/test", session
        )
        self.assertEqual(source, "https://digital.parliament.gov.np/media/session.mp4")
        self.assertEqual(title, "National Assembly meeting")

    def test_source_parser_rejects_third_party_player_media(self):
        session = Mock()
        session.get.return_value = FakePageResponse(
            '<html><video src="https://cdn.example.com/session.mp4"></video></html>'
        )
        source, _title, _speaker = source_from_page(
            "https://digital.parliament.gov.np/baithak-detail/test", session
        )
        self.assertIsNone(source)

    def test_digital_page_returns_only_official_mp4_assets(self):
        session = Mock()
        session.get.return_value = FakePageResponse(
            '<html><h1>Meeting</h1><script>'
            'const video = "https://digital.parliament.gov.np/assets/meeting.mp4";'
            'const external = "https://cdn.example.com/other.mp4";'
            '</script></html>'
        )
        collection = {
            "url": "https://digital.parliament.gov.np/baithak-detail/test",
            "title": "Official meeting",
        }
        pages = video_pages(collection, session)
        self.assertEqual(len(pages), 1)
        self.assertEqual(
            pages[0]["source"],
            "https://digital.parliament.gov.np/assets/meeting.mp4",
        )

if __name__ == "__main__":
    unittest.main()
