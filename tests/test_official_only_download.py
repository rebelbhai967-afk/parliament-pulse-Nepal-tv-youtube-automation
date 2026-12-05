import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock

from src.download_multi import download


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


if __name__ == "__main__":
    unittest.main()
