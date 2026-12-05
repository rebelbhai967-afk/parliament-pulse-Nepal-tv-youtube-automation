import unittest

from src.collection_selection import select_balanced_collections


class BalancedCollectionSelectionTests(unittest.TestCase):
    def test_reserves_slots_for_digital_archive_from_both_houses(self):
        collections = []
        for house, source_id in (
            ("National Assembly", "national_assembly"),
            ("House of Representatives", "house_of_representatives"),
        ):
            for platform in ("legacy_parliament", "digital_parliament"):
                for number in range(1, 8):
                    collections.append({
                        "house": house,
                        "source_id": source_id,
                        "platform": platform,
                        "url": f"https://example.test/{source_id}/{platform}/{number}",
                    })

        selected = select_balanced_collections(collections, 12)
        counts = {}
        for item in selected:
            key = (item["house"], item["platform"])
            counts[key] = counts.get(key, 0) + 1

        self.assertEqual(len(selected), 12)
        self.assertEqual(
            counts,
            {
                ("National Assembly", "legacy_parliament"): 3,
                ("National Assembly", "digital_parliament"): 3,
                ("House of Representatives", "legacy_parliament"): 3,
                ("House of Representatives", "digital_parliament"): 3,
            },
        )

    def test_legacy_only_archive_still_fills_requested_limit(self):
        collections = [
            {
                "house": house,
                "platform": "legacy_parliament",
                "url": f"https://example.test/{house}/{number}",
            }
            for house in ("National Assembly", "House of Representatives")
            for number in range(5)
        ]
        selected = select_balanced_collections(collections, 8)
        self.assertEqual(len(selected), 8)
        self.assertEqual(
            {item["house"] for item in selected},
            {"National Assembly", "House of Representatives"},
        )

    def test_duplicate_urls_are_not_selected_twice(self):
        item = {
            "house": "National Assembly",
            "platform": "legacy_parliament",
            "url": "https://example.test/session",
        }
        self.assertEqual(select_balanced_collections([item, dict(item)], 4), [item])

    def test_zero_limit_returns_empty(self):
        self.assertEqual(select_balanced_collections([], 0), [])


if __name__ == "__main__":
    unittest.main()
