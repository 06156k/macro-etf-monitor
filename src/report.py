"""全球宏观对冲 ETF 每日决策与小白成长看板生成器（炫酷动效 + 交互式浮窗版）。"""

from __future__ import annotations

import html
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple


BAR_COLORS = ["#2563eb", "#7c3aed", "#ea580c", "#0f766e", "#b45309", "#059669"]

MACRO_LESSONS = [
    ("第 1 课：为什么叫“全天候宏观对冲”？", "经济只有四种主要状态：增长向上/向下 × 通胀向上/向下。股票（科技/消费）吃增长，黄金吃通胀与避险，国债吃经济放缓与降息，红利低波吃震荡防守。池子里 6 只资产互为跷跷板，永远有资产在走趋势。"),
    ("第 2 课：20 日均线（生命线）为什么关键？", "20 日均线代表过去 1 个月市场的平均持仓成本。连续 2 天站稳 20 日线，说明近期买入的人普遍赚钱、资金趋势向上；连续跌破则说明上方套牢盘重，此时降仓能避开大多数主跌浪。"),
    ("第 3 课：为什么要“连续 2 天确认”防假突破？", "价格刚穿过均线的第一天，常出现次日立刻跌回的“假突破”。多等 1 天确认，虽然少赚一点点鱼头，但能帮你少挨 70% 的反复打脸磨损。"),
    ("第 4 课：美联储降息预期，为什么同时利好黄金和纳指？", "降息意味着美元存款利息变低、借钱成本下降。黄金不生息，利率越低持有黄金的机会成本越低；科技股看重未来现金流，利率越低估值越容易抬升。"),
    ("第 5 课：什么是股债跷跷板（30年国债 ETF 的价值）？", "当经济数据偏弱、股市情绪恐慌时，大资金会撤出股票、涌入最安全的长期国债，推高国债价格。所以在股市全线走弱时，国债 ETF 往往逆势走强，成为你的避风港。"),
    ("第 6 课：红利低波为什么被称为“熊市收租婆”？", "红利低波精选高股息、低波动的成熟龙头（银行、电力、煤炭、高速等）。虽然牛市涨得不如科技快，但高分红提供了扎实的安全垫，震荡市非常抗跌。"),
    ("第 7 课：买美股 QDII（如 513100 纳指）一定要看什么？", "看【场内溢价率】！当大家疯狂抢买场内纳指 ETF 而基金公司外汇额度受限时，场内价格会远高于实际净值。溢价率超过 3%–5% 时追高，哪怕美股不跌，溢价回落也会让你亏钱。"),
    ("第 8 课：什么是“风险平价（波动率倒数加权）”？", "同样是上涨趋势，国债每天波动 0.5%，而科技可能每天波动 3%。如果各买一半，组合的涨跌几乎全被科技绑架。按波动率倒数分配权重，能让稳健资产和弹性资产对组合风险贡献更均衡。"),
    ("第 9 课：为什么设置“偏离 ≥ 10% 或周五再平衡”？", "小白最容易犯的错是每天盯着涨跌频繁买卖，结果赚的钱全交了手续费和滑点。只在仓位偏离超过阈值或固定每周五调整，能逼自己用“规则”代替“情绪”。"),
    ("第 10 课：RSI(6) > 80 代表什么？", "RSI 衡量短期涨跌速度。超过 80 说明短线涨得太急、获利盘很重，就像短跑冲刺喘不上气，随时可能回踩休息。此时即使趋势好，也不宜一次性追高，应等回踩或分批。"),
    ("第 11 课：成交量“放量上涨”和“放量下跌”有什么区别？", "量比 > 1.5 且上涨，说明有增量资金真金白银抢筹，趋势更可信；量比 > 1.5 且大跌，说明资金恐慌出逃，短期抛压未释放完，切忌盲目接飞刀。"),
    ("第 12 课：小白最快成长的秘诀是什么？", "坚持写“3 句话复盘日记”！每天把“最强板块 + 对应路透/彭博新闻 + 自己的判断”记下来，1 个月后回头看，你会惊讶于自己对宏观因果的敏感度提升有多快。"),
]


