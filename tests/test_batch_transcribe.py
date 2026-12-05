import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from src import batch_transcribe


class BatchTranscriptionFailureTests(unittest.TestCase):
    def test_partial_batch_failure_blocks_editorial_pipeline_and_cleans_audio(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            videos = root / "videos"
            transcripts = root / "transcripts"
            videos.mkdir()
            (videos / "video_01.mp4").write_bytes(b"video-one")
            (videos / "video_02.mp4").write_bytes(b"video-two")

            def fake_transcribe(model, video, output):
                if Path(video).name == "video_02.mp4":
                    (transcripts / "video_02.wav").write_bytes(b"incomplete-audio")
                    raise RuntimeError("simulated decoder failure")
                return {"segments": [{"nepali": "नमस्कार"}]}

            with patch.object(batch_transcribe, "create_whisper_model", return_value=object()), patch.object(
                batch_transcribe, "transcribe_video", side_effect=fake_transcribe
            ):
                with self.assertRaisesRegex(RuntimeError, "Failing closed: 1 of 2"):
                    batch_transcribe.transcribe_directory(videos, transcripts)

            summary = json.loads((transcripts / "transcription_summary.json").read_text(encoding="utf-8"))
            self.assertEqual(summary["successful"], 1)
            self.assertEqual(summary["failed"], 1)
            self.assertFalse((transcripts / "video_02.wav").exists())


if __name__ == "__main__":
    unittest.main()
