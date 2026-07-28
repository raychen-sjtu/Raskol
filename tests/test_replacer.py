from __future__ import annotations

import unittest

from modules.mapper import build_variant_to_std
from modules.replacer import replace_entities


class ReplacerTests(unittest.TestCase):
    def test_longest_match_and_no_cascade(self) -> None:
        mapping = {
            "Rodion Romanovitch": "raskolnikov",
            "Rodion": "rodion-other",
            "Rodya": "raskolnikov",
        }
        display = {"raskolnikov": "Raskolnikov", "rodion-other": "Rodion"}
        result, stats = replace_entities(
            "Rodion Romanovitch was called Rodya.",
            mapping,
            display_map=display,
        )
        self.assertEqual(result, "Raskolnikov was called Raskolnikov.")
        self.assertEqual(stats, {"raskolnikov": 2})

    def test_latin_alias_does_not_match_inside_patronymic(self) -> None:
        result, stats = replace_entities(
            "Ivan spoke to Ivanovitch.",
            {"Ivan": "ivan"},
            display_map={"ivan": "IVAN"},
        )
        self.assertEqual(result, "IVAN spoke to Ivanovitch.")
        self.assertEqual(stats, {"ivan": 1})

    def test_chinese_alias_matches_without_spaces(self) -> None:
        result, _ = replace_entities(
            "后来罗佳回到了房间。",
            {"罗佳": "raskolnikov"},
            display_map={"raskolnikov": "拉斯柯尔尼科夫"},
        )
        self.assertEqual(result, "后来拉斯柯尔尼科夫回到了房间。")

    def test_strict_mapping_rejects_conflicts(self) -> None:
        with self.assertRaises(ValueError):
            build_variant_to_std({"a": ["Ivan"], "b": ["Ivan"]}, strict=True)


if __name__ == "__main__":
    unittest.main()