def generate_reports(
    results: List[Dict[str, Any]],
    macro: Dict[str, Any],
    news_data: Optional[Dict[str, Any]] = None,
    alloc_history: Optional[List[Dict[str, Any]]] = None,
    ai_digest: Optional[Dict[str, Any]] = None,
    backtest_data: Optional[Dict[str, Any]] = None,
    report_dir: str | Path = "reports",
) -> Tuple[Path, Path]:
    out_dir = Path(report_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    report_date = results[0]["trade_date"] if results else datetime.now().strftime("%Y-%m-%d")

    md_path = out_dir / f"{report_date}.md"
    html_path = out_dir / f"{report_date}.html"
    latest_html = out_dir / "latest.html"

    news_data = news_data or {"headlines": [], "by_code": {}, "total_fetched": 0}
    alloc_history = alloc_history or []
    md_text = _render_markdown(report_date, results, macro, news_data, alloc_history, ai_digest, backtest_data)
    html_text = _render_html(report_date, results, macro, news_data, alloc_history, ai_digest, backtest_data)

    md_path.write_text(md_text, encoding="utf-8")
    html_path.write_text(html_text, encoding="utf-8")
    latest_html.write_text(html_text, encoding="utf-8")
    return md_path, html_path


def _render_markdown(
    report_date: str,
    results: List[Dict[str, Any]],
    macro: Dict[str, Any],
    news_data: Dict[str, Any],
    alloc_history: List[Dict[str, Any]],
    ai_digest: Optional[Dict[str, Any]] = None,
    backtest_data: Optional[Dict[str, Any]] = None,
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
    if backtest_data:
        lines.extend([
            "",
            f"## 过去 1 年真实历史回测（{backtest_data['start_date']} ~ {backtest_data['end_date']}，每周调仓，含 {backtest_data['cost_bps']}bps 磨损）",
            "",
            f"- **动态宏观对冲策略**：累计 `{backtest_data['strategy_return']:+.2f}%` | 年化 `{backtest_data['strategy_annual']:+.2f}%` | 最大回撤 `-{backtest_data['strategy_mdd']:.2f}%` | 夏普 `{backtest_data['strategy_sharpe']}`（共调仓 {backtest_data['rebalance_count']} 次）",
            f"- **6 只等权不动基准**：累计 `{backtest_data['bench_return']:+.2f}%` | 年化 `{backtest_data['bench_annual']:+.2f}%` | 最大回撤 `-{backtest_data['bench_mdd']:.2f}%` | 夏普 `{backtest_data['bench_sharpe']}`",
            f"- **超额收益**：`{backtest_data['excess_return']:+.2f}%`",
            "",
        ])
    if ai_digest and ai_digest.get("cards"):
        lines.extend(["", "## 今日 AI 宏观精读（免跳外链）", ""])
        if ai_digest.get("one_line_summary"):
            lines.append(f"> **主线一句话**：{ai_digest['one_line_summary']}")
            lines.append("")
        for c in ai_digest["cards"]:
            imp = " / ".join(f"{x.get('etf','')}:{x.get('direction','')}" for x in c.get("impacts", []))
            lines.extend([
                f"### {c.get('title','')}（{c.get('source_hint','')}）",
                f"- **发生了什么**：{c.get('what_happened','')}",
                f"- **传导逻辑**：{c.get('macro_logic','')}",
                f"- **影响板块**：{imp}",
                "",
            ])
    if alloc_history:
        lines.extend(["", "## 近 10 日建议配置比例对比趋势", ""])
        hdr = "| 日期 | 温度 | " + " | ".join(r["name"] for r in results) + " |"
        sep = "|---|---:|" + "|".join("---:" for _ in results) + "|"
        lines.extend([hdr, sep])
        for h in alloc_history:
            w_cells = " | ".join(f"{h['weights'].get(r['code'], 0)}%" for r in results)
            lines.append(f"| {h['date']} | {h['risk_temp']}° | {w_cells} |")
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


def _build_svg_chart(code: str, recent30: List[Dict[str, Any]], width: int = 440, height: int = 128) -> str:
    if not recent30 or len(recent30) < 2:
        return '<div class="chart-empty">暂无走势数据</div>'

    closes = [float(p.get("close", 0.0)) for p in recent30]
    ma20s = [float(p.get("ma20", 0.0)) for p in recent30]
    valid_vals = [v for v in closes + ma20s if v > 0]
    if not valid_vals:
        return '<div class="chart-empty">暂无走势数据</div>'

    vmin, vmax = min(valid_vals), max(valid_vals)
    span = (vmax - vmin) or 1.0
    pad_x, pad_y = 12, 20
    plot_w = width - pad_x * 2
    plot_h = height - pad_y * 2
    n = len(recent30)

    def _xy(idx: int, val: float) -> Tuple[float, float]:
        x = pad_x + (plot_w * idx / (n - 1))
        y = pad_y + plot_h * (1.0 - (val - vmin) / span)
        return round(x, 1), round(y, 1)

    pts_list = [_xy(i, v) for i, v in enumerate(closes)]
    close_pts = " ".join(f"{x},{y}" for x, y in pts_list)
    area_pts = f"{pad_x},{height - pad_y} {close_pts} {pts_list[-1][0]},{height - pad_y}"
    ma_pts = " ".join(f"{x},{y}" for i, v in enumerate(ma20s) if v > 0 for x, y in [_xy(i, v)])
    last_x, last_y = pts_list[-1]
    start_date = html.escape(str(recent30[0].get("date", "")))
    end_date = html.escape(str(recent30[-1].get("date", "")))

    chart_payload = [
        {"d": str(p.get("date", "")), "c": round(float(p.get("close", 0)), 4), "m": round(float(p.get("ma20", 0)), 4), "x": pts_list[i][0], "y": pts_list[i][1]}
        for i, p in enumerate(recent30)
    ]
    data_attr = html.escape(json.dumps(chart_payload, ensure_ascii=False))
    grad_id = f"grad-{code}"

    return f"""
    <div class="chart-box" data-chart='{data_attr}'>
      <div class="chart-legend">
        <span>近 {n} 日趋势（{start_date} ~ {end_date}）</span>
        <span><i class="dot close-dot"></i>收盘价 <i class="dot ma-dot"></i>MA20</span>
      </div>
      <div class="svg-wrap">
        <svg viewBox="0 0 {width} {height}" class="trend-svg" role="img" aria-label="近30日走势图">
          <defs>
            <linearGradient id="{grad_id}" x1="0" y1="0" x2="0" y2="1">
              <stop offset="0%" stop-color="var(--close)" stop-opacity="0.28" />
              <stop offset="100%" stop-color="var(--close)" stop-opacity="0.0" />
            </linearGradient>
          </defs>
          <line x1="{pad_x}" y1="{pad_y}" x2="{width - pad_x}" y2="{pad_y}" class="grid-line" />
          <line x1="{pad_x}" y1="{height - pad_y}" x2="{width - pad_x}" y2="{height - pad_y}" class="grid-line" />
          <polygon points="{area_pts}" fill="url(#{grad_id})" />
          <polyline fill="none" class="line-ma" points="{ma_pts}" />
          <polyline fill="none" class="line-close draw-line" points="{close_pts}" />
          <line x1="0" y1="{pad_y}" x2="0" y2="{height - pad_y}" class="crosshair" style="display:none;" />
          <circle cx="{last_x}" cy="{last_y}" r="4.5" class="dot-end pulse-dot" />
          <circle cx="0" cy="0" r="4.5" class="hover-dot" style="display:none;" />
          <text x="{width - pad_x}" y="13" text-anchor="end" class="axis-txt">高 {vmax:.3f}</text>
          <text x="{width - pad_x}" y="{height - 4}" text-anchor="end" class="axis-txt">低 {vmin:.3f}</text>
        </svg>
        <div class="svg-tooltip" style="display:none;"></div>
      </div>
    </div>"""


def _build_backtest_panel(bt: Optional[Dict[str, Any]]) -> str:
    """绘制 1 年真实历史回测 KPI 卡片 + 纯 SVG 双线净值对比图。"""
    if not bt or not bt.get("curve") or len(bt["curve"]) < 2:
        return ""

    curve = bt["curve"]
    width, height = 680, 185
    pad_x, pad_y = 14, 22
    plot_w = width - pad_x * 2
    plot_h = height - pad_y * 2
    vals = [p["s"] for p in curve] + [p["b"] for p in curve] + [0.0]
    vmin, vmax = min(vals), max(vals)
    span = (vmax - vmin) or 1.0
    n = len(curve)

    def _xy(idx: int, val: float) -> Tuple[float, float]:
        x = pad_x + (plot_w * idx / (n - 1))
        y = pad_y + plot_h * (1.0 - (val - vmin) / span)
        return round(x, 1), round(y, 1)

    s_pts = " ".join(f"{x},{y}" for x, y in (_xy(i, p["s"]) for i, p in enumerate(curve)))
    b_pts = " ".join(f"{x},{y}" for x, y in (_xy(i, p["b"]) for i, p in enumerate(curve)))
    zero_y = _xy(0, 0.0)[1]
    ex_cls = "up" if bt["excess_return"] >= 0 else "down"
    sr_cls = "up" if bt["strategy_return"] >= 0 else "down"

    return f"""
    <div class="panel">
      <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:6px;margin-bottom:10px;">
        <div>
          <strong style="font-size:16px;">🧪 过去 1 年真实历史回测验证（无未来函数）</strong>
          <div class="xs muted">{bt['start_date']} ~ {bt['end_date']} · 共 {bt['trading_days']} 交易日 · 实际调仓 {bt['rebalance_count']} 次 · 含 {bt['cost_bps']}bps 交易磨损</div>
        </div>
        <div class="xs muted"><i class="dot close-dot"></i>动态对冲策略 <i class="dot ma-dot"></i>6只等权不动</div>
      </div>
      <div class="bt-kpis">
        <div><span>策略累计收益</span><strong class="{sr_cls}">{bt['strategy_return']:+.2f}%</strong><small class="muted">等权 {bt['bench_return']:+.2f}%</small></div>
        <div><span>跑赢等权基准</span><strong class="{ex_cls}">{bt['excess_return']:+.2f}%</strong><small class="muted">年化 {bt['strategy_annual']:+.1f}%</small></div>
        <div><span>策略最大回撤</span><strong>-{bt['strategy_mdd']:.2f}%</strong><small class="muted">等权 -{bt['bench_mdd']:.2f}%</small></div>
        <div><span>夏普比率</span><strong>{bt['strategy_sharpe']}</strong><small class="muted">等权 {bt['bench_sharpe']}</small></div>
      </div>
      <div class="chart-box" style="margin-bottom:0;">
        <svg viewBox="0 0 {width} {height}" class="trend-svg" style="height:170px;" role="img" aria-label="1年回测收益曲线">
          <line x1="{pad_x}" y1="{zero_y}" x2="{width - pad_x}" y2="{zero_y}" class="grid-line" />
          <polyline fill="none" class="line-ma" points="{b_pts}" />
          <polyline fill="none" class="line-close" points="{s_pts}" />
          <text x="{width - pad_x}" y="14" text-anchor="end" class="axis-txt">最高 {vmax:+.1f}%</text>
          <text x="{width - pad_x}" y="{height - 4}" text-anchor="end" class="axis-txt">最低 {vmin:+.1f}%</text>
          <text x="{pad_x}" y="{zero_y - 4}" class="axis-txt">0% 基准线</text>
        </svg>
      </div>
    </div>"""


def _render_html(
    report_date: str,
    results: List[Dict[str, Any]],
    macro: Dict[str, Any],
    news_data: Dict[str, Any],
    alloc_history: List[Dict[str, Any]],
    ai_digest: Optional[Dict[str, Any]] = None,
    backtest_data: Optional[Dict[str, Any]] = None,
) -> str:
    by_code = news_data.get("by_code", {})
    headlines = news_data.get("headlines", [])

    bar_segments = []
    legend_items = []
    for i, r in enumerate(results):
        color = BAR_COLORS[i % len(BAR_COLORS)]
        w = r["target_weight"]
        if w > 0:
            label = f"{r['name']} {w}%" if w >= 18 else (f"{w}%" if w >= 5 else f"{w}")
            bar_segments.append(
                f'<div class="bar-seg" data-w="{w}" style="width:0%;background:{color};" '
                f'title="{html.escape(r["name"])}({r["code"]}): 建议 {w}%">{html.escape(label)}</div>'
            )
        legend_items.append(
            f'<span class="leg-item"><i style="background:{color};"></i>'
            f'{html.escape(r["name"])} <strong>{w}%</strong></span>'
        )

    sim_rows = []
    for r in results:
        chg_cls = "up" if r["pct_chg"] >= 0 else "down"
        mom_cls = "up" if r["mom_20"] >= 0 else "down"
        sim_rows.append(f"""
        <tr>
          <td><strong>{html.escape(r['name'])}</strong> <small class="muted">{r['code']}</small><div class="muted xs">{html.escape(r['role'])}</div></td>
          <td class="{chg_cls}">{r['pct_chg']:+.2f}%</td>
          <td class="{mom_cls}">{r['mom_20']:+.1f}%</td>
          <td><strong>{r['score']}</strong></td>
          <td><strong style="color:var(--accent);">{r['target_weight']}%</strong></td>
          <td><input type="number" min="0" max="100" step="1" class="sim-input" data-code="{r['code']}" data-target="{r['target_weight']}" value="0" /> %</td>
          <td class="diff-cell" id="diff-{r['code']}">--</td>
        </tr>""")

    cards = []
    for idx, r in enumerate(results):
        badge_cls = "strong" if r["score"] >= 65 else ("neutral" if r["score"] >= 45 else "weak")
        chg_cls = "up" if r["pct_chg"] >= 0 else "down"
        qdii_badge = '<span class="qdii-tag">QDII · 查溢价</span>' if r.get("qdii") else ""
        sig_li = "".join(f"<li>{html.escape(s)}</li>" for s in r["signals"])
        risk_li = "".join(f"<li>{html.escape(s)}</li>" for s in r["risks"])
        svg_chart = _build_svg_chart(r["code"], r.get("recent30", []))

        chk_pills = []
        for ck in r.get("checklist", []):
            st = ck.get("status", "pass")
            ico = "✅" if st == "pass" else ("⚠️" if st == "warn" else "❌")
            chk_pills.append(f'<span class="chk-pill chk-{st}">{ico} {html.escape(ck.get("text", ""))}</span>')
        checklist_html = f'<div class="chk-row">{"".join(chk_pills)}</div>' if chk_pills else ""

        matched_news = by_code.get(r["code"], [])
        if matched_news:
            news_li = "".join(
                f'<li><span class="src-tag">{html.escape(n["source"])}</span> '
                f'<a href="{html.escape(n["link"])}" target="_blank" rel="noopener noreferrer">{html.escape(n["title"])}</a></li>'
                for n in matched_news
            )
            news_html = f'<div class="news-block"><h4>关联权威财经线索</h4><ul>{news_li}</ul></div>'
        else:
            news_html = '<div class="news-block"><h4>关联财经线索</h4><p class="muted xs">今日暂无直接关键词命中，可对照下方国际宏观头条。</p></div>'

        cards.append(f"""
        <section class="card fade-up" style="--delay:{idx * 70}ms;" data-score="{r['score']}" data-weight="{r['target_weight']}" data-idx="{idx}">
          <div class="card-head" onclick="toggleMobileCard(this)">
            <div>
              <h3>{html.escape(r['name'])} <small>{r['code']}</small> <span class="role-tag">{html.escape(r['role'])}</span> {qdii_badge}</h3>
              <p class="note hide-mobile">{html.escape(r['note'])}</p>
              <div class="m-card-sub">
                <span class="{chg_cls}" style="font-weight:600;">{r['pct_chg']:+.2f}%</span> · 20日 {r['mom_20']:+.1f}% · {r['score']}分
              </div>
            </div>
            <div class="head-right">
              <span class="badge {badge_cls} hide-mobile">{r['stance']} · {r['score']}分</span>
              <div style="display:flex;align-items:center;gap:6px;">
                <span class="weight-pill">建议 {r['target_weight']}%</span>
                <button class="mini-btn detail-btn hide-mobile" data-code="{r['code']}">浮窗详情</button>
                <span class="m-chevron">▾</span>
              </div>
            </div>
          </div>
          <div class="card-body">
          <div class="plain-box"><strong>人话逻辑：</strong>{html.escape(r['plain_logic'])}</div>
          {checklist_html}
          <div class="metrics">
            <div><span>收盘价</span><strong>{r['close']}</strong></div>
            <div><span>日涨跌幅</span><strong class="{chg_cls}">{r['pct_chg']:+.2f}%</strong></div>
            <div><span>20日动量</span><strong>{r['mom_20']:+.1f}%</strong></div>
            <div><span>RSI(6) / 量比</span><strong>{r['rsi6']} / {r['vol_ratio']}</strong></div>
            <div><span>年化波动率</span><strong>{r['volatility_20']}%</strong></div>
            <div><span>20日区间</span><strong class="range-val">{r['support_20']:.2f}~{r['resistance_20']:.2f}</strong></div>
          </div>
          {svg_chart}
          <div class="lists">
            <div><h4>积极信号</h4><ul>{sig_li}</ul></div>
            <div><h4>风险提示</h4><ul>{risk_li}</ul></div>
          </div>
          {news_html}
          </div>
        </section>""")

    # AI 宏观精读卡（免跳外链，30秒看懂全球宏观大事与ETF传导逻辑）
    ai_digest_html = ""
    if ai_digest and ai_digest.get("cards"):
        one_line = html.escape(str(ai_digest.get("one_line_summary", "")))
        digest_cards = []
        for c in ai_digest["cards"]:
            pills = []
            for imp in c.get("impacts", []):
                d = str(imp.get("direction", "中性"))
                etf_n = html.escape(str(imp.get("etf", "")))
                cls = "imp-bull" if d == "利好" else ("imp-bear" if d == "利空" else "imp-neu")
                ico = "🟢" if d == "利好" else ("🔴" if d == "利空" else "🟡")
                pills.append(f'<span class="imp-pill {cls}">{ico} {d} {etf_n}</span>')
            watch_txt = str(c.get("watch_point", "")).strip()
            watch_html = (
                f'<div class="digest-watch"><strong>🎯 接下来盯什么：</strong>{html.escape(watch_txt)}</div>'
                if watch_txt
                else ""
            )
            digest_cards.append(f"""
            <article class="digest-card">
              <div class="digest-head">
                <h4>{html.escape(str(c.get('title', '')))}</h4>
                <span class="src-tag">{html.escape(str(c.get('source_hint', '宏观')))}</span>
              </div>
              <p class="digest-fact">{html.escape(str(c.get('what_happened', '')))}</p>
              <div class="digest-logic"><strong>🔗 传导逻辑：</strong>{html.escape(str(c.get('macro_logic', '')))}</div>
              {watch_html}
              <div class="imp-row">{"".join(pills)}</div>
            </article>""")
        debate_html = ""
        debate = ai_digest.get("bull_bear_debate") or {}
        if debate.get("bull_points") or debate.get("bear_points"):
            b_li = "".join(f"<li>{html.escape(str(x))}</li>" for x in debate.get("bull_points", []))
            s_li = "".join(f"<li>{html.escape(str(x))}</li>" for x in debate.get("bear_points", []))
            verdict = html.escape(str(debate.get("risk_verdict", "")))
            debate_html = f"""
      <div class="debate-grid">
        <div class="debate-col bull-col"><h5>🟢 看多研究员（最强催化）</h5><ul>{b_li}</ul></div>
        <div class="debate-col bear-col"><h5>🔴 看空研究员（泼冷水排雷）</h5><ul>{s_li}</ul></div>
      </div>
      {f'<div class="verdict-box"><strong>⚖️ 风控经理裁决：</strong>{verdict}</div>' if verdict else ''}"""

        ai_digest_html = f"""
    <div class="panel">
      <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:6px;margin-bottom:10px;">
        <h3 style="margin:0;font-size:16px;">🧠 今日深度宏观精读（免跳外链 · 完整研报版）</h3>
        <span class="xs muted">DeepSeek 深度提炼 · 路透 / 彭博 / 国内政策</span>
      </div>
      {f'<div class="plain-box" style="margin-bottom:12px;line-height:1.7;"><strong>🌐 今日全景总评：</strong>{one_line}</div>' if one_line else ''}
      {debate_html}
      <div class="digest-grid">{"".join(digest_cards)}</div>
    </div>"""

    if headlines:
        hl_list = []
        for h in headlines[:8]:
            reason_txt = h.get("reason", "")
            reason_div = (
                f'<div class="muted xs" style="margin-top:3px;">💡 为什么值得看：{html.escape(reason_txt)}</div>'
                if reason_txt
                else ""
            )
            hl_list.append(
                f'<li class="hl-item"><span class="src-tag">{html.escape(h["source"])}</span> '
                f'<a href="{html.escape(h["link"])}" target="_blank" rel="noopener noreferrer"><strong>{html.escape(h["title"])}</strong></a>'
                f'<span class="muted xs"> {html.escape(h["pub_date"])}</span>{reason_div}</li>'
            )
        hl_items = "".join(hl_list)
    else:
        hl_items = '<li class="muted">今日暂无达到高重要性阈值的宏观大事件（宁缺毋滥）。</li>'

    # 近 10 日建议配置比例对比趋势模块
    trend_panel_html = ""
    if alloc_history:
        hist_rows = []
        for h in alloc_history:
            segs = []
            for i, r in enumerate(results):
                w = h["weights"].get(r["code"], 0)
                if w > 0:
                    c = BAR_COLORS[i % len(BAR_COLORS)]
                    lbl = f"{w}%" if w >= 5 else f"{w}"
                    segs.append(
                        f'<div class="hist-seg" style="width:{w}%;background:{c};" '
                        f'title="{h["date"]} {html.escape(r["name"])}: {w}%">{lbl}</div>'
                    )
            is_today = ' style="font-weight:700;color:var(--accent);"' if h["date"] == report_date else ""
            hist_rows.append(
                f'<div class="hist-row">'
                f'<span class="hist-date"{is_today}>{h["date"][5:]}</span>'
                f'<span class="hist-temp">{h["risk_temp"]}°</span>'
                f'<div class="hist-bar">{"".join(segs)}</div>'
                f'</div>'
            )

        # 今日 vs 昨日 vs 5日前 变动对比
        prev_day = alloc_history[-2] if len(alloc_history) >= 2 else alloc_history[-1]
        prev_5d = alloc_history[-6] if len(alloc_history) >= 6 else alloc_history[0]
        delta_rows = []
        for i, r in enumerate(results):
            c = BAR_COLORS[i % len(BAR_COLORS)]
            cur_w = r["target_weight"]
            d1 = cur_w - prev_day["weights"].get(r["code"], 0)
            d5 = cur_w - prev_5d["weights"].get(r["code"], 0)
            c1 = "up" if d1 > 0 else ("down" if d1 < 0 else "muted")
            c5 = "up" if d5 > 0 else ("down" if d5 < 0 else "muted")
            delta_rows.append(
                f'<tr>'
                f'<td><i style="display:inline-block;width:9px;height:9px;border-radius:2px;background:{c};margin-right:6px;"></i><strong>{html.escape(r["name"])}</strong></td>'
                f'<td><strong>{cur_w}%</strong></td>'
                f'<td class="{c1}">{d1:+d}%</td>'
                f'<td class="{c5}">{d5:+d}%</td>'
                f'</tr>'
            )

        # 完整 10 日数字明细表（可一键展开查看全部精确数值）
        full_hdr = "<th>日期</th><th>温度</th>" + "".join(f"<th>{html.escape(r['name'])}</th>" for r in results)
        full_rows = []
        for h in alloc_history:
            cells = "".join(f"<td>{h['weights'].get(r['code'], 0)}%</td>" for r in results)
            full_rows.append(f"<tr><td>{h['date'][5:]}</td><td>{h['risk_temp']}°</td>{cells}</tr>")

        trend_panel_html = f"""
    <!-- 1.5 近 10 日建议配置比例对比趋势 -->
    <div class="panel">
      <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:8px;margin-bottom:12px;">
        <div>
          <strong style="font-size:16px;">📊 近 {len(alloc_history)} 个交易日建议配置比例演变趋势</strong>
          <span class="xs muted"> — 直观观察资金风向如何从弱势板块流向强势板块</span>
        </div>
        <div style="display:flex;align-items:center;gap:10px;flex-wrap:wrap;">
          <div class="alloc-legend">{"".join(legend_items)}</div>
          <button class="mini-btn" id="toggleHistTableBtn">展开10日数字表</button>
        </div>
      </div>
      <div class="trend-grid">
        <div class="hist-chart">{"".join(hist_rows)}</div>
        <div style="overflow-x:auto;">
          <table class="delta-table">
            <thead><tr><th>标的</th><th>今日</th><th>较昨日</th><th>较5日前</th></tr></thead>
            <tbody>{"".join(delta_rows)}</tbody>
          </table>
        </div>
      </div>
      <div id="fullHistTableWrap" style="display:none;margin-top:14px;overflow-x:auto;border-top:1px dashed var(--border);padding-top:12px;">
        <table class="delta-table">
          <thead><tr>{full_hdr}</tr></thead>
          <tbody>{"".join(full_rows)}</tbody>
        </table>
      </div>
    </div>"""

    backtest_panel_html = _build_backtest_panel(backtest_data)

    detail_map = {
        r["code"]: {
            "name": r["name"],
            "code": r["code"],
            "role": r["role"],
            "score": r["score"],
            "stance": r["stance"],
            "target_weight": r["target_weight"],
            "plain_logic": r["plain_logic"],
            "support_20": r["support_20"],
            "resistance_20": r["resistance_20"],
            "ma5": r["ma5"],
            "ma20": r["ma20"],
            "signals": r["signals"],
            "risks": r["risks"],
            "news": by_code.get(r["code"], []),
        }
        for r in results
    }
    detail_json = json.dumps(detail_map, ensure_ascii=False)
    lessons_json = json.dumps(MACRO_LESSONS, ensure_ascii=False)
    risk_temp = macro.get("risk_temp", 50)
    rebalance_th = macro.get("rebalance_threshold", 10)
    now_bj = datetime.now(timezone(timedelta(hours=8)))
    updated_at = now_bj.strftime("%m-%d %H:%M")
    day_idx = now_bj.timetuple().tm_yday % len(MACRO_LESSONS)

    return f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="UTF-8" />
<meta name="viewport" content="width=device-width, initial-scale=1.0, viewport-fit=cover" />
<meta name="apple-mobile-web-app-capable" content="yes" />
<meta name="apple-mobile-web-app-status-bar-style" content="black-translucent" />
<meta name="apple-mobile-web-app-title" content="宏观ETF" />
<title>全球宏观对冲 ETF 决策与成长看板 - {report_date}</title>
<style>
  :root {{
    --bg: #070b14; --card: rgba(17, 25, 43, 0.78); --card-solid: #11192b; --sub: rgba(30, 41, 59, 0.65);
    --text: #f1f5f9; --muted: #94a3b8; --border: rgba(148, 163, 184, 0.16);
    --accent: #38bdf8; --accent2: #818cf8; --close: #38bdf8; --ma: #fbbf24;
    --up: #fb7185; --down: #34d399; --glow: rgba(56, 189, 248, 0.22);
  }}
  body.light {{
    --bg: #f1f5f9; --card: rgba(255, 255, 255, 0.88); --card-solid: #ffffff; --sub: rgba(241, 245, 249, 0.9);
    --text: #0f172a; --muted: #64748b; --border: rgba(15, 23, 42, 0.1);
    --accent: #2563eb; --accent2: #7c3aed; --close: #2563eb; --ma: #d97706;
    --up: #dc2626; --down: #16a34a; --glow: rgba(37, 99, 235, 0.16);
  }}
  * {{ box-sizing: border-box; }}
  body {{
    font-family: -apple-system, BlinkMacSystemFont, "SF Pro Display", "PingFang SC", sans-serif;
    background: var(--bg); color: var(--text); margin: 0; padding: 20px 20px 96px;
    transition: background .3s ease, color .3s ease; overflow-x: hidden;
  }}
  /* 动态极光微光背景 */
  .aura {{
    position: fixed; inset: 0; pointer-events: none; z-index: -1; overflow: hidden;
  }}
  .aura::before, .aura::after {{
    content: ""; position: absolute; width: 520px; height: 520px; border-radius: 50%;
    filter: blur(110px); opacity: 0.22; animation: floatAura 14s ease-in-out infinite alternate;
  }}
  .aura::before {{ background: #3b82f6; top: -120px; left: -80px; }}
  .aura::after {{ background: #8b5cf6; bottom: -140px; right: -80px; animation-delay: -7s; }}
  body.light .aura::before, body.light .aura::after {{ opacity: 0.12; }}
  @keyframes floatAura {{
    0% {{ transform: translate(0, 0) scale(1); }}
    100% {{ transform: translate(60px, 40px) scale(1.15); }}
  }}
  .wrap {{ max-width: 1200px; margin: 0 auto; }}
  .topbar {{
    position: sticky; top: 12px; z-index: 30;
    display: flex; flex-wrap: wrap; justify-content: space-between; align-items: center; gap: 12px;
    padding: 14px 18px; margin-bottom: 18px; border-radius: 16px;
    background: var(--card); border: 1px solid var(--border);
    backdrop-filter: blur(18px); -webkit-backdrop-filter: blur(18px);
    box-shadow: 0 8px 30px rgba(0,0,0,.18);
  }}
  .topbar h1 {{
    margin: 0; font-size: 20px; display: flex; align-items: baseline; gap: 8px; flex-wrap: wrap;
    background: linear-gradient(90deg, var(--accent), var(--accent2));
    -webkit-background-clip: text; -webkit-text-fill-color: transparent;
  }}
  .upd-tag {{
    font-size: 11px; font-weight: 500; -webkit-text-fill-color: var(--muted);
    color: var(--muted); background: var(--sub); padding: 2px 7px; border-radius: 999px;
  }}
  .muted {{ color: var(--muted); }}
  .xs {{ font-size: 12px; }}
  .actions {{ display: flex; flex-wrap: wrap; gap: 8px; }}
  .btn {{
    border: 1px solid var(--border); background: var(--sub); color: var(--text);
    padding: 7px 13px; border-radius: 10px; cursor: pointer; font-size: 12.5px; font-weight: 500;
    transition: transform .18s ease, box-shadow .18s ease, border-color .18s ease;
  }}
  .btn:hover {{ transform: translateY(-1px); border-color: var(--accent); box-shadow: 0 4px 14px var(--glow); }}
  .btn.primary {{ background: linear-gradient(135deg, var(--accent), var(--accent2)); color: #fff; border: none; }}
  .mini-btn {{
    border: 1px solid var(--border); background: var(--sub); color: var(--accent);
    padding: 3px 8px; border-radius: 7px; cursor: pointer; font-size: 11px; font-weight: 600;
    transition: all .18s ease;
  }}
  .mini-btn:hover {{ background: var(--accent); color: #fff; }}
  .panel {{
    background: var(--card); border: 1px solid var(--border); border-radius: 16px; padding: 18px 20px;
    margin-bottom: 18px; backdrop-filter: blur(16px); -webkit-backdrop-filter: blur(16px);
    box-shadow: 0 8px 28px rgba(0,0,0,.14);
  }}
  .macro-grid {{ display: grid; grid-template-columns: 1.15fr 1.85fr; gap: 20px; align-items: center; }}
  .macro-grid > div, .trend-grid > div, .card-head > div, .lists > div, .metrics div {{ min-width: 0; }}
  @media (max-width: 820px) {{ .macro-grid {{ grid-template-columns: 1fr; }} }}
  .temp-track {{ height: 12px; border-radius: 999px; background: linear-gradient(90deg, #0ea5e9 0%, #eab308 50%, #f43f5e 100%); position: relative; margin: 12px 0 6px; }}
  .temp-pin {{
    position: absolute; top: -5px; width: 22px; height: 22px; border-radius: 50%;
    background: #fff; border: 3px solid var(--accent); transform: translateX(-50%);
    box-shadow: 0 0 14px var(--accent); transition: left 1.1s cubic-bezier(.22,1,.36,1);
  }}
  .temp-labels {{ display: flex; justify-content: space-between; font-size: 11px; color: var(--muted); }}
  .alloc-bar {{ display: flex; height: 36px; border-radius: 11px; overflow: hidden; margin: 10px 0; background: var(--sub); }}
  .bar-seg {{
    display: flex; align-items: center; justify-content: center; color: #fff; font-size: 12px; font-weight: 600;
    white-space: nowrap; overflow: hidden; padding: 0 4px;
    transition: width 1s cubic-bezier(.22,1,.36,1), filter .2s;
  }}
  .bar-seg:hover {{ filter: brightness(1.16); }}
  .alloc-legend {{ display: flex; flex-wrap: wrap; gap: 12px; font-size: 13px; }}
  .leg-item i {{ display: inline-block; width: 10px; height: 10px; border-radius: 3px; margin-right: 5px; }}
  .trend-grid {{ display: grid; grid-template-columns: 1.35fr 1fr; gap: 20px; align-items: center; }}
  @media (max-width: 900px) {{ .trend-grid {{ grid-template-columns: 1fr; }} }}
  .delta-table th, .delta-table td {{ white-space: nowrap; padding: 8px 6px; font-size: 12.5px; }}
  .hist-chart {{ display: flex; flex-direction: column; gap: 7px; }}
  .hist-row {{ display: flex; align-items: center; gap: 8px; font-size: 12px; }}
  .hist-date {{ width: 46px; color: var(--muted); flex-shrink: 0; font-variant-numeric: tabular-nums; }}
  .hist-temp {{ width: 36px; color: var(--muted); flex-shrink: 0; text-align: right; font-size: 11px; }}
  .hist-bar {{ flex: 1; min-width: 0; display: flex; height: 22px; border-radius: 6px; overflow: hidden; background: var(--sub); }}
  .hist-seg {{ display: flex; align-items: center; justify-content: center; color: #fff; font-size: 10.5px; font-weight: 700; letter-spacing: -0.3px; overflow: hidden; white-space: nowrap; transition: filter .18s; }}
  .hist-seg:hover {{ filter: brightness(1.18); }}
  .grid {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(440px, 1fr)); gap: 18px; margin-bottom: 18px; }}
  @media (max-width: 560px) {{ .grid {{ grid-template-columns: 1fr; }} }}
  .card {{
    background: var(--card); border: 1px solid var(--border); border-radius: 16px; padding: 18px; min-width: 0;
    backdrop-filter: blur(14px); -webkit-backdrop-filter: blur(14px);
    box-shadow: 0 6px 24px rgba(0,0,0,.14);
    transition: transform .25s ease, border-color .25s ease, box-shadow .25s ease;
  }}
  .card:hover {{ transform: translateY(-4px); border-color: var(--accent); box-shadow: 0 14px 36px var(--glow); }}
  .fade-up {{ opacity: 0; transform: translateY(18px); animation: fadeUp .55s cubic-bezier(.22,1,.36,1) forwards; animation-delay: var(--delay, 0ms); }}
  @keyframes fadeUp {{ to {{ opacity: 1; transform: translateY(0); }} }}
  .card-head {{ display: flex; justify-content: space-between; align-items: start; gap: 10px; margin-bottom: 10px; }}
  .card-head h3 {{ margin: 0; font-size: 16px; display: flex; flex-wrap: wrap; align-items: center; gap: 6px; }}
  .head-right {{ display: flex; flex-direction: column; align-items: flex-end; gap: 6px; }}
  .role-tag {{ font-size: 11px; padding: 2px 7px; border-radius: 6px; background: var(--sub); color: var(--muted); font-weight: 500; }}
  .qdii-tag {{ font-size: 11px; padding: 2px 7px; border-radius: 6px; background: rgba(245,158,11,.2); color: #fbbf24; font-weight: 600; }}
  body.light .qdii-tag {{ color: #92400e; }}
  .note {{ margin: 4px 0 0; color: var(--muted); font-size: 12px; }}
  .badge {{ padding: 4px 10px; border-radius: 999px; font-size: 12px; font-weight: 600; white-space: nowrap; }}
  .strong {{ background: rgba(16,185,129,.2); color: #34d399; }}
  .neutral {{ background: rgba(245,158,11,.2); color: #fbbf24; }}
  .weak {{ background: rgba(244,63,94,.2); color: #fb7185; }}
  body.light .strong {{ color: #166534; }}
  body.light .neutral {{ color: #92400e; }}
  body.light .weak {{ color: #991b1b; }}
  .weight-pill {{ font-size: 12.5px; font-weight: 700; color: var(--accent); }}
  .plain-box {{ background: var(--sub); border-left: 3px solid var(--accent); border-radius: 8px; padding: 9px 12px; font-size: 13px; line-height: 1.55; margin-bottom: 12px; }}
  .metrics {{ display: grid; grid-template-columns: repeat(3, 1fr); gap: 8px; margin-bottom: 12px; }}
  @media (max-width: 480px) {{ .metrics {{ grid-template-columns: repeat(2, 1fr); }} }}
  .metrics div {{ background: var(--sub); border-radius: 9px; padding: 8px 10px; }}
  .metrics span {{ display: block; font-size: 11px; color: var(--muted); }}
  .metrics strong {{ font-size: 13px; overflow-wrap: anywhere; }}
  .range-val {{ font-size: 12px !important; white-space: nowrap; }}
  .up {{ color: var(--up); }}
  .down {{ color: var(--down); }}
  .chart-box {{ background: var(--sub); border-radius: 12px; padding: 10px 12px; margin-bottom: 12px; position: relative; }}
  .chart-legend {{ display: flex; justify-content: space-between; font-size: 11px; color: var(--muted); margin-bottom: 4px; }}
  .dot {{ display: inline-block; width: 8px; height: 8px; border-radius: 50%; margin: 0 4px 0 8px; }}
  .close-dot {{ background: var(--close); }}
  .ma-dot {{ background: var(--ma); }}
  .svg-wrap {{ position: relative; }}
  .trend-svg {{ width: 100%; height: 120px; display: block; cursor: crosshair; }}
  .grid-line {{ stroke: var(--border); stroke-dasharray: 3 3; stroke-width: 1; }}
  .line-close {{ stroke: var(--close); stroke-width: 2.2; }}
  .line-ma {{ stroke: var(--ma); stroke-width: 1.5; stroke-dasharray: 4 3; }}
  .draw-line {{ stroke-dasharray: 1200; stroke-dashoffset: 1200; animation: drawLine 1.4s ease forwards; }}
  @keyframes drawLine {{ to {{ stroke-dashoffset: 0; }} }}
  .crosshair {{ stroke: var(--accent); stroke-width: 1; stroke-dasharray: 3 3; opacity: .75; }}
  .dot-end, .hover-dot {{ fill: var(--close); stroke: #fff; stroke-width: 1.5; }}
  .pulse-dot {{ animation: pulse 2s infinite; }}
  @keyframes pulse {{ 0%,100% {{ opacity: 1; }} 50% {{ opacity: .45; }} }}
  .axis-txt {{ fill: var(--muted); font-size: 10px; }}
  .svg-tooltip {{
    position: absolute; top: 6px; left: 8px; pointer-events: none; z-index: 10;
    background: var(--card-solid); border: 1px solid var(--accent); border-radius: 8px;
    padding: 5px 9px; font-size: 11.5px; line-height: 1.4;
    box-shadow: 0 6px 18px rgba(0,0,0,.28); white-space: nowrap;
  }}
  .lists {{ display: grid; grid-template-columns: 1fr 1fr; gap: 10px; font-size: 12.5px; margin-bottom: 10px; }}
  .lists h4, .news-block h4 {{ margin: 0 0 5px; font-size: 12.5px; }}
  .lists ul, .news-block ul, .hl-list {{ margin: 0; padding-left: 18px; line-height: 1.55; }}
  .news-block {{ border-top: 1px dashed var(--border); padding-top: 10px; font-size: 12.5px; }}
  .hl-item {{ margin-bottom: 10px; }}
  .src-tag {{ display: inline-block; font-size: 11px; padding: 1px 6px; border-radius: 5px; background: rgba(56,189,248,.16); color: var(--accent); font-weight: 600; margin-right: 4px; }}
  .digest-grid {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(300px, 1fr)); gap: 12px; }}
  .digest-card {{ background: var(--sub); border: 1px solid var(--border); border-radius: 12px; padding: 14px; display: flex; flex-direction: column; gap: 8px; }}
  .digest-head {{ display: flex; justify-content: space-between; align-items: start; gap: 8px; }}
  .digest-head h4 {{ margin: 0; font-size: 14.5px; line-height: 1.35; }}
  .digest-fact {{ margin: 0; font-size: 13px; line-height: 1.6; color: var(--text); }}
  .digest-logic {{ font-size: 12.5px; line-height: 1.6; color: var(--muted); background: var(--card); padding: 8px 10px; border-radius: 8px; border-left: 3px solid var(--accent2); }}
  .digest-watch {{ font-size: 12.5px; line-height: 1.55; color: var(--text); background: rgba(56,189,248,.1); padding: 7px 10px; border-radius: 8px; border-left: 3px solid var(--accent); }}
  .debate-grid {{ display: grid; grid-template-columns: 1fr 1fr; gap: 10px; margin-bottom: 10px; }}
  @media (max-width: 680px) {{ .debate-grid {{ grid-template-columns: 1fr; }} }}
  .debate-col {{ border-radius: 10px; padding: 11px 13px; font-size: 12.5px; line-height: 1.55; }}
  .debate-col h5 {{ margin: 0 0 6px; font-size: 13px; }}
  .debate-col ul {{ margin: 0; padding-left: 16px; }}
  .bull-col {{ background: rgba(16,185,129,.12); border: 1px solid rgba(16,185,129,.28); }}
  .bear-col {{ background: rgba(244,63,94,.12); border: 1px solid rgba(244,63,94,.28); }}
  .verdict-box {{ background: var(--sub); border-left: 3px solid var(--ma); border-radius: 8px; padding: 9px 12px; font-size: 12.5px; line-height: 1.55; margin-bottom: 12px; }}
  .chk-row {{ display: flex; flex-wrap: wrap; gap: 6px; margin-bottom: 10px; }}
  .chk-pill {{ font-size: 11px; padding: 3px 8px; border-radius: 6px; font-weight: 600; }}
  .chk-pass {{ background: rgba(16,185,129,.15); color: #34d399; }}
  .chk-warn {{ background: rgba(245,158,11,.16); color: #fbbf24; }}
  .chk-fail {{ background: rgba(244,63,94,.16); color: #fb7185; }}
  body.light .chk-pass {{ color: #166534; }}
  body.light .chk-warn {{ color: #92400e; }}
  body.light .chk-fail {{ color: #991b1b; }}
  .bt-kpis {{ display: grid; grid-template-columns: repeat(4, 1fr); gap: 8px; margin-bottom: 12px; }}
  @media (max-width: 640px) {{ .bt-kpis {{ grid-template-columns: repeat(2, 1fr); }} }}
  .bt-kpis div {{ background: var(--sub); border-radius: 10px; padding: 9px 11px; }}
  .bt-kpis span {{ display: block; font-size: 11px; color: var(--muted); }}
  .bt-kpis strong {{ display: block; font-size: 16px; margin: 2px 0; }}
  .bt-kpis small {{ font-size: 11px; }}
  .imp-row {{ display: flex; flex-wrap: wrap; gap: 6px; margin-top: 2px; }}
  .imp-pill {{ font-size: 11.5px; font-weight: 600; padding: 3px 8px; border-radius: 999px; }}
  .imp-bull {{ background: rgba(16,185,129,.18); color: #34d399; }}
  .imp-bear {{ background: rgba(244,63,94,.18); color: #fb7185; }}
  .imp-neu {{ background: rgba(245,158,11,.18); color: #fbbf24; }}
  body.light .imp-bull {{ color: #166534; }}
  body.light .imp-bear {{ color: #991b1b; }}
  body.light .imp-neu {{ color: #92400e; }}
  a {{ color: var(--text); text-decoration: none; }}
  a:hover {{ color: var(--accent); text-decoration: underline; }}

  /* 右下角悬浮控制栏 (Floating Dock) */
  .floating-dock {{
    position: fixed; right: 20px; bottom: 20px; z-index: 50;
    display: flex; gap: 8px; padding: 8px 10px; border-radius: 999px;
    background: var(--card); border: 1px solid var(--accent);
    backdrop-filter: blur(18px); -webkit-backdrop-filter: blur(18px);
    box-shadow: 0 10px 34px rgba(0,0,0,.35);
  }}
  .dock-btn {{
    border: none; background: transparent; color: var(--text); padding: 7px 12px;
    border-radius: 999px; cursor: pointer; font-size: 12.5px; font-weight: 600;
    transition: background .2s, color .2s, transform .15s;
  }}
  .dock-btn:hover {{ background: var(--accent); color: #fff; transform: translateY(-2px); }}

  /* 毛玻璃浮窗 Modal */
  .modal-mask {{
    position: fixed; inset: 0; z-index: 100; display: none; align-items: center; justify-content: center;
    background: rgba(2, 6, 23, 0.62); backdrop-filter: blur(8px); -webkit-backdrop-filter: blur(8px);
    padding: 18px; animation: fadeIn .2s ease;
  }}
  .modal-mask.open {{ display: flex; }}
  @keyframes fadeIn {{ from {{ opacity: 0; }} to {{ opacity: 1; }} }}
  .modal-box {{
    width: 100%; max-width: 780px; max-height: 86vh; overflow-y: auto;
    background: var(--card-solid); border: 1px solid var(--accent); border-radius: 18px;
    padding: 22px 24px; box-shadow: 0 24px 60px rgba(0,0,0,.45);
    animation: popIn .24s cubic-bezier(.22,1,.36,1);
  }}
  @keyframes popIn {{ from {{ opacity: 0; transform: scale(.94) translateY(12px); }} to {{ opacity: 1; transform: scale(1) translateY(0); }} }}
  .modal-head {{ display: flex; justify-content: space-between; align-items: center; margin-bottom: 14px; border-bottom: 1px solid var(--border); padding-bottom: 10px; }}
  .modal-head h3 {{ margin: 0; font-size: 17px; }}
  .close-x {{ border: none; background: var(--sub); color: var(--text); width: 30px; height: 30px; border-radius: 50%; cursor: pointer; font-size: 16px; }}
  .close-x:hover {{ background: var(--up); color: #fff; }}
  table {{ width: 100%; border-collapse: collapse; font-size: 13px; }}
  th, td {{ padding: 9px 8px; border-bottom: 1px solid var(--border); text-align: left; }}
  th {{ color: var(--muted); font-weight: 600; }}
  .sim-input {{ width: 58px; padding: 4px 6px; border: 1px solid var(--border); border-radius: 6px; background: var(--bg); color: var(--text); text-align: right; }}
  .diff-alert {{ color: var(--up); font-weight: 700; }}
  .diff-ok {{ color: var(--down); }}
  textarea {{ width: 100%; min-height: 66px; padding: 9px 11px; border: 1px solid var(--border); border-radius: 9px; background: var(--bg); color: var(--text); font-family: inherit; font-size: 13px; margin: 4px 0 10px; resize: vertical; }}
  .cheat-grid {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(210px, 1fr)); gap: 10px; margin-top: 10px; }}
  .cheat-item {{ background: var(--sub); border-radius: 10px; padding: 12px; font-size: 12.5px; line-height: 1.5; }}
  footer {{ margin-top: 24px; color: var(--muted); font-size: 12px; text-align: center; }}

  .mobile-tabbar, .mobile-only-bar, .m-card-sub, .m-chevron, .m-sec-tools {{ display: none; }}

  /* 手机端专属 FinTech 原生 App 布局 (适配灵动岛 + 底部3栏Tab + 折叠卡片) */
  @media (max-width: 640px) {{
    body {{ padding: calc(14px + env(safe-area-inset-top)) 10px calc(76px + env(safe-area-inset-bottom)); }}
    .fade-up {{ opacity: 1 !important; transform: none !important; animation: none !important; }}
    .topbar {{
      position: static; padding: 8px 12px; margin-bottom: 10px; border-radius: 12px;
      flex-wrap: nowrap; justify-content: space-between; align-items: center;
    }}
    .topbar h1 {{ font-size: 16px; white-space: nowrap; }}
    .topbar-sub, .hide-mobile, .desktop-dock {{ display: none !important; }}
    .actions {{ width: auto; display: flex; gap: 6px; }}
    .btn {{ padding: 5px 9px; font-size: 13px; }}
    .panel, .card {{ padding: 13px; border-radius: 14px; margin-bottom: 10px; }}
    .grid {{ gap: 10px; margin-bottom: 10px; }}
    .mobile-only-bar {{
      display: flex; justify-content: space-between; align-items: center;
      margin: 4px 2px 8px;
    }}
    .m-card-sub {{ display: block; font-size: 12px; color: var(--muted); margin-top: 3px; }}
    .m-chevron {{ display: inline-block; font-size: 14px; color: var(--muted); transition: transform .2s; }}
    .card.m-open .m-chevron {{ transform: rotate(180deg); color: var(--accent); }}
    .card-head {{ flex-direction: row; align-items: center; margin-bottom: 0; cursor: pointer; }}
    .card.m-open .card-head {{ margin-bottom: 10px; }}
    .card-body {{ display: none; }}
    .card.m-open .card-body {{ display: block; animation: fadeIn .2s ease; }}
    .head-right {{ align-items: flex-end; flex-shrink: 0; }}
    .weight-pill {{ font-size: 14px; }}
    .lists {{ grid-template-columns: 1fr; gap: 8px; }}
    .metrics {{ grid-template-columns: repeat(2, 1fr); gap: 6px; }}
    .metrics div {{ padding: 7px 8px; }}
    .alloc-bar {{ height: 28px; }}
    .alloc-legend {{ gap: 8px; font-size: 12px; }}
    .hist-row {{ gap: 5px; font-size: 11px; }}
    .hist-date {{ width: 38px; }}
    .hist-temp {{ width: 30px; }}
    .hist-bar {{ height: 24px; }}
    /* 手机端按 Tab 显隐分区 */
    .m-section {{ display: none; }}
    body[data-mtab="home"] .m-sec-home {{ display: block; }}
    body[data-mtab="trend"] .m-sec-trend {{ display: block; }}
    body[data-mtab="news"] .m-sec-news {{ display: block; }}
    /* 手机原生底部 4 栏 TabBar */
    .mobile-tabbar {{
      display: flex; position: fixed; left: 0; right: 0; bottom: 0; z-index: 60;
      padding: 6px 8px calc(6px + env(safe-area-inset-bottom));
      background: var(--card-solid); border-top: 1px solid var(--border);
      box-shadow: 0 -6px 24px rgba(0,0,0,.28);
    }}
    .m-tab {{
      flex: 1; display: flex; flex-direction: column; align-items: center; gap: 2px;
      border: none; background: transparent; color: var(--muted);
      font-size: 11px; font-weight: 600; padding: 4px 0; cursor: pointer;
    }}
    .m-tab .m-ico {{ font-size: 18px; line-height: 1.1; }}
    .m-tab.active {{ color: var(--accent); }}
    .modal-mask {{ padding: 10px; align-items: flex-end; }}
    .modal-box {{ padding: 16px; border-radius: 16px 16px 12px 12px; max-height: 82vh; }}
    .modal-head h3 {{ font-size: 15px; }}
  }}
</style>
</head>
<body>
  <div class="aura"></div>
  <div class="wrap">
    <div class="topbar">
      <div class="topbar-title">
        <h1>宏观ETF · {report_date[5:]} <span class="upd-tag">刷新于 {updated_at}</span></h1>
        <div class="muted xs topbar-sub">6大互相对冲资产 · 连续2日MA20防假突破 · 路透/彭博中文精选</div>
      </div>
      <div class="actions">
        <button class="btn primary desktop-only" id="refreshAppBtn" style="display:none;">🔄 刷新</button>
        <button class="btn desktop-only" id="configAppBtn" style="display:none;" onclick="openConfigModal()">⚙️ 设置</button>
        <button class="btn primary hide-mobile" onclick="openModal('simModal')">模拟仓位对比</button>
        <button class="btn hide-mobile" id="sortWeightBtn">按仓位</button>
        <button class="btn hide-mobile" id="sortScoreBtn">按评分</button>
        <button class="btn" id="themeBtn">🌓</button>
      </div>
    </div>

    <!-- 1. 宏观风险温度计 + 建议配置条 -->
    <div class="m-section m-sec-home">
    <div class="panel macro-grid fade-up">
      <div>
        <div class="xs muted">宏观风险偏好温度计（进攻均分 {macro.get('offense_avg', 50)} vs 防守/避险 {macro.get('defense_avg', 50)}）</div>
        <h2 style="margin:6px 0 4px;font-size:20px;">{html.escape(str(macro.get('regime', '')))} · <span id="tempNum">0</span>°</h2>
        <div class="temp-track"><div class="temp-pin" id="tempPin" style="left:0%;"></div></div>
        <div class="temp-labels"><span>0 极度防守避险</span><span>50 均衡震荡</span><span>100 积极进攻</span></div>
        <p class="xs muted" style="margin:8px 0 0;line-height:1.55;">{html.escape(str(macro.get('summary', '')))}</p>
      </div>
      <div>
        <div style="display:flex;justify-content:space-between;align-items:center;">
          <strong>次日建议动态配置比例（合计 100%）</strong>
          <span class="xs muted">纪律：偏离 ≥ {rebalance_th}% 或周一尾盘再平衡</span>
        </div>
        <div class="alloc-bar">{"".join(bar_segments)}</div>
        <div class="alloc-legend">{"".join(legend_items)}</div>
      </div>
    </div>
    </div>
    <div class="m-section m-sec-trend">
{trend_panel_html}
{backtest_panel_html}
    </div>
    <!-- 2. 6只ETF详情与走势卡片（手机端默认紧凑折叠，点击展开） -->
    <div class="m-section m-sec-home">
    <div class="mobile-only-bar">
      <span class="xs muted">点击任意卡片展开走势图与逻辑</span>
      <div style="display:flex;gap:6px;">
        <button class="mini-btn" id="mSortWeightBtn">按仓位</button>
        <button class="mini-btn" id="mSortScoreBtn">按评分</button>
      </div>
    </div>
    <div class="grid" id="cardGrid">{"".join(cards)}</div>
    </div>

    <!-- 3. 全球权威财经头条（AI 精读卡置顶 + 原始信源折叠备查） -->
    <div class="m-section m-sec-news">
    {ai_digest_html}
    <div class="panel">
      <div style="display:flex;justify-content:space-between;align-items:center;gap:8px;">
        <h3 style="margin:0;font-size:15px;">原始财经快讯信源（Bloomberg / Reuters / 国内宏观）</h3>
        <button class="mini-btn" id="toggleRawNewsBtn">展开原文链接</button>
      </div>
      <ul class="hl-list" id="rawNewsList" style="font-size:12.5px;margin-top:12px;display:{'none' if ai_digest_html else 'block'};">{hl_items}</ul>
    </div>
    <div id="mobileLessonMount"></div>
    </div>

    <footer>免责声明：本看板仅为客观市场数据、技术指标与公开财经新闻整理，用于量化学习与宏观复盘，不构成任何投资建议。</footer>
  </div>

  <!-- 电脑端右下角悬浮快捷栏 -->
  <div class="floating-dock desktop-dock">
    <button class="dock-btn" onclick="openModal('simModal')">⚖️ 模拟仓位</button>
    <button class="dock-btn" onclick="openModal('lessonModal')">🎓 宏观课堂</button>
    <button class="dock-btn" onclick="openModal('diaryModal')">📝 复盘日记</button>
    <button class="dock-btn" onclick="window.scrollTo({{top:0,behavior:'smooth'}})">↑ 顶部</button>
  </div>

  <!-- 手机端原生底部 3 栏极简 Tab 导航（决策 / 趋势 / 头条） -->
  <nav class="mobile-tabbar" id="mobileTabbar">
    <button class="m-tab active" data-tab="home"><span class="m-ico">📊</span><span>决策</span></button>
    <button class="m-tab" data-tab="trend"><span class="m-ico">📈</span><span>趋势</span></button>
    <button class="m-tab" data-tab="news"><span class="m-ico">📰</span><span>头条</span></button>
  </nav>

  <!-- 浮窗 1：模拟仓位对比器 -->
  <div class="modal-mask" id="simModal" onclick="maskClose(event,'simModal')">
    <div class="modal-box">
      <div class="modal-head">
        <h3>⚖️ 模拟仓位对比器（小白零成本练纪律）</h3>
        <div style="display:flex;gap:8px;align-items:center;">
          <button class="btn" id="syncSimBtn">一键同步今日建议仓位</button>
          <button class="close-x" onclick="closeModal('simModal')">×</button>
        </div>
      </div>
      <div class="xs muted" style="margin-bottom:10px;">输入你当前模拟/实际的各板块占比，自动提示是否达到 ≥{rebalance_th}% 调仓阈值。当前已输入合计：<strong id="simTotal">0%</strong></div>
      <div style="overflow-x:auto;">
        <table>
          <thead><tr><th>标的与角色</th><th>日涨跌</th><th>20日动量</th><th>评分</th><th>建议仓位</th><th>当前仓位</th><th>调仓提示</th></tr></thead>
          <tbody>{"".join(sim_rows)}</tbody>
        </table>
      </div>
    </div>
  </div>

  <!-- 浮窗 2：每日宏观小课堂 -->
  <div class="modal-mask" id="lessonModal" onclick="maskClose(event,'lessonModal')">
    <div class="modal-box">
      <div class="modal-head">
        <h3>🎓 每日 1 分钟「宏观小课堂」</h3>
        <div style="display:flex;gap:8px;align-items:center;">
          <button class="btn" id="nextLessonBtn">下一课 →</button>
          <button class="close-x" onclick="closeModal('lessonModal')">×</button>
        </div>
      </div>
      <h4 id="lessonTitle" style="margin:6px 0 8px;color:var(--accent);font-size:16px;"></h4>
      <p id="lessonBody" style="font-size:14px;line-height:1.7;margin:0 0 14px;"></p>
      <div style="border-top:1px dashed var(--border);padding-top:12px;">
        <strong class="xs">小白宏观因果速查卡：</strong>
        <div class="cheat-grid">
          <div class="cheat-item"><strong>美联储降息 / 美元走弱</strong><br/>利好：黄金、纳指、30年国债</div>
          <div class="cheat-item"><strong>国内强刺激 / 促消费</strong><br/>利好：消费 ETF、科技50</div>
          <div class="cheat-item"><strong>AI 算力突破 / 风险偏好上升</strong><br/>利好：纳指、科技50</div>
          <div class="cheat-item"><strong>经济偏弱 / 地缘冲突 / 股灾</strong><br/>利好：30年国债、黄金、红利低波</div>
        </div>
      </div>
    </div>
  </div>

  <!-- 浮窗 3：每日3问复盘日记 -->
  <div class="modal-mask" id="diaryModal" onclick="maskClose(event,'diaryModal')">
    <div class="modal-box">
      <div class="modal-head">
        <h3>📝 每日 3 问「复盘决策日记」（{report_date}）</h3>
        <div style="display:flex;gap:8px;align-items:center;">
          <button class="btn primary" id="exportDiaryBtn">复制 Markdown</button>
          <button class="close-x" onclick="closeModal('diaryModal')">×</button>
        </div>
      </div>
      <label class="xs muted">1. 今天最强/最弱的板块是谁？对应的路透/彭博新闻逻辑是什么？</label>
      <textarea id="q1" placeholder="例：今天黄金走强，因为彭博报道中国央行11月增持黄金储备..."></textarea>
      <label class="xs muted">2. 明天是否需要调仓？（遵循偏离≥{rebalance_th}%或周五再平衡纪律）</label>
      <textarea id="q2" placeholder="例：偏离不到10%，明天管住手不动，等周五再平衡。"></textarea>
      <label class="xs muted">3. 如果我看错了，我的纠错/减仓信号是什么？</label>
      <textarea id="q3" placeholder="例：若连续2天跌破20日生命线，就按纪律切回30年国债或红利低波。"></textarea>
      <div class="xs muted" id="saveStatus">输入后自动保存在本机浏览器中</div>
    </div>
  </div>

  <!-- 浮窗 4：单只 ETF 深度解读浮窗 -->
  <div class="modal-mask" id="detailModal" onclick="maskClose(event,'detailModal')">
    <div class="modal-box">
      <div class="modal-head">
        <h3 id="detailTitle">ETF 深度解读</h3>
        <button class="close-x" onclick="closeModal('detailModal')">×</button>
      </div>
      <div id="detailBody" style="font-size:13.5px;line-height:1.65;"></div>
    </div>
  </div>

  <!-- 浮窗 5：桌面端专属「标的与参数设置」浮窗 -->
  <div class="modal-mask" id="configModal" onclick="maskClose(event,'configModal')">
    <div class="modal-box" style="max-width:860px;">
      <div class="modal-head">
        <h3>⚙️ 监控标的与仓位上限设置（自动保存至 config.yaml）</h3>
        <div style="display:flex;gap:8px;align-items:center;">
          <button class="btn" id="addEtfRowBtn">+ 新增 ETF</button>
          <button class="btn primary" id="saveConfigBtn">保存并刷新</button>
          <button class="close-x" onclick="closeModal('configModal')">×</button>
        </div>
      </div>
      <div style="margin-bottom:10px;font-size:13px;">
        调仓偏离阈值：<input type="number" id="cfgThreshold" min="1" max="50" value="10" class="sim-input" /> %
        <span class="xs muted" style="margin-left:8px;">（单一板块偏离超过该比例时高亮提示调仓）</span>
      </div>
      <div style="overflow-x:auto;">
        <table class="delta-table">
          <thead><tr><th>代码</th><th>名称</th><th>角色</th><th>类别</th><th>上限%</th><th>QDII</th><th>操作</th></tr></thead>
          <tbody id="cfgTableBody"></tbody>
        </table>
      </div>
      <div class="xs muted" id="cfgStatus" style="margin-top:10px;">修改后点击「保存并刷新」即可重新拉取行情并重算配置。</div>
    </div>
  </div>

  <!-- 桌面端刷新加载遮罩 -->
  <div class="modal-mask" id="loadingMask">
    <div class="modal-box" style="max-width:360px;text-align:center;">
      <h3 style="margin:0 0 8px;">🔄 正在拉取最新行情与国际新闻...</h3>
      <p class="xs muted" style="margin:0;">直连腾讯行情 + 翻译路透/彭博头条，约需 8–15 秒</p>
    </div>
  </div>

<script>
  const REPORT_DATE = "{report_date}";
  const REBALANCE_TH = {rebalance_th};
  const TARGET_TEMP = {risk_temp};
  const LESSONS = {lessons_json};
  const DETAILS = {detail_json};
  let lessonIdx = {day_idx};

  // 1. 浮窗开关控制
  function openModal(id) {{ document.getElementById(id).classList.add('open'); }}
  function closeModal(id) {{ document.getElementById(id).classList.remove('open'); }}
  function maskClose(e, id) {{ if (e.target.id === id) closeModal(id); }}
  document.addEventListener('keydown', e => {{
    if (e.key === 'Escape') document.querySelectorAll('.modal-mask.open').forEach(m => m.classList.remove('open'));
  }});

  // 2. 启动丝滑动画（温度计 + 配置条）
  window.addEventListener('DOMContentLoaded', () => {{
    setTimeout(() => {{
      document.getElementById('tempPin').style.left = TARGET_TEMP + '%';
      document.querySelectorAll('.bar-seg').forEach(seg => {{ seg.style.width = seg.dataset.w + '%'; }});
    }}, 120);
    let cur = 0;
    const tempEl = document.getElementById('tempNum');
    const step = Math.max(1, Math.ceil(TARGET_TEMP / 24));
    const timer = setInterval(() => {{
      cur = Math.min(TARGET_TEMP, cur + step);
      tempEl.textContent = cur;
      if (cur >= TARGET_TEMP) clearInterval(timer);
    }}, 28);
  }});

  // 3. 主题切换（默认炫酷暗黑，支持切浅色）
  const themeBtn = document.getElementById('themeBtn');
  if (localStorage.getItem('macro_etf_theme_v2') === 'light') document.body.classList.add('light');
  themeBtn.addEventListener('click', () => {{
    document.body.classList.toggle('light');
    localStorage.setItem('macro_etf_theme_v2', document.body.classList.contains('light') ? 'light' : 'dark');
  }});

  // 4. 卡片排序 + 10日数字表切换
  const grid = document.getElementById('cardGrid');
  function sortCards(key) {{
    const items = Array.from(grid.children);
    items.sort((a, b) => Number(b.dataset[key]) - Number(a.dataset[key]));
    items.forEach(el => grid.appendChild(el));
  }}
  document.getElementById('sortWeightBtn').addEventListener('click', () => sortCards('weight'));
  document.getElementById('sortScoreBtn').addEventListener('click', () => sortCards('score'));
  const mSortW = document.getElementById('mSortWeightBtn');
  const mSortS = document.getElementById('mSortScoreBtn');
  if (mSortW) mSortW.addEventListener('click', () => sortCards('weight'));
  if (mSortS) mSortS.addEventListener('click', () => sortCards('score'));

  // 手机端：折叠卡片 + 底部 4 栏 Tab 切换 + 挂载模拟仓位/课堂到「仓位」Tab
  function toggleMobileCard(headEl) {{
    if (window.innerWidth > 640) return;
    const card = headEl.closest('.card');
    if (card) card.classList.toggle('m-open');
  }}
  document.body.dataset.mtab = 'home';
  document.querySelectorAll('#mobileTabbar .m-tab').forEach(btn => {{
    btn.addEventListener('click', () => {{
      const tab = btn.dataset.tab;
      document.body.dataset.mtab = tab;
      document.querySelectorAll('#mobileTabbar .m-tab').forEach(b => b.classList.toggle('active', b === btn));
      window.scrollTo({{ top: 0, behavior: 'instant' }});
      if (tab === 'news') mountMobileLesson();
    }});
  }});
  let mobileLessonMounted = false;
  function mountMobileLesson() {{
    if (mobileLessonMounted) return;
    const mount = document.getElementById('mobileLessonMount');
    const lessonBox = document.querySelector('#lessonModal .modal-box');
    if (mount && lessonBox) {{
      const p = document.createElement('div'); p.className = 'panel';
      while (lessonBox.firstChild) p.appendChild(lessonBox.firstChild);
      p.querySelectorAll('.close-x').forEach(x => x.style.display = 'none');
      mount.appendChild(p);
      mobileLessonMounted = true;
    }}
  }}
  const toggleHistBtn = document.getElementById('toggleHistTableBtn');
  const fullHistWrap = document.getElementById('fullHistTableWrap');
  if (toggleHistBtn && fullHistWrap) {{
    toggleHistBtn.addEventListener('click', () => {{
      const open = fullHistWrap.style.display === 'none';
      fullHistWrap.style.display = open ? 'block' : 'none';
      toggleHistBtn.textContent = open ? '收起10日数字表' : '展开10日数字表';
    }});
  }}
  const toggleRawBtn = document.getElementById('toggleRawNewsBtn');
  const rawNewsList = document.getElementById('rawNewsList');
  if (toggleRawBtn && rawNewsList) {{
    if (rawNewsList.style.display !== 'none') toggleRawBtn.textContent = '收起原文链接';
    toggleRawBtn.addEventListener('click', () => {{
      const open = rawNewsList.style.display === 'none';
      rawNewsList.style.display = open ? 'block' : 'none';
      toggleRawBtn.textContent = open ? '收起原文链接' : '展开原文链接';
    }});
  }}

  // 5. SVG 走势图鼠标悬浮追踪浮窗
  document.querySelectorAll('.chart-box').forEach(box => {{
    const pts = JSON.parse(box.dataset.chart || '[]');
    const svg = box.querySelector('svg');
    const cross = box.querySelector('.crosshair');
    const hdot = box.querySelector('.hover-dot');
    const tip = box.querySelector('.svg-tooltip');
    if (!pts.length || !svg) return;
    svg.addEventListener('mousemove', e => {{
      const rect = svg.getBoundingClientRect();
      const relX = ((e.clientX - rect.left) / rect.width) * 440;
      let best = pts[0], bestDist = 9999;
      for (const p of pts) {{
        const d = Math.abs(p.x - relX);
        if (d < bestDist) {{ bestDist = d; best = p; }}
      }}
      cross.setAttribute('x1', best.x); cross.setAttribute('x2', best.x); cross.style.display = 'block';
      hdot.setAttribute('cx', best.x); hdot.setAttribute('cy', best.y); hdot.style.display = 'block';
      tip.innerHTML = `<strong>${{best.d}}</strong><br/>收盘: ${{best.c}} · MA20: ${{best.m}}`;
      tip.style.display = 'block';
    }});
    svg.addEventListener('mouseleave', () => {{
      cross.style.display = 'none'; hdot.style.display = 'none'; tip.style.display = 'none';
    }});
  }});

  // 6. 单只 ETF 深度详情浮窗
  document.querySelectorAll('.detail-btn').forEach(btn => {{
    btn.addEventListener('click', () => {{
      const d = DETAILS[btn.dataset.code];
      if (!d) return;
      document.getElementById('detailTitle').textContent = `${{d.name}}（${{d.code}} · ${{d.role}}）`;
      const newsHtml = d.news.length
        ? d.news.map(n => `<li><span class="src-tag">${{n.source}}</span> <a href="${{n.link}}" target="_blank">${{n.title}}</a></li>`).join('')
        : '<li class="muted">今日暂无直接匹配新闻</li>';
      document.getElementById('detailBody').innerHTML = `
        <div class="plain-box"><strong>人话解读：</strong>${{d.plain_logic}}</div>
        <p><strong>趋势结论：</strong>${{d.stance}}（${{d.score}}分） · <strong>建议仓位：</strong>${{d.target_weight}}%</p>
        <p><strong>关键点位：</strong>MA5 = ${{d.ma5}} | MA20生命线 = ${{d.ma20}} | 近20日支撑/压力 = ${{d.support_20}} ~ ${{d.resistance_20}}</p>
        <p><strong>积极信号：</strong>${{d.signals.join('；')}}</p>
        <p><strong>风险提示：</strong>${{d.risks.join('；')}}</p>
        <h4 style="margin:12px 0 6px;">关联权威财经新闻</h4>
        <ul style="padding-left:18px;margin:0;">${{newsHtml}}</ul>
      `;
      openModal('detailModal');
    }});
  }});

  // 7. 模拟仓位对比器
  const simInputs = Array.from(document.querySelectorAll('.sim-input'));
  const savedSim = JSON.parse(localStorage.getItem('macro_etf_sim_pos') || '{{}}');
  function updateSim() {{
    let total = 0; const toSave = {{}};
    simInputs.forEach(inp => {{
      const code = inp.dataset.code, target = Number(inp.dataset.target);
      const cur = Math.max(0, Math.min(100, Number(inp.value) || 0));
      total += cur; toSave[code] = cur;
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
  const syncSimBtn = document.getElementById('syncSimBtn');
  if (syncSimBtn) {{
    syncSimBtn.addEventListener('click', () => {{
      simInputs.forEach(inp => {{ inp.value = inp.dataset.target; }});
      updateSim();
    }});
  }}
  updateSim();

  // 8. 宏观小课堂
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

  // 9. 复盘日记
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

  // 10. 原生 Mac 桌面软件桥接（仅在 pywebview 桌面客户端内自动激活）
  let desktopStateCache = {{ sim_pos: {{}}, diaries: {{}} }};
  let loadedCfgEtfs = [];

  function initDesktopBridge() {{
    if (!window.pywebview || !window.pywebview.api) return;
    document.querySelectorAll('.desktop-only').forEach(el => {{ el.style.display = 'inline-block'; }});

    // 从本机 JSON 恢复永久存储的模拟仓位与复盘日记
    window.pywebview.api.load_user_state().then(st => {{
      desktopStateCache = st || {{ sim_pos: {{}}, diaries: {{}} }};
      if (desktopStateCache.sim_pos) {{
        simInputs.forEach(inp => {{
          if (desktopStateCache.sim_pos[inp.dataset.code] !== undefined) {{
            inp.value = desktopStateCache.sim_pos[inp.dataset.code];
          }}
        }});
        updateSim();
      }}
      const d = (desktopStateCache.diaries || {{}})[REPORT_DATE];
      if (d) {{ q1.value = d.q1 || ''; q2.value = d.q2 || ''; q3.value = d.q3 || ''; }}
    }});

    // 同步保存到本机 JSON 文件
    const persistDesktop = () => {{
      const pos = {{}};
      simInputs.forEach(inp => {{ pos[inp.dataset.code] = Number(inp.value) || 0; }});
      desktopStateCache.sim_pos = pos;
      desktopStateCache.diaries = desktopStateCache.diaries || {{}};
      desktopStateCache.diaries[REPORT_DATE] = {{ q1: q1.value, q2: q2.value, q3: q3.value }};
      window.pywebview.api.save_user_state(desktopStateCache);
    }};
    simInputs.forEach(inp => inp.addEventListener('change', persistDesktop));
    if (syncSimBtn) syncSimBtn.addEventListener('click', persistDesktop);
    [q1, q2, q3].forEach(el => el.addEventListener('change', persistDesktop));

    // 一键刷新行情与新闻
    const refreshBtn = document.getElementById('refreshAppBtn');
    if (refreshBtn) {{
      refreshBtn.addEventListener('click', async () => {{
        openModal('loadingMask');
        const res = await window.pywebview.api.refresh_data();
        if (!res || !res.ok) {{
          closeModal('loadingMask');
          alert((res && res.message) || '刷新失败');
        }}
      }});
    }}

    // 拦截外部新闻链接，用系统浏览器打开，不跳离桌面软件
    document.addEventListener('click', e => {{
      const a = e.target.closest('a[href^="http"]');
      if (a) {{
        e.preventDefault();
        window.pywebview.api.open_external_url(a.href);
      }}
    }});
  }}

  async function openConfigModal() {{
    if (!window.pywebview || !window.pywebview.api) return;
    const cfg = await window.pywebview.api.get_config();
    document.getElementById('cfgThreshold').value = cfg.rebalance_threshold || 10;
    loadedCfgEtfs = cfg.etfs || [];
    renderCfgRows();
    openModal('configModal');
  }}

  function renderCfgRows() {{
    const tbody = document.getElementById('cfgTableBody');
    tbody.innerHTML = loadedCfgEtfs.map((e, i) => `
      <tr>
        <td><input class="sim-input" style="width:74px;text-align:left;" value="${{e.code}}" onchange="loadedCfgEtfs[${{i}}].code=this.value.trim()" /></td>
        <td><input class="sim-input" style="width:104px;text-align:left;" value="${{e.name}}" onchange="loadedCfgEtfs[${{i}}].name=this.value.trim()" /></td>
        <td><input class="sim-input" style="width:110px;text-align:left;" value="${{e.role}}" onchange="loadedCfgEtfs[${{i}}].role=this.value.trim()" /></td>
        <td>
          <select class="sim-input" style="width:76px;text-align:left;" onchange="loadedCfgEtfs[${{i}}].category=this.value">
            <option value="offense" ${{e.category==='offense'?'selected':''}}>进攻</option>
            <option value="defense" ${{e.category==='defense'?'selected':''}}>防守</option>
            <option value="hedge" ${{e.category==='hedge'?'selected':''}}>避险</option>
          </select>
        </td>
        <td><input type="number" class="sim-input" style="width:54px;" value="${{e.max_weight}}" onchange="loadedCfgEtfs[${{i}}].max_weight=Number(this.value)||35" /></td>
        <td><input type="checkbox" ${{e.qdii?'checked':''}} onchange="loadedCfgEtfs[${{i}}].qdii=this.checked" /></td>
        <td><button class="mini-btn" onclick="loadedCfgEtfs.splice(${{i}},1);renderCfgRows();">删除</button></td>
      </tr>`).join('');
  }}

  const addEtfRowBtn = document.getElementById('addEtfRowBtn');
  if (addEtfRowBtn) {{
    addEtfRowBtn.addEventListener('click', () => {{
      loadedCfgEtfs.push({{ code: '', name: '新ETF', role: '新增板块', category: 'offense', max_weight: 30, qdii: false, note: '', keywords: [] }});
      renderCfgRows();
    }});
  }}
  const saveConfigBtn = document.getElementById('saveConfigBtn');
  if (saveConfigBtn) {{
    saveConfigBtn.addEventListener('click', async () => {{
      const clean = loadedCfgEtfs.filter(e => e.code);
      const res = await window.pywebview.api.save_config({{
        rebalance_threshold: Number(document.getElementById('cfgThreshold').value) || 10,
        etfs: clean
      }});
      document.getElementById('cfgStatus').textContent = res.message || '已保存';
      if (res.ok) {{
        closeModal('configModal');
        openModal('loadingMask');
        await window.pywebview.api.refresh_data();
      }}
    }});
  }}

  window.addEventListener('pywebviewready', initDesktopBridge);
  if (window.pywebview) initDesktopBridge();
</script>
</body>
</html>"""
