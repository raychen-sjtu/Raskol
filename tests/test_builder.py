from __future__ import annotations

import unittest

from modules.catalog import get_book
from scripts.build_library import reader_header


class BuilderTests(unittest.TestCase):
    def test_chinese_reader_header_keeps_source_details(self) -> None:
        header = reader_header(get_book("crime-and-punishment"))
        self.assertIn("陀氏轻读 · RASKOL 中文人名统一阅读版", header)
        self.assertIn("岳麟 译", header)
        self.assertIn("ISBN：9787532763702", header)
        self.assertIn("正文、段落和叙事顺序不作改写", header)


if __name__ == "__main__":
    unittest.main()
