"""全球宏观对冲 ETF 策略真实历史回测引擎（严格无未来函数，含每周再平衡与手续费磨损）。"""

from __future__ import annotations

import math
from typing import Any, Dict, List, Optional

import pandas as pd

from src.analyzer import analyze_etf, compute_allocation


def run_backtest(
    etf_configs: List[Dict[str, Any]],
    dfs_by_code: Dict[str, pd.DataFrame],
    *,
    rebalance_every: int = 5,
    cost_rate: float = 0.0005,
    rebalance_threshold: int = 10,
) -> Optional[Dict[str, Any]]:
    """
    基于真实历史前复权日线，按当前策略规则做严格无未来函数回测：
    - 前 20 个交易日用于预热 MA20 等指标；
    - 从第 21 日起，每 rebalance_every 个交易日（约每周一次）按当日收盘数据计算目标仓位；
    - 仅在首次建仓或单只标的偏离 >= rebalance_threshold 时调仓（扣除双边换手 * cost_rate 磨损）；
    - 新仓位作用于次日收益（T 日信号 -> T+1 日收益），彻底杜绝未来函数；
    - 同期对比「6 只 ETF 等权买入持有不动」基准曲线。
    """
    date_sets = [set(df["date"].astype(str)) for df in dfs_by_code.values() if not df.empty]
    if not date_sets:
        return None
    common_dates = sorted(set.intersection(*date_sets))
    if len(common_dates) < 60:
        return None

    # 对齐收盘价与日收益率表
    close_df = pd.DataFrame(index=common_dates)
    for item in etf_configs:
        code = item["code"]
        s = dfs_by_code[code].set_index("date")["close"].reindex(common_dates).astype(float)
        close_df[code] = s
    ret_df = close_df.pct_change().fillna(0.0)

    codes = [item["code"] for item in etf_configs]
    n_assets = len(codes)
    warmup = 20

    strat_nav = 1.0
    bench_nav = 1.0
    cur_weights: Dict[str, float] = {c: 0.0 for c in codes}
    bench_weights: Dict[str, float] = {c: 1.0 / n_assets for c in codes}

    strat_daily_rets: List[float] = []
    bench_daily_rets: List[float] = []
    curve: List[Dict[str, Any]] = []
    rebalance_count = 0

    for idx in range(warmup, len(common_dates)):
        d = common_dates[idx]

        # 1. 先用昨日确定的仓位结算今日收益（无未来函数）
        if idx > warmup:
            s_ret = sum(cur_weights[c] * float(ret_df.loc[d, c]) for c in codes)
            b_ret = sum(bench_weights[c] * float(ret_df.loc[d, c]) for c in codes)
            strat_nav *= (1.0 + s_ret)
            bench_nav *= (1.0 + b_ret)
            strat_daily_rets.append(s_ret)
            bench_daily_rets.append(b_ret)

            # 仓位随当日涨跌自然漂移
            if (1.0 + s_ret) > 0:
                cur_weights = {c: cur_weights[c] * (1.0 + float(ret_df.loc[d, c])) / (1.0 + s_ret) for c in codes}

        # 2. 到达调仓日（首日建仓，之后每 5 个交易日检查一次）
        if idx == warmup or ((idx - warmup) % rebalance_every == 0):
            day_results = []
            for item in etf_configs:
                code = item["code"]
                sub = dfs_by_code[code][dfs_by_code[code]["date"] <= d]
                if len(sub) < 20:
                    continue
                day_results.append(
                    analyze_etf(
                        code,
                        item["name"],
                        item.get("note", ""),
                        sub,
                        role=item.get("role", "核心资产"),
                        category=item.get("category", "offense"),
                        max_weight=int(item.get("max_weight", 35)),
                        qdii=bool(item.get("qdii", False)),
                    )
                )
            if len(day_results) == n_assets:
                compute_allocation(day_results, rebalance_threshold=rebalance_threshold)
                target_w = {r["code"]: r["target_weight"] / 100.0 for r in day_results}

                # 首次建仓或最大偏离 >= rebalance_threshold 时执行调仓
                max_drift = max(abs(target_w[c] - cur_weights[c]) * 100.0 for c in codes)
                if idx == warmup or max_drift >= rebalance_threshold:
                    turnover = sum(abs(target_w[c] - cur_weights[c]) for c in codes) / 2.0
                    strat_nav *= max(0.0, 1.0 - turnover * cost_rate)
                    cur_weights = target_w
                    rebalance_count += 1

        curve.append({
            "d": d,
            "s": round((strat_nav - 1.0) * 100.0, 2),
            "b": round((bench_nav - 1.0) * 100.0, 2),
        })

    if len(strat_daily_rets) < 20:
        return None

    strat_metrics = _calc_perf_metrics(strat_daily_rets, strat_nav)
    bench_metrics = _calc_perf_metrics(bench_daily_rets, bench_nav)

    # 曲线抽样到最多 90 个点（含首尾），保持 SVG 轻量清晰
    sampled = _downsample_curve(curve, max_points=90)

    return {
        "start_date": common_dates[warmup],
        "end_date": common_dates[-1],
        "trading_days": len(strat_daily_rets),
        "rebalance_count": rebalance_count,
        "cost_bps": int(round(cost_rate * 10000)),
        "strategy_return": strat_metrics["total_return"],
        "strategy_annual": strat_metrics["annual_return"],
        "strategy_mdd": strat_metrics["max_drawdown"],
        "strategy_sharpe": strat_metrics["sharpe"],
        "bench_return": bench_metrics["total_return"],
        "bench_annual": bench_metrics["annual_return"],
        "bench_mdd": bench_metrics["max_drawdown"],
        "bench_sharpe": bench_metrics["sharpe"],
        "excess_return": round(strat_metrics["total_return"] - bench_metrics["total_return"], 2),
        "curve": sampled,
    }


def _calc_perf_metrics(daily_rets: List[float], final_nav: float) -> Dict[str, float]:
    n = len(daily_rets)
    total_ret = (final_nav - 1.0) * 100.0
    annual_ret = ((final_nav ** (252.0 / max(n, 1))) - 1.0) * 100.0

    # 最大回撤
    peak = 1.0
    nav = 1.0
    max_dd = 0.0
    for r in daily_rets:
        nav *= (1.0 + r)
        if nav > peak:
            peak = nav
        dd = (peak - nav) / peak * 100.0
        if dd > max_dd:
            max_dd = dd

    # 年化夏普比率（假设无风险利率 2.0%）
    mean_r = sum(daily_rets) / n
    var_r = sum((r - mean_r) ** 2 for r in daily_rets) / max(n - 1, 1)
    std_r = math.sqrt(var_r)
    rf_daily = 0.02 / 252.0
    sharpe = ((mean_r - rf_daily) / std_r * math.sqrt(252.0)) if std_r > 1e-9 else 0.0

    return {
        "total_return": round(total_ret, 2),
        "annual_return": round(annual_ret, 2),
        "max_drawdown": round(max_dd, 2),
        "sharpe": round(sharpe, 2),
    }


def _downsample_curve(curve: List[Dict[str, Any]], max_points: int = 90) -> List[Dict[str, Any]]:
    if len(curve) <= max_points:
        return curve
    step = (len(curve) - 1) / (max_points - 1)
    indices = sorted({int(round(i * step)) for i in range(max_points - 1)} | {len(curve) - 1})
    return [curve[i] for i in indices]
