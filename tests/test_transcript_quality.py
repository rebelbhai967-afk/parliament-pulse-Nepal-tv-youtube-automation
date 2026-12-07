import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from batch_analyze_v2 import transcript_quality_issues


class TranscriptQualityGateTests(unittest.TestCase):
    def test_accepts_sufficient_devanagari_transcript_with_good_confidence(self):
        text = (
            "सरकारले आगामी आर्थिक वर्षको बजेट र विकास योजनाबारे संसदमा जानकारी दिएको छ। "
            "सांसदहरूले शिक्षा स्वास्थ्य रोजगारी तथा सार्वजनिक सेवाका विषयमा प्रश्न उठाएका छन्। "
            "सम्बन्धित मन्त्रीले उठेका प्रश्नको जवाफ दिँदै आवश्यक निर्णयबारे स्पष्ट पारेका छन्। "
            "सरकारले नीति तथा कार्यक्रम कार्यान्वयन गर्न बजेट विनियोजन र समयसीमा निर्धारण गर्ने जानकारी पनि दिएको छ।"
        )
        text = text * 3
        self.assertEqual(transcript_quality_issues(text, -0.25), [])

    def test_rejects_low_whisper_confidence(self):
        text = (
            "सरकारले आगामी आर्थिक वर्षको बजेट र विकास योजनाबारे संसदमा जानकारी दिएको छ। "
            "सांसदहरूले शिक्षा स्वास्थ्य रोजगारी तथा सार्वजनिक सेवाका विषयमा प्रश्न उठाएका छन्।"
        )
        text = text * 3
        self.assertIn("low_whisper_confidence", transcript_quality_issues(text, -1.2))

    def test_rejects_short_or_empty_transcript(self):
        self.assertIn("too_few_letters", transcript_quality_issues("नमस्कार", -0.1))


if __name__ == "__main__":
    unittest.main()
