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


    def test_transcription_uses_cpu_fast_path_without_word_timestamps(self):
        class Info:
            language = "ne"
            language_probability = 0.99

        class Segment:
            start = 0.0
            end = 1.0
            text = "नमस्कार"
            avg_logprob = -0.1
            compression_ratio = 1.0
            no_speech_prob = 0.0

        class Model:
            def __init__(self):
                self.kwargs = None

            def transcribe(self, audio_path, **kwargs):
                self.kwargs = kwargs
                return iter([Segment()]), Info()

        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            video = root / "video_01.mp4"
            output = root / "video_01.json"
            video.write_bytes(b"video")
            model = Model()

            with patch.object(batch_transcribe, "run_ffmpeg"), patch.dict(
                "os.environ",
                {"WHISPER_BEAM_SIZE": "1", "WHISPER_TEMPERATURE": "0.0"},
            ):
                result = batch_transcribe.transcribe_video(model, video, output)

            self.assertEqual(result["segments"][0]["nepali"], "नमस्कार")
            self.assertEqual(model.kwargs["beam_size"], 1)
            self.assertEqual(model.kwargs["temperature"], 0.0)
            self.assertFalse(model.kwargs["word_timestamps"])
            self.assertTrue(output.exists())


if __name__ == "__main__":
    unittest.main()
