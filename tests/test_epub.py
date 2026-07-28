from __future__ import annotations

import unittest

from modules.epub import _TextParser


class EpubTests(unittest.TestCase):
    def test_html_parser_keeps_paragraphs_and_drops_scripts(self) -> None:
        parser = _TextParser()
        parser.feed("<h1>标题</h1><p>第一段<br>下一行</p><script>bad()</script>")
        self.assertEqual(parser.text(), "标题\n\n第一段\n下一行")


if __name__ == "__main__":
    unittest.main()
