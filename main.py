"""消费 ETF 每日决策监控一键入口。"""

from __future__ import annotations

from pathlib import Path
import yaml

from src.analyzer import analyze_etf
from src.fetcher import fetch_etf_history
from src.report import generate_reports


def run(config_path: str | Path = "config.yaml") -> None:
    cfg = yaml.safe_load(Path(config_path).read_text(encoding="utf-8"))
    lookback = int(cfg.get("lookback_days", 120))
    cache_dir = cfg.get("cache_dir", "data")
    report_dir = cfg.get("report_dir", "reports")

    results = []
    for item in cfg["etfs"]:
        df = fetch_etf_history(item["code"], lookback_days=lookback, cache_dir=cache_dir)
        results.append(analyze_etf(item["code"], item["name"], item.get("note", ""), df))

    md_path, html_path = generate_reports(results, report_dir=report_dir)
    print(f"日报已生成:\n- Markdown: {md_path}\n- HTML: {html_path}")


if __name__ == "__main__":
    run()
