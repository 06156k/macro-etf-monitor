"""全球宏观对冲 ETF 每日决策与小白成长看板生成器（Markdown + 交互式 HTML）。"""

from __future__ import annotations

import html
import json
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple


BAR_COLORS = ["#2563eb", "#7c3aed", "#ea580c", "#0d9488", "#d97706", "#059669"]

MACRO_LESSONS = [
    ("第 1 课：为什么叫“全天候宏观对冲”？", "经济只有四种主要状态：增长向上/向下 × 通胀向上/向下。股票（科技/消费）吃增长，黄金吃通胀与避险，国债吃经济放缓与降息，红利低波吃震荡防守。池子里 6 只资产互为跷跷板，永远有资产在走趋势。"),
    ("第 2 课：20 日均线（生命线）为什么关键？", "20 日均线代表过去 1 个月市场的平均持仓成本。连续 2 天站稳 20 日线，说明近期买入的人普遍赚钱、资金趋势向上；连续跌破则说明上方套牢盘重，此时降仓能避开大多数主跌浪。"),
    ("第 3 课：为什么要“连续 2 天确认”防假突破？", "价格刚穿过均线的第一天，常出现次日立刻跌回的“假突破”。多等 1 天确认，虽然少赚一点点鱼头，但能帮你少挨 70% 的反复打脸磨损。"),
    ("第 4 课：美联储降息预期，为什么同时利好黄金和纳指？", "降息意味着美元存款利息变低、借钱成本下降。黄金不生息，利率越低持有黄金的机会成本越低；科技股看重未来现金流，利率越低估值越容易抬升。"),
    ("第 5 课：什么是股债跷跷板（30年国债 ETF 的价值）？", "当经济数据偏弱、股市情绪恐慌时，大资金会撤出股票、涌入最安全的长期国债，推高国债价格。所以在股市全线走弱时，国债 ETF 往往逆势走强，成为你的避风港。"),
    ("第 6 课：红利低波为什么被称为“熊市收租婆”？", "红利低波精选高股息、低波动的成熟龙头（银行、电力、煤炭、高速等）。虽然牛市涨得不如 AI 快，但高分红提供了扎实的安全垫，震荡市非常抗跌。"),
    ("第 7 课：买美股 QDII（如 513100 纳指）一定要看什么？", "看【场内溢价率】！当大家疯狂抢买场内纳指 ETF 而基金公司外汇额度受限时，场内价格会远高于实际净值。溢价率超过 3%–5% 时追高，哪怕美股不跌，溢价回落也会让你亏钱。"),
    ("第 8 课：什么是“风险平价（波动率倒数加权）”？", "同样是上涨趋势，国债每天波动 0.5%，而 AI 可能每天波动 3%。如果各买一半，组合的涨跌几乎全被 AI 绑架。按波动率倒数分配权重，能让稳健资产和弹性资产对组合风险贡献更均衡。"),
    ("第 9 课：为什么设置“偏离 ≥ 10% 或周五再平衡”？", "小白最容易犯的错是每天盯着涨跌频繁买卖，结果赚的钱全交了手续费和滑点。只在仓位偏离超过阈值或固定每周五调整，能逼自己用“规则”代替“情绪”。"),
    ("第 10 课：RSI(6) > 80 代表什么？", "RSI 衡量短期涨跌速度。超过 80 说明短线涨得太急、获利盘很重，就像短跑冲刺喘不上气，随时可能回踩休息。此时即使趋势好，也不宜一次性追高，应等回踩或分批。"),
    ("第 11 课：成交量“放量上涨”和“放量下跌”有什么区别？", "量比 > 1.5 且上涨，说明有增量资金真金白银抢筹，趋势更可信；量比 > 1.5 且大跌，说明资金恐慌出逃，短期抛压未释放完，切忌盲目接飞刀。"),
    ("第 12 课：小白最快成长的秘诀是什么？", "坚持写“3 句话复盘日记”！每天把“最强板块 + 对应路透/财经新闻 + 自己的判断”记下来，1 个月后回头看，你会惊讶于自己对宏观因果的敏感度提升有多快。"),
]


