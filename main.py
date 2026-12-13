"""全球宏观对冲 ETF 每日决策与成长看板一键入口。"""

from __future__ import annotations

from pathlib import Path
import yaml

from src.ai_digest import generate_ai_macro_digest
from src.analyzer import analyze_etf, compute_allocation, compute_allocation_history
from src.backtest import run_backtest
from src.fetcher import fetch_etf_history
from src.news import fetch_macro_news
from src.report import generate_reports


def run(config_path: str | Path = "config.yaml") -> None:
    cfg = yaml.safe_load(Path(config_path).read_text(encoding="utf-8"))
    lookback = int(cfg.get("lookback_days", 280))
    cache_dir = cfg.get("cache_dir", "data")
    report_dir = cfg.get("report_dir", "reports")
    rebalance_threshold = int(cfg.get("rebalance_threshold", 10))

    results = []
    dfs_by_code = {}
    for item in cfg["etfs"]:
        df = fetch_etf_history(item["code"], lookback_days=lookback, cache_dir=cache_dir)
        dfs_by_code[item["code"]] = df
        results.append(
            analyze_etf(
                item["code"],
                item["name"],
                item.get("note", ""),
                df,
                role=item.get("role", "核心资产"),
                category=item.get("category", "offense"),
                max_weight=int(item.get("max_weight", 35)),
                qdii=bool(item.get("qdii", False)),
            )
        )

    macro = compute_allocation(results, rebalance_threshold=rebalance_threshold)
    alloc_history = compute_allocation_history(
        cfg["etfs"], dfs_by_code, days=10, rebalance_threshold=rebalance_threshold
    )
    backtest_data = run_backtest(
        cfg["etfs"], dfs_by_code, rebalance_every=5, cost_rate=0.0005, rebalance_threshold=rebalance_threshold
    )
    news_data = fetch_macro_news(cfg["etfs"])
    ai_digest = generate_ai_macro_digest(results, news_data)
    md_path, html_path = generate_reports(
        results,
        macro=macro,
        news_data=news_data,
        alloc_history=alloc_history,
        ai_digest=ai_digest,
        backtest_data=backtest_data,
        report_dir=report_dir,
    )
    print(f"宏观风向: {macro['regime']} (温度计 {macro['risk_temp']}/100)")
    if backtest_data:
        print(
            f"1年真实回测({backtest_data['start_date']}~{backtest_data['end_date']}): "
            f"策略 {backtest_data['strategy_return']:+.2f}% (最大回撤 -{backtest_data['strategy_mdd']:.2f}%, 夏普 {backtest_data['strategy_sharpe']}) "
            f"vs 6只等权 {backtest_data['bench_return']:+.2f}% (最大回撤 -{backtest_data['bench_mdd']:.2f}%)"
        )
    print(f"已抓取财经新闻: {news_data['total_fetched']} 条 | AI 精读卡: {len(ai_digest.get('cards', [])) if ai_digest else 0} 张")
    print(f"日报已生成:\n- Markdown: {md_path}\n- HTML: {html_path}")


if __name__ == "__main__":
    run()
