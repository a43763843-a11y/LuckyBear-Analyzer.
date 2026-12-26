import unittest
from roulette_engine import analyze, color, dozen, column, wheel_neighbors, validate_number, backtest_strategies

class RouletteEngineTests(unittest.TestCase):
    def test_wheel_has_37_unique_numbers(self):
        from roulette_engine import WHEEL
        self.assertEqual(len(WHEEL), 37)
        self.assertEqual(set(WHEEL), set(range(37)))

    def test_color_and_groups(self):
        self.assertEqual(color(0), "green")
        self.assertEqual(color(1), "red")
        self.assertEqual(color(2), "black")
        self.assertEqual(dozen(0), 0)
        self.assertEqual(dozen(12), 1)
        self.assertEqual(dozen(13), 2)
        self.assertEqual(dozen(25), 3)
        self.assertEqual(column(1), 1)
        self.assertEqual(column(2), 2)
        self.assertEqual(column(3), 3)

    def test_analysis_counts(self):
        result = analyze([0, 1, 1, 2, 36])
        self.assertEqual(result["total"], 5)
        self.assertEqual(result["rows"][0]["number"], 1)
        self.assertEqual(result["rows"][0]["count"], 2)
        self.assertEqual(result["green"], 1)
        self.assertEqual(result["red"] + result["black"] + result["green"], 5)

    def test_validation(self):
        with self.assertRaises(ValueError):
            validate_number(37)
        with self.assertRaises(ValueError):
            validate_number(2.5)

    def test_neighbors(self):
        self.assertEqual(len(wheel_neighbors(0, 2)), 5)
        self.assertEqual(wheel_neighbors(0, 0), [0])

    def test_backtest_red_and_zero(self):
        result = {x["strategy"]: x for x in backtest_strategies([1, 0])}
        self.assertEqual(result["Красное"]["net"], 0)
        self.assertEqual(result["Чёрное"]["net"], -2)

    def test_dozen_backtest_payout(self):
        result = {x["strategy"]: x for x in backtest_strategies([1])}
        self.assertEqual(result["1-я дюжина"]["net"], 2)

if __name__ == "__main__":
    unittest.main()