def generate_reports(
    results: List[Dict[str, Any]],
    macro: Dict[str, Any],
    news_data: Optional[Dict[str, Any]] = None,
    report_dir: str | Path = "reports",
) -> Tuple[Path, Path]:
    out_dir = Path(report_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    report_date = results[0]["trade_date"] if results else datetime.now().strftime("%Y-%m-%d")

    md_path = out_dir / f"{report_date}.md"
    html_path = out_dir / f"{report_date}.html"

    news_data = news_data or {"headlines": [], "by_code": {}, "total_fetched": 0}
    md_path.write_text(_render_markdown(report_date, results, macro, news_data), encoding="utf-8")
    html_path.write_text(_render_html(report_date, results, macro, news_data), encoding="utf-8")
    return md_path, html_path


def _render_markdown(
    report_date: str,
    results: List[Dict[str, Any]],
    macro: Dict[str, Any],
    news_data: Dict[str, Any],
) -> str:
    lines = [
        f"# 全球宏观对冲 ETF 每日决策简报（{report_date}）",
        "",
        f"- **宏观风向**：{macro.get('regime', '')}（风险温度计：{macro.get('risk_temp', 50)}/100）",
        f"- **策略摘要**：{macro.get('summary', '')}",
        "",
        "| 代码 | 名称 | 角色 | 收盘价 | 日涨跌 | 20日动量 | 趋势评分 | **建议仓位** | 结论 |",
        "|---|---|---|---:|---:|---:|---:|---:|---|",
    ]
    for r in results:
        lines.append(
            f"| {r['code']} | {r['name']} | {r['role']} | {r['close']} | {r['pct_chg']:+.2f}% | "
            f"{r['mom_20']:+.1f}% | {r['score']} | **{r['target_weight']}%** | {r['stance']} |"
        )
    lines.append("")
    by_code = news_data.get("by_code", {})
    for r in results:
        lines.extend([
            f"## {r['name']}（{r['code']} · {r['role']}）— 建议仓位 {r['target_weight']}%（{r['score']}分）",
            f"- **人话逻辑**：{r['plain_logic']}",
            f"- 支撑位 / 压力位（近20日）：{r['support_20']} / {r['resistance_20']} | 20日年化波动率：{r['volatility_20']}%",
            f"- 积极信号：{'；'.join(r['signals'])}",
            f"- 风险提示：{'；'.join(r['risks'])}",
        ])
        matched_news = by_code.get(r["code"], [])
        if matched_news:
            lines.append("- **关联财经新闻**：")
            for n in matched_news:
                lines.append(f"  - [{n['source']}] [{n['title']}]({n['link']})")
        lines.append("")
    lines.append("> 免责声明：以上内容仅为客观市场数据、技术指标与公开财经资讯整理，不构成任何投资建议。")
    return "\n".join(lines)


def _build_svg_chart(recent30: List[Dict[str, Any]], width: int = 420, height: int = 115) -> str:
    if not recent30 or len(recent30) < 2:
        return '<div class="chart-empty">暂无走势数据</div>'

    closes = [float(p.get("close", 0.0)) for p in recent30]
    ma20s = [float(p.get("ma20", 0.0)) for p in recent30]
    valid_vals = [v for v in closes + ma20s if v > 0]
    if not valid_vals:
        return '<div class="chart-empty">暂无走势数据</div>'

    vmin, vmax = min(valid_vals), max(valid_vals)
    span = (vmax - vmin) or 1.0
    pad_x, pad_y = 12, 14
    plot_w = width - pad_x * 2
    plot_h = height - pad_y * 2
    n = len(recent30)

    def _xy(idx: int, val: float) -> Tuple[float, float]:
        x = pad_x + (plot_w * idx / (n - 1))
        y = pad_y + plot_h * (1.0 - (val - vmin) / span)
        return round(x, 1), round(y, 1)

    close_pts = " ".join(f"{x},{y}" for x, y in (_xy(i, v) for i, v in enumerate(closes)))
    ma_pts = " ".join(
        f"{x},{y}"
        for i, v in enumerate(ma20s)
        if v > 0
        for x, y in [_xy(i, v)]
    )
    last_x, last_y = _xy(n - 1, closes[-1])
    start_date = html.escape(str(recent30[0].get("date", "")))
    end_date = html.escape(str(recent30[-1].get("date", "")))

    return f"""
    <div class="chart-box">
      <div class="chart-legend">
        <span>近 {n} 交易日走势（{start_date} ~ {end_date}）</span>
        <span><i class="dot close-dot"></i>收盘价 <i class="dot ma-dot"></i>MA20生命线</span>
      </div>
      <svg viewBox="0 0 {width} {height}" class="trend-svg" role="img" aria-label="近30日走势图">
        <line x1="{pad_x}" y1="{pad_y}" x2="{width - pad_x}" y2="{pad_y}" class="grid-line" />
        <line x1="{pad_x}" y1="{height - pad_y}" x2="{width - pad_x}" y2="{height - pad_y}" class="grid-line" />
        <polyline fill="none" class="line-ma" points="{ma_pts}" />
        <polyline fill="none" class="line-close" points="{close_pts}" />
        <circle cx="{last_x}" cy="{last_y}" r="4" class="dot-end" />
        <text x="{width - pad_x}" y="{pad_y - 3}" text-anchor="end" class="axis-txt">高 {vmax:.3f}</text>
        <text x="{width - pad_x}" y="{height - 2}" text-anchor="end" class="axis-txt">低 {vmin:.3f}</text>
      </svg>
    </div>"""


def _render_html(
    report_date: str,
    results: List[Dict[str, Any]],
    macro: Dict[str, Any],
    news_data: Dict[str, Any],
) -> str:
    by_code = news_data.get("by_code", {})
    headlines = news_data.get("headlines", [])

    # 堆叠配置比例条
    bar_segments = []
    legend_items = []
    for i, r in enumerate(results):
        color = BAR_COLORS[i % len(BAR_COLORS)]
        w = r["target_weight"]
        if w > 0:
            label = f"{r['name']} {w}%" if w >= 12 else f"{w}%"
            bar_segments.append(
                f'<div class="bar-seg" style="width:{w}%;background:{color};" '
                f'title="{html.escape(r["name"])}({r["code"]}): 建议 {w}%">{html.escape(label)}</div>'
            )
        legend_items.append(
            f'<span class="leg-item"><i style="background:{color};"></i>'
            f'{html.escape(r["name"])} <strong>{w}%</strong></span>'
        )

    # 强弱总览与模拟仓位对比表
    sim_rows = []
    for i, r in enumerate(results):
        chg_cls = "up" if r["pct_chg"] >= 0 else "down"
        mom_cls = "up" if r["mom_20"] >= 0 else "down"
        sim_rows.append(f"""
        <tr>
          <td><strong>{html.escape(r['name'])}</strong> <small class="muted">{r['code']}</small><div class="muted xs">{html.escape(r['role'])}</div></td>
          <td class="{chg_cls}">{r['pct_chg']:+.2f}%</td>
          <td class="{mom_cls}">{r['mom_20']:+.1f}%</td>
          <td><strong>{r['score']}</strong></td>
          <td><strong class="target-w">{r['target_weight']}%</strong></td>
          <td><input type="number" min="0" max="100" step="1" class="sim-input" data-code="{r['code']}" data-target="{r['target_weight']}" value="0" /> %</td>
          <td class="diff-cell" id="diff-{r['code']}">--</td>
        </tr>""")

    # 6 只 ETF 详细卡片
    cards = []
    for idx, r in enumerate(results):
        badge_cls = "strong" if r["score"] >= 65 else ("neutral" if r["score"] >= 45 else "weak")
        chg_cls = "up" if r["pct_chg"] >= 0 else "down"
        qdii_badge = '<span class="qdii-tag">QDII · 买入前查溢价率</span>' if r.get("qdii") else ""
        sig_li = "".join(f"<li>{html.escape(s)}</li>" for s in r["signals"])
        risk_li = "".join(f"<li>{html.escape(s)}</li>" for s in r["risks"])
        svg_chart = _build_svg_chart(r.get("recent30", []))

        matched_news = by_code.get(r["code"], [])
        if matched_news:
            news_li = "".join(
                f'<li><span class="src-tag">{html.escape(n["source"])}</span> '
                f'<a href="{html.escape(n["link"])}" target="_blank" rel="noopener noreferrer">{html.escape(n["title"])}</a></li>'
                for n in matched_news
            )
            news_html = f'<div class="news-block"><h4>关联财经新闻（涨跌线索）</h4><ul>{news_li}</ul></div>'
        else:
            news_html = '<div class="news-block"><h4>关联财经新闻</h4><p class="muted xs">今日暂无直接关键词命中，可对照下方全球财经头条判断宏观风向。</p></div>'

        cards.append(f"""
        <section class="card" data-score="{r['score']}" data-weight="{r['target_weight']}" data-idx="{idx}">
          <div class="card-head">
            <div>
              <h3>{html.escape(r['name'])} <small>{r['code']}</small> <span class="role-tag">{html.escape(r['role'])}</span> {qdii_badge}</h3>
              <p class="note">{html.escape(r['note'])}</p>
            </div>
            <div class="head-right">
              <span class="badge {badge_cls}">{r['stance']} · {r['score']}分</span>
              <span class="weight-pill">建议仓位 {r['target_weight']}%</span>
            </div>
          </div>
          <div class="plain-box"><strong>小白人话逻辑：</strong>{html.escape(r['plain_logic'])}</div>
          <div class="metrics">
            <div><span>收盘价</span><strong>{r['close']}</strong></div>
            <div><span>日涨跌幅</span><strong class="{chg_cls}">{r['pct_chg']:+.2f}%</strong></div>
            <div><span>20日动量</span><strong>{r['mom_20']:+.1f}%</strong></div>
            <div><span>RSI(6) / 量比</span><strong>{r['rsi6']} / {r['vol_ratio']}</strong></div>
            <div><span>年化波动率</span><strong>{r['volatility_20']}%</strong></div>
            <div><span>20日支撑/压力</span><strong>{r['support_20']} ~ {r['resistance_20']}</strong></div>
          </div>
          {svg_chart}
          <div class="lists">
            <div><h4>积极信号</h4><ul>{sig_li}</ul></div>
            <div><h4>风险提示</h4><ul>{risk_li}</ul></div>
          </div>
          {news_html}
        </section>""")

    # 全球宏观财经头条（高信噪比精选）
    if headlines:
        hl_list = []
        for h in headlines[:8]:
            reason_txt = h.get("reason", "")
            reason_div = (
                f'<div class="muted xs" style="margin-top:2px;">💡 为什么值得看：{html.escape(reason_txt)}</div>'
                if reason_txt
                else ""
            )
            hl_list.append(
                f'<li style="margin-bottom:8px;"><span class="src-tag">{html.escape(h["source"])}</span> '
                f'<a href="{html.escape(h["link"])}" target="_blank" rel="noopener noreferrer"><strong>{html.escape(h["title"])}</strong></a>'
                f'<span class="muted xs"> {html.escape(h["pub_date"])}</span>{reason_div}</li>'
            )
        hl_items = "".join(hl_list)
    else:
        hl_items = '<li class="muted">今日暂无达到高重要性阈值的宏观大事件（宁缺毋滥，不塞噪音）。</li>'

    lessons_json = json.dumps(MACRO_LESSONS, ensure_ascii=False)
    risk_temp = macro.get("risk_temp", 50)
    rebalance_th = macro.get("rebalance_threshold", 10)
    day_idx = datetime.now().timetuple().tm_yday % len(MACRO_LESSONS)

    return f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="UTF-8" />
<meta name="viewport" content="width=device-width, initial-scale=1.0" />
<title>全球宏观对冲 ETF 每日决策与成长看板 - {report_date}</title>
<style>
  :root {{
    --bg: #f8fafc; --card: #ffffff; --sub: #f1f5f9; --text: #0f172a; --muted: #64748b;
    --border: #e2e8f0; --accent: #2563eb; --close: #2563eb; --ma: #f59e0b; --up: #dc2626; --down: #16a34a;
  }}
  body.dark {{
    --bg: #0f172a; --card: #1e293b; --sub: #334155; --text: #f8fafc; --muted: #94a3b8;
    --border: #334155; --accent: #60a5fa; --close: #60a5fa; --ma: #fbbf24; --up: #f87171; --down: #4ade80;
  }}
  * {{ box-sizing: border-box; }}
  body {{ font-family: -apple-system, BlinkMacSystemFont, "PingFang SC", "Helvetica Neue", sans-serif; background: var(--bg); color: var(--text); margin: 0; padding: 20px; transition: background .2s, color .2s; }}
  .wrap {{ max-width: 1180px; margin: 0 auto; }}
  .topbar {{ display: flex; flex-wrap: wrap; justify-content: space-between; align-items: center; gap: 12px; margin-bottom: 16px; }}
  .topbar h1 {{ margin: 0; font-size: 22px; }}
  .muted {{ color: var(--muted); }}
  .xs {{ font-size: 12px; }}
  .actions {{ display: flex; flex-wrap: wrap; gap: 8px; }}
  .btn {{ border: 1px solid var(--border); background: var(--card); color: var(--text); padding: 7px 13px; border-radius: 8px; cursor: pointer; font-size: 13px; }}
  .btn.primary {{ background: var(--accent); color: #fff; border-color: var(--accent); }}
  .btn:hover {{ opacity: .88; }}
  .panel {{ background: var(--card); border: 1px solid var(--border); border-radius: 14px; padding: 18px; margin-bottom: 16px; box-shadow: 0 2px 10px rgba(15,23,42,.05); }}
  .macro-grid {{ display: grid; grid-template-columns: 1.2fr 1.8fr; gap: 16px; align-items: center; }}
  @media (max-width: 820px) {{ .macro-grid {{ grid-template-columns: 1fr; }} }}
  .temp-track {{ height: 12px; border-radius: 999px; background: linear-gradient(90deg, #0ea5e9 0%, #eab308 50%, #ef4444 100%); position: relative; margin: 10px 0 6px; }}
  .temp-pin {{ position: absolute; top: -4px; width: 20px; height: 20px; border-radius: 50%; background: var(--card); border: 3px solid var(--text); transform: translateX(-50%); }}
  .temp-labels {{ display: flex; justify-content: space-between; font-size: 11px; color: var(--muted); }}
  .alloc-bar {{ display: flex; height: 34px; border-radius: 10px; overflow: hidden; margin: 10px 0; background: var(--sub); }}
  .bar-seg {{ display: flex; align-items: center; justify-content: center; color: #fff; font-size: 12px; font-weight: 600; white-space: nowrap; overflow: hidden; padding: 0 4px; }}
  .alloc-legend {{ display: flex; flex-wrap: wrap; gap: 12px; font-size: 13px; }}
  .leg-item i {{ display: inline-block; width: 10px; height: 10px; border-radius: 3px; margin-right: 5px; }}
  table {{ width: 100%; border-collapse: collapse; font-size: 13px; }}
  th, td {{ padding: 9px 8px; border-bottom: 1px solid var(--border); text-align: left; }}
  th {{ color: var(--muted); font-weight: 600; }}
  .sim-input {{ width: 58px; padding: 4px 6px; border: 1px solid var(--border); border-radius: 6px; background: var(--bg); color: var(--text); text-align: right; }}
  .diff-alert {{ color: #dc2626; font-weight: 700; }}
  .diff-ok {{ color: #16a34a; }}
  .grid {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(480px, 1fr)); gap: 16px; margin-bottom: 16px; }}
  @media (max-width: 560px) {{ .grid {{ grid-template-columns: 1fr; }} }}
  .card {{ background: var(--card); border: 1px solid var(--border); border-radius: 14px; padding: 18px; box-shadow: 0 2px 10px rgba(15,23,42,.05); }}
  .card-head {{ display: flex; justify-content: space-between; align-items: start; gap: 10px; margin-bottom: 10px; }}
  .card-head h3 {{ margin: 0; font-size: 16px; display: flex; flex-wrap: wrap; align-items: center; gap: 6px; }}
  .head-right {{ display: flex; flex-direction: column; align-items: flex-end; gap: 5px; }}
  .role-tag {{ font-size: 11px; padding: 2px 7px; border-radius: 6px; background: var(--sub); color: var(--muted); font-weight: 500; }}
  .qdii-tag {{ font-size: 11px; padding: 2px 7px; border-radius: 6px; background: #fef3c7; color: #92400e; font-weight: 600; }}
  .note {{ margin: 4px 0 0; color: var(--muted); font-size: 12px; }}
  .badge {{ padding: 4px 10px; border-radius: 999px; font-size: 12px; font-weight: 600; white-space: nowrap; }}
  .strong {{ background: #dcfce7; color: #166534; }}
  .neutral {{ background: #fef3c7; color: #92400e; }}
  .weak {{ background: #fee2e2; color: #991b1b; }}
  .weight-pill {{ font-size: 12px; font-weight: 700; color: var(--accent); }}
  .plain-box {{ background: var(--sub); border-left: 3px solid var(--accent); border-radius: 6px; padding: 9px 11px; font-size: 13px; line-height: 1.5; margin-bottom: 12px; }}
  .metrics {{ display: grid; grid-template-columns: repeat(3, 1fr); gap: 8px; margin-bottom: 12px; }}
  .metrics div {{ background: var(--sub); border-radius: 8px; padding: 7px 10px; }}
  .metrics span {{ display: block; font-size: 11px; color: var(--muted); }}
  .metrics strong {{ font-size: 13px; }}
  .up {{ color: var(--up); }}
  .down {{ color: var(--down); }}
  .chart-box {{ background: var(--sub); border-radius: 10px; padding: 10px 12px; margin-bottom: 12px; }}
  .chart-legend {{ display: flex; justify-content: space-between; font-size: 11px; color: var(--muted); margin-bottom: 4px; }}
  .dot {{ display: inline-block; width: 8px; height: 8px; border-radius: 50%; margin: 0 4px 0 8px; }}
  .close-dot {{ background: var(--close); }}
  .ma-dot {{ background: var(--ma); }}
  .trend-svg {{ width: 100%; height: 110px; display: block; }}
  .grid-line {{ stroke: var(--border); stroke-dasharray: 3 3; stroke-width: 1; }}
  .line-close {{ stroke: var(--close); stroke-width: 2; }}
  .line-ma {{ stroke: var(--ma); stroke-width: 1.5; stroke-dasharray: 4 2; }}
  .dot-end {{ fill: var(--close); }}
  .axis-txt {{ fill: var(--muted); font-size: 10px; }}
  .lists {{ display: grid; grid-template-columns: 1fr 1fr; gap: 10px; font-size: 12.5px; margin-bottom: 10px; }}
  .lists h4, .news-block h4 {{ margin: 0 0 5px; font-size: 12.5px; }}
  .lists ul, .news-block ul, .hl-list {{ margin: 0; padding-left: 18px; line-height: 1.55; }}
  .news-block {{ border-top: 1px dashed var(--border); padding-top: 10px; font-size: 12.5px; }}
  .src-tag {{ display: inline-block; font-size: 11px; padding: 1px 6px; border-radius: 4px; background: var(--sub); color: var(--accent); font-weight: 600; margin-right: 4px; }}
  a {{ color: var(--text); text-decoration: none; }}
  a:hover {{ color: var(--accent); text-decoration: underline; }}
  .coach-grid {{ display: grid; grid-template-columns: 1fr 1fr; gap: 16px; margin-bottom: 16px; }}
  @media (max-width: 820px) {{ .coach-grid {{ grid-template-columns: 1fr; }} }}
  textarea {{ width: 100%; min-height: 62px; padding: 8px 10px; border: 1px solid var(--border); border-radius: 8px; background: var(--bg); color: var(--text); font-family: inherit; font-size: 13px; margin: 4px 0 10px; resize: vertical; }}
  .cheat-grid {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(230px, 1fr)); gap: 10px; margin-top: 10px; }}
  .cheat-item {{ background: var(--sub); border-radius: 10px; padding: 12px; font-size: 12.5px; line-height: 1.5; }}
  footer {{ margin-top: 20px; color: var(--muted); font-size: 12px; text-align: center; }}
</style>
</head>
<body>
  <div class="wrap">
    <div class="topbar">
      <div>
        <h1>全球宏观对冲 ETF 每日决策与成长看板（{report_date}）</h1>
        <div class="muted xs">6大互相对冲资产 · 连续2日MA20防假突破 · 路透/财经新闻归因 · 小白成长教练</div>
      </div>
      <div class="actions">
        <button class="btn" id="sortWeightBtn">按建议仓位排序</button>
        <button class="btn" id="sortScoreBtn">按趋势评分排序</button>
        <button class="btn" id="themeBtn">深色/浅色切换</button>
      </div>
    </div>

    <!-- 1. 宏观风险温度计 + 建议配置条 -->
    <div class="panel macro-grid">
      <div>
        <div class="xs muted">宏观风险偏好温度计（进攻均分 {macro.get('offense_avg', 50)} vs 防守/避险 {macro.get('defense_avg', 50)}）</div>
        <h2 style="margin:6px 0 4px;font-size:19px;">{html.escape(str(macro.get('regime', '')))} · {risk_temp}°</h2>
        <div class="temp-track"><div class="temp-pin" style="left:{risk_temp}%;"></div></div>
        <div class="temp-labels"><span>0 极度防守避险</span><span>50 均衡震荡</span><span>100 积极进攻</span></div>
        <p class="xs muted" style="margin:8px 0 0;line-height:1.5;">{html.escape(str(macro.get('summary', '')))}</p>
      </div>
      <div>
        <div style="display:flex;justify-content:space-between;align-items:center;">
          <strong>次日建议动态配置比例（合计 100%）</strong>
          <span class="xs muted">纪律：偏离 ≥ {rebalance_th}% 或周五再平衡</span>
        </div>
        <div class="alloc-bar">{"".join(bar_segments)}</div>
        <div class="alloc-legend">{"".join(legend_items)}</div>
      </div>
    </div>

    <!-- 2. 模拟仓位对比器 -->
    <div class="panel">
      <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:8px;margin-bottom:10px;">
        <div>
          <strong>模拟仓位对比器（小白零成本练纪律）</strong>
          <span class="xs muted"> — 输入你当前的模拟/实际占比，自动提示是否达到 ≥{rebalance_th}% 调仓阈值</span>
        </div>
        <div class="xs muted">已输入合计：<strong id="simTotal">0%</strong></div>
      </div>
      <div style="overflow-x:auto;">
        <table>
          <thead>
            <tr><th>标的与角色</th><th>日涨跌</th><th>20日动量</th><th>趋势分</th><th>建议仓位</th><th>你当前仓位</th><th>调仓提示</th></tr>
          </thead>
          <tbody>{"".join(sim_rows)}</tbody>
        </table>
      </div>
    </div>

    <!-- 3. 6只ETF详情与走势卡片 -->
    <div class="grid" id="cardGrid">{"".join(cards)}</div>

    <!-- 4. 全球权威财经头条（Reuters等） -->
    <div class="panel">
      <h3 style="margin:0 0 10px;font-size:16px;">全球权威财经快讯（含 Reuters 路透社 & 中文宏观头条）</h3>
      <ul class="hl-list" style="font-size:13px;">{hl_items}</ul>
    </div>

    <!-- 5. 小白成长教练区：每日1分钟宏观小课堂 + 每日3问复盘日记 -->
    <div class="coach-grid">
      <div class="panel" style="margin-bottom:0;">
        <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:8px;">
          <h3 style="margin:0;font-size:16px;">每日 1 分钟「宏观小课堂」</h3>
          <button class="btn" id="nextLessonBtn">下一课 →</button>
        </div>
        <h4 id="lessonTitle" style="margin:6px 0;color:var(--accent);"></h4>
        <p id="lessonBody" style="font-size:13.5px;line-height:1.65;margin:0 0 12px;"></p>
        <div style="border-top:1px dashed var(--border);padding-top:10px;">
          <strong class="xs">小白宏观因果速查卡：</strong>
          <div class="cheat-grid">
            <div class="cheat-item"><strong>美联储降息/美元走弱</strong><br/>利好：黄金、纳指、国债</div>
            <div class="cheat-item"><strong>国内强刺激/促消费</strong><br/>利好：消费 ETF、人工智能</div>
            <div class="cheat-item"><strong>AI 算力突破/风险偏好上升</strong><br/>利好：纳指、人工智能</div>
            <div class="cheat-item"><strong>经济偏弱/地缘冲突/股灾</strong><br/>利好：30年国债、黄金、红利低波</div>
          </div>
        </div>
      </div>

      <div class="panel" style="margin-bottom:0;">
        <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:8px;">
          <h3 style="margin:0;font-size:16px;">每日 3 问「复盘决策日记」（{report_date}）</h3>
          <button class="btn primary" id="exportDiaryBtn">复制 Markdown 复盘</button>
        </div>
        <label class="xs muted">1. 今天最强/最弱的板块是谁？对应的路透/财经新闻逻辑是什么？</label>
        <textarea id="q1" placeholder="例：今天黄金和纳指走强，因为路透报道美联储释放鸽派降息信号..."></textarea>
        <label class="xs muted">2. 明天是否需要调仓？（遵循偏离≥{rebalance_th}%或周五再平衡纪律）</label>
        <textarea id="q2" placeholder="例：偏离不到10%，明天管住手不动，继续观察消费是否连续2天站稳MA20。"></textarea>
        <label class="xs muted">3. 如果我看错了，我的纠错/减仓信号是什么？</label>
        <textarea id="q3" placeholder="例：若连续2天跌破20日均线，就按纪律把仓位切回红利低波或30年国债。"></textarea>
        <div class="xs muted" id="saveStatus">输入后自动保存在本机浏览器中</div>
      </div>
    </div>

    <footer>免责声明：本系统仅为客观市场数据、技术指标与公开财经新闻整理，用于量化学习与宏观复盘，不构成任何投资建议。</footer>
  </div>

<script>
  const REPORT_DATE = "{report_date}";
  const REBALANCE_TH = {rebalance_th};
  const LESSONS = {lessons_json};
  let lessonIdx = {day_idx};

  // 1. 主题切换
  const themeBtn = document.getElementById('themeBtn');
  if (localStorage.getItem('macro_etf_theme') === 'dark') document.body.classList.add('dark');
  themeBtn.addEventListener('click', () => {{
    document.body.classList.toggle('dark');
    localStorage.setItem('macro_etf_theme', document.body.classList.contains('dark') ? 'dark' : 'light');
  }});

  // 2. 卡片排序
  const grid = document.getElementById('cardGrid');
  function sortCards(key) {{
    const items = Array.from(grid.children);
    items.sort((a, b) => Number(b.dataset[key]) - Number(a.dataset[key]));
    items.forEach(el => grid.appendChild(el));
  }}
  document.getElementById('sortWeightBtn').addEventListener('click', () => sortCards('weight'));
  document.getElementById('sortScoreBtn').addEventListener('click', () => sortCards('score'));

  // 3. 模拟仓位对比器
  const simInputs = Array.from(document.querySelectorAll('.sim-input'));
  const savedSim = JSON.parse(localStorage.getItem('macro_etf_sim_pos') || '{{}}');
  function updateSim() {{
    let total = 0;
    const toSave = {{}};
    simInputs.forEach(inp => {{
      const code = inp.dataset.code;
      const target = Number(inp.dataset.target);
      const cur = Math.max(0, Math.min(100, Number(inp.value) || 0));
      total += cur;
      toSave[code] = cur;
      const diff = target - cur;
      const cell = document.getElementById('diff-' + code);
      if (Math.abs(diff) >= REBALANCE_TH) {{
        cell.className = 'diff-cell diff-alert';
        cell.textContent = (diff > 0 ? `建议加仓 +${{diff}}%` : `建议减仓 ${{diff}}%`) + '（已达阈值）';
      }} else {{
        cell.className = 'diff-cell diff-ok';
        cell.textContent = `偏差 ${{diff >= 0 ? '+' : ''}}${{diff}}%（暂不动）`;
      }}
    }});
    document.getElementById('simTotal').textContent = total + '%';
    localStorage.setItem('macro_etf_sim_pos', JSON.stringify(toSave));
  }}
  simInputs.forEach(inp => {{
    if (savedSim[inp.dataset.code] !== undefined) inp.value = savedSim[inp.dataset.code];
    inp.addEventListener('input', updateSim);
  }});
  updateSim();

  // 4. 每日宏观小课堂
  function renderLesson() {{
    const [t, b] = LESSONS[lessonIdx % LESSONS.length];
    document.getElementById('lessonTitle').textContent = t;
    document.getElementById('lessonBody').textContent = b;
  }}
  document.getElementById('nextLessonBtn').addEventListener('click', () => {{
    lessonIdx = (lessonIdx + 1) % LESSONS.length;
    renderLesson();
  }});
  renderLesson();

  // 5. 每日3问复盘日记
  const diaryKey = 'macro_etf_diary_' + REPORT_DATE;
  const q1 = document.getElementById('q1'), q2 = document.getElementById('q2'), q3 = document.getElementById('q3');
  const savedDiary = JSON.parse(localStorage.getItem(diaryKey) || '{{}}');
  q1.value = savedDiary.q1 || ''; q2.value = savedDiary.q2 || ''; q3.value = savedDiary.q3 || '';
  function saveDiary() {{
    localStorage.setItem(diaryKey, JSON.stringify({{ q1: q1.value, q2: q2.value, q3: q3.value }}));
    document.getElementById('saveStatus').textContent = '已自动保存于 ' + new Date().toLocaleTimeString();
  }}
  [q1, q2, q3].forEach(el => el.addEventListener('input', saveDiary));
  document.getElementById('exportDiaryBtn').addEventListener('click', () => {{
    const md = `## 宏观ETF复盘日记 (${{REPORT_DATE}})\\n- **最强/最弱与新闻逻辑**：${{q1.value || '未填'}}\\n- **明日调仓决策**：${{q2.value || '未填'}}\\n- **纠错/风控线**：${{q3.value || '未填'}}\\n`;
    navigator.clipboard.writeText(md).then(() => {{
      document.getElementById('saveStatus').textContent = '已复制 Markdown 复盘到剪贴板！';
    }});
  }});
</script>
</body>
</html>"""
