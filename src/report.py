"""每日决策简报生成器（Markdown + 基础 HTML 看板）。"""

from __future__ import annotations

from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Tuple


def generate_reports(results: List[Dict[str, Any]], report_dir: str | Path = "reports") -> Tuple[Path, Path]:
    out_dir = Path(report_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    report_date = results[0]["trade_date"] if results else datetime.now().strftime("%Y-%m-%d")

    md_path = out_dir / f"{report_date}.md"
    html_path = out_dir / f"{report_date}.html"

    md_path.write_text(_render_markdown(report_date, results), encoding="utf-8")
    html_path.write_text(_render_html(report_date, results), encoding="utf-8")
    return md_path, html_path


def _render_markdown(report_date: str, results: List[Dict[str, Any]]) -> str:
    lines = [
        f"# 消费 ETF 每日决策简报（{report_date}）",
        "",
        "| 代码 | 名称 | 收盘价 | 涨跌幅 | 成交额(亿) | RSI(6) | 量比 | 评分 | 结论 |",
        "|---|---|---:|---:|---:|---:|---:|---:|---|",
    ]
    for r in results:
        lines.append(
            f"| {r['code']} | {r['name']} | {r['close']} | {r['pct_chg']:+.2f}% | "
            f"{r['amount_yi']} | {r['rsi6']} | {r['vol_ratio']} | {r['score']} | {r['stance']} |"
        )
    lines.append("")
    for r in results:
        lines.extend([
            f"## {r['name']}（{r['code']}）— {r['stance']}（{r['score']}分）",
            f"- 支撑位 / 压力位（近20日）：{r['support_20']} / {r['resistance_20']}",
            f"- 积极信号：{'；'.join(r['signals'])}",
            f"- 风险提示：{'；'.join(r['risks'])}",
            "",
        ])
    lines.append("> 免责声明：以上内容仅为客观技术指标整理，不构成任何投资建议。")
    return "\n".join(lines)


def _render_html(report_date: str, results: List[Dict[str, Any]]) -> str:
    cards = []
    for r in results:
        badge_cls = "strong" if r["score"] >= 65 else ("neutral" if r["score"] >= 45 else "weak")
        sig_li = "".join(f"<li>{s}</li>" for s in r["signals"])
        risk_li = "".join(f"<li>{s}</li>" for s in r["risks"])
        cards.append(f"""
        <section class="card">
          <div class="card-head">
            <div><h3>{r['name']} <small>{r['code']}</small></h3><p class="note">{r['note']}</p></div>
            <span class="badge {badge_cls}">{r['stance']} · {r['score']}分</span>
          </div>
          <div class="metrics">
            <div><span>收盘价</span><strong>{r['close']}</strong></div>
            <div><span>涨跌幅</span><strong>{r['pct_chg']:+.2f}%</strong></div>
            <div><span>成交额</span><strong>{r['amount_yi']} 亿</strong></div>
            <div><span>RSI(6)</span><strong>{r['rsi6']}</strong></div>
            <div><span>5日量比</span><strong>{r['vol_ratio']}</strong></div>
            <div><span>20日区间</span><strong>{r['support_20']} ~ {r['resistance_20']}</strong></div>
          </div>
          <div class="lists">
            <div><h4>积极信号</h4><ul>{sig_li}</ul></div>
            <div><h4>风险提示</h4><ul>{risk_li}</ul></div>
          </div>
        </section>""")
    return f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="UTF-8" />
<meta name="viewport" content="width=device-width, initial-scale=1.0" />
<title>消费 ETF 每日决策日报 - {report_date}</title>
<style>
  body {{ font-family: -apple-system, BlinkMacSystemFont, "PingFang SC", sans-serif; background: #f8fafc; color: #0f172a; margin: 0; padding: 24px; }}
  .wrap {{ max-width: 1080px; margin: 0 auto; }}
  .grid {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(460px, 1fr)); gap: 16px; }}
  .card {{ background: #fff; border-radius: 12px; padding: 18px; box-shadow: 0 2px 10px rgba(15,23,42,.06); }}
  .card-head {{ display: flex; justify-content: space-between; align-items: start; margin-bottom: 12px; }}
  .note {{ margin: 4px 0 0; color: #64748b; font-size: 13px; }}
  .badge {{ padding: 4px 10px; border-radius: 999px; font-size: 13px; font-weight: 600; }}
  .strong {{ background: #dcfce7; color: #166534; }}
  .neutral {{ background: #fef3c7; color: #92400e; }}
  .weak {{ background: #fee2e2; color: #991b1b; }}
  .metrics {{ display: grid; grid-template-columns: repeat(3, 1fr); gap: 10px; margin-bottom: 12px; }}
  .metrics div {{ background: #f1f5f9; border-radius: 8px; padding: 8px 10px; }}
  .metrics span {{ display: block; font-size: 12px; color: #64748b; }}
  .lists {{ display: grid; grid-template-columns: 1fr 1fr; gap: 12px; font-size: 13px; }}
  .lists ul {{ margin: 6px 0 0; padding-left: 18px; }}
  footer {{ margin-top: 24px; color: #64748b; font-size: 12px; text-align: center; }}
</style>
</head>
<body>
  <div class="wrap">
    <h1>消费 ETF 每日决策日报（{report_date}）</h1>
    <div class="grid">{"".join(cards)}</div>
    <footer>免责声明：本页面仅为客观市场数据与技术指标整理，不构成任何投资建议。</footer>
  </div>
</body>
</html>"""
