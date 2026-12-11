"""python3 -m unittest discover -s tests"""
import importlib.util
import unittest
from pathlib import Path

spec = importlib.util.spec_from_file_location("build", Path(__file__).resolve().parent.parent / "tools" / "build.py")
build = importlib.util.module_from_spec(spec)
spec.loader.exec_module(build)


class MarkdownTest(unittest.TestCase):
    def test_escapes_html(self):
        out = build.markdown("<script>alert(1)</script> and **<b>bold</b>**")
        self.assertNotIn("<script>", out)
        self.assertIn("&lt;script&gt;", out)
        self.assertIn("<strong>&lt;b&gt;bold&lt;/b&gt;</strong>", out)

    def test_blocks_javascript_links(self):
        out = build.markdown("[click](javascript:alert(1))")
        self.assertNotIn('href="javascript', out)

    def test_code_fence_kept_verbatim(self):
        out = build.markdown("```python\nprint('<hi>')\n```")
        self.assertIn("print(&#x27;&lt;hi&gt;&#x27;)", out)

    def test_front_matter(self):
        meta, body = build.front_matter("---\ntitle: A: B\ndraft: true\n---\nHello")
        self.assertEqual(meta["title"], "A: B")
        self.assertEqual(body.strip(), "Hello")


if __name__ == "__main__":
    unittest.main()
