"""运行 python3 -B test_calculate.py，仅使用内存测试数据和同目录 CSV。"""
import io
import unittest
from fractions import Fraction
from unittest.mock import Mock

from calculate import HERE, estimate, replay


def dataset(name, replace_from, replace_to):
    data = (HERE / name).read_text(encoding="utf-8")
    if replace_from not in data:
        raise ValueError(f"样例不存在 {replace_from}")
    file = Mock()
    file.open.return_value = io.StringIO(data.replace(replace_from, replace_to, 1))
    return file


class IncrementalValueTest(unittest.TestCase):
    def test_daily(self):
        n, amount = replay()
        self.assertEqual((n["all"], n["block"]), (200_000, 2_000))
        self.assertEqual((amount["all"], amount["block"]), (100_000_000, 1_000_000))
        self.assertEqual([amount[k] for k in "ABC"], [600_000, 500_000, 400_000])
        self.assertEqual([n["without_" + k] for k in ("A", "B", "C", "BC")], [400, 400, 0, 600])

    def test_invalid_decision(self):
        with self.assertRaises(ValueError):
            replay(dataset("applications.csv", "A,block", "A,pass"))

    def test_overlapping_ids(self):
        with self.assertRaises(ValueError):
            replay(dataset("applications.csv", "401,800", "400,800"))

    def test_invalid_hit(self):
        with self.assertRaises(ValueError):
            replay(dataset("applications.csv", "A|B", "A|A"))

    def test_experiment(self):
        strata, deltas, benefit, se = estimate()
        self.assertEqual(strata["new"], (3000, 1, 3000))
        self.assertEqual(strata["returning"], (7000, Fraction(-1, 2), -3500))
        self.assertEqual(deltas, [5600, 5000, 1100])
        self.assertEqual(benefit, -500)
        self.assertAlmostEqual(se, 2437.36, 2)

    def test_weights(self):
        self.assertEqual(estimate(new_pct=60)[2], 4000)
        self.assertEqual(estimate(new_pct=0)[2], -5000)
        self.assertEqual(estimate(new_pct=100)[2], 10000)

    def test_sensitivity(self):
        self.assertEqual(estimate(margin=4)[2], 500)
        self.assertEqual(estimate(review=0)[2], 600)
        self.assertEqual(estimate(loss=0)[2], -6100)

    def test_out_of_bounds(self):
        with self.assertRaises(ValueError):
            estimate(new_pct=120)
        with self.assertRaises(ValueError):
            estimate(review=-1)

    def test_impossible_counts(self):
        with self.assertRaises(ValueError):
            estimate(dataset("experiment.csv", "2400", "3000"))

    def test_duplicate_arm(self):
        with self.assertRaises(ValueError):
            estimate(dataset("experiment.csv", "new,plus_b", "new,base"))


if __name__ == "__main__":
    unittest.main()
