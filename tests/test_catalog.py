from __future__ import annotations

import unittest

from modules.catalog import canonicalize, get_book, load_catalog, validate_catalog


class CatalogTests(unittest.TestCase):
    def test_catalog_is_valid_and_has_five_books(self) -> None:
        catalog = load_catalog()
        self.assertEqual(validate_catalog(catalog), [])
        self.assertEqual(len(catalog["books"]), 5)

    def test_complete_name_wins_over_adjacent_aliases(self) -> None:
        catalog = load_catalog()
        book = get_book("the-idiot", catalog)
        result, _ = canonicalize("列夫·尼古拉耶维奇·梅诗金公爵来了。", book)
        self.assertEqual(result, "梅诗金来了。")

    def test_demons_keeps_the_two_maryas_separate(self) -> None:
        catalog = load_catalog()
        book = get_book("demons", catalog)
        result, _ = canonicalize(
            "玛丽娅·伊格纳捷夫娜找到了玛丽娅·季莫费耶夫娜·列比亚德金娜。",
            book,
        )
        self.assertEqual(result, "玛丽娅·沙托娃找到了玛丽娅·列比亚德金娜。")

    def test_karamazov_nicknames_resolve_to_one_name(self) -> None:
        book = get_book("brothers-karamazov")
        result, stats = canonicalize(
            "德米特里·卡拉马佐夫又被称为米特里，也叫米嘉。",
            book,
        )
        self.assertEqual(
            result,
            "德米特里·卡拉马佐夫又被称为德米特里，也叫德米特里。",
        )
        self.assertNotIn("德德米特里", result)
        self.assertEqual(stats["dmitri"], 3)


if __name__ == "__main__":
    unittest.main()
