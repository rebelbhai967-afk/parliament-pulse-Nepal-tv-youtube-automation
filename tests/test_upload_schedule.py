import unittest
from datetime import datetime, timedelta, timezone

from src.upload_youtube_batch import validate_publish_at


class PublishScheduleValidationTests(unittest.TestCase):
    def test_accepts_future_utc_timestamp(self):
        future = (datetime.now(timezone.utc) + timedelta(days=1)).isoformat()
        validate_publish_at(future)

    def test_rejects_timestamp_without_timezone(self):
        with self.assertRaisesRegex(ValueError, "must include a timezone"):
            validate_publish_at("2026-12-06T20:00:00")

    def test_rejects_invalid_timestamp(self):
        with self.assertRaisesRegex(ValueError, "ISO-8601"):
            validate_publish_at("tomorrow at 8 PM")

    def test_rejects_timestamp_in_the_past(self):
        past = (datetime.now(timezone.utc) - timedelta(minutes=1)).isoformat()
        with self.assertRaisesRegex(ValueError, "must be in the future"):
            validate_publish_at(past)

    def test_empty_timestamp_means_no_schedule(self):
        validate_publish_at("")


if __name__ == "__main__":
    unittest.main()
