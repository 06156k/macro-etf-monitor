"""analyze_etf 与 compute_allocation 单元测试。"""

import unittest
from datetime import datetime, timedelta

import pandas as pd

from src.analyzer import analyze_etf, compute_allocation


def _make_mock_df(days: int = 65, trend: float = 0.005) -> pd.DataFrame:
    start = datetime(2026, 1, 1)
    rows = []
    price = 1.0
    for i in range(days):
        step = trend + (0.002 if i % 2 == 0 else -0.001)
        price = max(0.3, price * (1 + step))
        rows.append({
            "date": (start + timedelta(days=i)).strftime("%Y-%m-%d"),
            "open": round(price * 0.995, 4),
            "high": round(price * 1.01, 4),
            "low": round(price * 0.99, 4),
            "close": round(price, 4),
            "volume": 1_000_000 + i * 10_000,
            "amount": (1_000_000 + i * 10_000) * price,
            "pct_chg": round(trend * 100, 2),
            "turnover": 2.5,
        })
    return pd.DataFrame(rows)


class TestMacroAnalyzer(unittest.TestCase):
    def test_analyze_uptrend_fields(self) -> None:
        df = _make_mock_df(days=65, trend=0.006)
        res = analyze_etf("513100", "纳指ETF", "测试", df, role="美股科技进攻", category="offense", max_weight=35, qdii=True)
        self.assertEqual(res["code"], "513100")
        self.assertTrue(0 <= res["score"] <= 100)
        self.assertTrue(res["confirmed_above_ma20"])
        self.assertGreater(res["mom_20"], 0)
        self.assertGreater(res["volatility_20"], 0)
        self.assertIn("QDII", res["plain_logic"])

    def test_compute_allocation_sum_100_and_caps(self) -> None:
        up = _make_mock_df(65, 0.007)
        flat = _make_mock_df(65, 0.001)
        down = _make_mock_df(65, -0.008)
        results = [
            analyze_etf("513100", "纳指ETF", "", up, category="offense", max_weight=35),
            analyze_etf("159819", "人工智能ETF", "", up, category="offense", max_weight=35),
            analyze_etf("159928", "消费ETF", "", down, category="offense", max_weight=35),
            analyze_etf("512890", "红利低波ETF", "", flat, category="defense", max_weight=35),
            analyze_etf("518880", "黄金ETF", "", up, category="hedge", max_weight=35),
            analyze_etf("511090", "30年国债ETF", "", flat, category="hedge", max_weight=40),
        ]
        macro = compute_allocation(results)
        total_w = sum(r["target_weight"] for r in results)
        self.assertEqual(total_w, 100)
        for r in results:
            self.assertLessEqual(r["target_weight"], r["max_weight"])
        # 下跌趋势标的应被过滤压降至 0%
        consumer = next(r for r in results if r["code"] == "159928")
        self.assertEqual(consumer["target_weight"], 0)
        self.assertIn("risk_temp", macro)

    def test_compute_allocation_bear_market_defense(self) -> None:
        down = _make_mock_df(65, -0.009)
        results = [
            analyze_etf("513100", "纳指ETF", "", down, category="offense", max_weight=35),
            analyze_etf("159819", "人工智能ETF", "", down, category="offense", max_weight=35),
            analyze_etf("518880", "黄金ETF", "", down, category="hedge", max_weight=35),
            analyze_etf("511090", "30年国债ETF", "", down, category="hedge", max_weight=40),
            analyze_etf("512890", "红利低波ETF", "", down, category="defense", max_weight=35),
        ]
        compute_allocation(results)
        self.assertEqual(sum(r["target_weight"] for r in results), 100)
        offense_w = sum(r["target_weight"] for r in results if r["category"] == "offense")
        self.assertEqual(offense_w, 0)


if __name__ == "__main__":
    unittest.main()
