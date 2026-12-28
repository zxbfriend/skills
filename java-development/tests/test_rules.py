"""用 Python 标准库检验离线规约库与检索器，运行不需要 Maven 或网络。"""
from collections import Counter
from pathlib import Path
import os
import re
import subprocess
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import rules


class HandbookTest(unittest.TestCase):
    def test_edition(self):
        sizes = {
            1: [19, 6, 13, 26, 7, 21, 19, 14, 12, 14, 9],
            2: [13, 13, 14], 3: [16], 4: [11], 5: [16, 11, 13, 10],
            6: [3, 13, 8], 7: [20],
        }
        expected = [
            f"{chapter}.{part}.{num}"
            for chapter, lengths in sizes.items()
            for part, length in enumerate(lengths, start=int(len(lengths) > 1))
            for num in range(1, length + 1)
        ]
        rows = [row for file in rules.sections() for row in rules.rules(file)]
        self.assertEqual([row[0] for row in rows], expected)
        grades = Counter()
        for key, info, body in rows:
            with self.subTest(key=key):
                levels = re.findall(r"【(强制|推荐|参考)】", body)
                grades.update(levels)
                priorities = re.findall(r"P[012]", info)
                self.assertEqual(len(priorities), len(levels))
                for priority, level in zip(priorities, levels):
                    self.assertEqual(priority == "P2", level != "强制")
                self.assertRegex(info, r"PDF 第 \d+ 页$")
                self.assertEqual(body.count("```") % 2, 0)
                self.assertRegex(body, r"\*\*补充正例\*\*\s+\S")
                self.assertRegex(body, r"\*\*补充反例\*\*\s+\S")
        self.assertEqual(grades, {"强制": 192, "推荐": 96, "参考": 36})

    def run_cli(self, *args):
        return subprocess.run(
            [sys.executable, "-B", str(ROOT / "scripts/rules.py"), *args],
            stdout=subprocess.PIPE, stderr=subprocess.PIPE, encoding="utf-8",
            errors="replace", cwd=ROOT.parent,
        )

    def test_lookup_boundaries(self):
        result = self.run_cli("get", "1.6.10", "2.2.5")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("addAll", result.stdout)
        self.assertIn("回滚", result.stdout)
        self.assertEqual(result.stdout.count("### "), 2)
        self.assertNotIn("ConcurrentHashMap", result.stdout)
        result = self.run_cli("get", "1.7.4", "1.7.999")
        self.assertNotEqual(result.returncode, 0)
        self.assertFalse(result.stdout)

    def test_filter_and_page(self):
        result = self.run_cli("find", "--section", "1.7", "--tier", "P0", "ThreadLocal")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("1.7.6 ·", result.stdout)
        self.assertNotIn("补充反例", result.stdout)
        self.assertNotIn("P2", result.stdout)
        first = self.run_cli("find", "--limit", "2").stdout.splitlines()
        second = self.run_cli("find", "--offset", "2", "--limit", "2").stdout.splitlines()
        self.assertEqual(len(first), 3)
        self.assertEqual(len(second), 3)
        self.assertFalse(set(first[1:]) & set(second[1:]))
        self.assertNotEqual(self.run_cli("find", "--section", "../1.7").returncode, 0)

    def test_chinese_cli_error_when_default_encoding_is_gbk(self):
        result = subprocess.run(
            [sys.executable, "-B", str(ROOT / "scripts/rules.py"), "code", "Z9999"],
            capture_output=True, cwd=ROOT.parent,
            env={**os.environ, "PYTHONIOENCODING": "gbk"},
        )
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("未找到该错误码", result.stderr.decode("utf-8"))

    def test_mixed_priority(self):
        row = next(rules.lookup(["1.4.13"]))
        self.assertIn("子项3 P2", row)
        result = self.run_cli("find", "--section", "1.4", "--level", "推荐", "--tier", "P1")
        self.assertNotEqual(result.returncode, 0)
        self.assertFalse(result.stdout)

    def test_error_codes(self):
        self.assertIn("数据库死锁", rules.error_code("C0331"))
        self.assertIn("00000", rules.error_code("00000"))
        with self.assertRaises(ValueError):
            rules.error_code("C9999")


if __name__ == "__main__":
    unittest.main()
