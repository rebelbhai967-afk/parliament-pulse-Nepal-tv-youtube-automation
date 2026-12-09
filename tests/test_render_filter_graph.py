import unittest
from unittest.mock import patch
from pathlib import Path
import tempfile

from src.render_stories import render_segment


class RenderFilterGraphTests(unittest.TestCase):
    def _command(self, kind, logo_exists=False):
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory) / "source.mp4"
            output = Path(directory) / "output.mp4"
            source.touch()
            logo = Path(directory) / "logo.png"
            if logo_exists:
                logo.touch()
            captured = {}
            def fake_run(command):
                captured["command"] = command
            with patch("src.render_stories.run", side_effect=fake_run), patch.dict(
                "os.environ", {"CHANNEL_LOGO_PATH": str(logo)}
            ):
                render_segment({"video": str(source)}, output, kind, 0, 5)
            return captured["command"]

    def test_long_filter_graph_labels_source_video(self):
        command = self._command("long")
        graph = command[command.index("-filter_complex") + 1]
        self.assertIn("[0:v]scale=1920:1080", graph)
        self.assertIn("[base]", graph)

    def test_short_filter_graph_splits_source_video(self):
        command = self._command("short")
        graph = command[command.index("-filter_complex") + 1]
        self.assertIn("[0:v]split=2", graph)
        self.assertIn("[bg][fg]overlay", graph)

    def test_logo_overlay_uses_base_video_label(self):
        command = self._command("long", logo_exists=True)
        graph = command[command.index("-filter_complex") + 1]
        self.assertIn("[1:v]scale=180:-1[brand]", graph)
        self.assertIn("[base][brand]overlay", graph)


if __name__ == "__main__":
    unittest.main()
