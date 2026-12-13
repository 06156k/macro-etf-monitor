"""全球宏观对冲 ETF 技术指标计算、防假突破确认与动态配置引擎。"""

from __future__ import annotations

import math
from typing import Any, Dict, List

import pandas as pd


def analyze_etf(
    code: str,
    name: str,
    note: str,
    df: pd.DataFrame,
    *,
    role: str = "核心资产",
    category: str = "offense",
    max_weight: int = 35,
    qdii: bool = False,
) -> Dict[str, Any]:
    """计算单只 ETF 的均线、MACD、RSI、20/60日动量、年化波动率及小白人话逻辑。"""
    if df.empty or len(df) < 20:
        raise ValueError(f"ETF {code} 数据不足（至少需要 20 个交易日）")

    data = df.copy().reset_index(drop=True)
    close = data["close"]
    volume = data["volume"]

    # 均线
    for n in (5, 10, 20, 60):
        data[f"ma{n}"] = close.rolling(n).mean()

    # MACD (12, 26, 9)
    ema12 = close.ewm(span=12, adjust=False).mean()
    ema26 = close.ewm(span=26, adjust=False).mean()
    data["dif"] = ema12 - ema26
    data["dea"] = data["dif"].ewm(span=9, adjust=False).mean()
    data["macd_hist"] = (data["dif"] - data["dea"]) * 2

    # RSI(6) & RSI(12)
    data["rsi6"] = _calc_rsi(close, 6)
    data["rsi12"] = _calc_rsi(close, 12)

    # 5 日量比
    vol_ma5 = volume.rolling(5).mean().shift(1)
    data["vol_ratio"] = (volume / vol_ma5).fillna(1.0)

    # 20日 & 60日动量（区间涨跌幅 %）与 20日年化波动率 (%)
    ret = close.pct_change().fillna(0.0)
    vol20 = float(ret.tail(20).std() * math.sqrt(252) * 100)
    if math.isnan(vol20) or vol20 <= 0:
        vol20 = 15.0

    mom_20 = float((close.iloc[-1] / close.iloc[-20] - 1.0) * 100) if len(data) >= 20 else 0.0
    mom_60 = float((close.iloc[-1] / close.iloc[-60] - 1.0) * 100) if len(data) >= 60 else mom_20

    latest = data.iloc[-1]
    prev = data.iloc[-2]
    recent20 = data.tail(20)

    support_20 = float(recent20["low"].min())
    resistance_20 = float(recent20["high"].max())

    # 连续 2 日站稳/跌破 MA20 确认（防均线附近假突破反复打脸）
    above_ma20_today = bool(latest["close"] > latest["ma20"])
    above_ma20_prev = bool(prev["close"] > prev["ma20"]) if pd.notna(prev["ma20"]) else above_ma20_today
    confirmed_above_ma20 = above_ma20_today and above_ma20_prev
    confirmed_below_ma20 = (not above_ma20_today) and (not above_ma20_prev)

    # 综合趋势评分 (0-100)
    score = 50
    signals: List[str] = []
    risks: List[str] = []

    if confirmed_above_ma20:
        score += 14
        signals.append("连续2日站稳20日生命线，中期趋势确认偏强")
    elif confirmed_below_ma20:
        score -= 14
        risks.append("连续2日位于20日均线下方，中期趋势确认偏弱")
    elif above_ma20_today:
        score += 5
        signals.append("今日刚突破20日均线，需次日确认防假突破")
    else:
        score -= 5
        risks.append("今日刚跌破20日均线，需观察次日能否收回")

    if latest["ma5"] > latest["ma10"] > latest["ma20"]:
        score += 12
        signals.append("均线多头排列（短中长期方向一致向上）")
    elif latest["ma5"] < latest["ma10"] < latest["ma20"]:
        score -= 12
        risks.append("均线空头排列（短中长期承压）")

    # 20日动量加减分
    if mom_20 >= 4.0:
        score += 8
        signals.append(f"近20日动量强劲（{mom_20:+.1f}%）")
    elif mom_20 <= -4.0:
        score -= 8
        risks.append(f"近20日动量偏弱（{mom_20:+.1f}%）")

    # MACD 动能
    if prev["dif"] <= prev["dea"] and latest["dif"] > latest["dea"]:
        score += 10
        signals.append("MACD 新出金叉，上涨动能转强")
    elif prev["dif"] >= prev["dea"] and latest["dif"] < latest["dea"]:
        score -= 10
        risks.append("MACD 新出死叉，动能走弱")
    elif latest["macd_hist"] > 0:
        score += 4
    else:
        score -= 4

    # RSI 超买/超卖
    rsi6 = float(latest["rsi6"])
    if rsi6 >= 80:
        score -= 8
        risks.append(f"RSI(6)={rsi6:.1f} 短线过热，谨防追高回踩")
    elif rsi6 <= 20:
        score += 6
        signals.append(f"RSI(6)={rsi6:.1f} 短线超卖，存在反弹修复可能")

    # 量价配合
    vol_ratio = float(latest["vol_ratio"])
    pct_chg = float(latest["pct_chg"])
    if vol_ratio >= 1.5 and pct_chg > 0:
        score += 6
        signals.append(f"放量上涨（量比 {vol_ratio:.2f}），增量资金进场")
    elif vol_ratio >= 1.5 and pct_chg < 0:
        score -= 6
        risks.append(f"放量下跌（量比 {vol_ratio:.2f}），短线抛压较重")

    score = max(0, min(100, int(round(score))))
    stance = "偏强关注" if score >= 65 else ("中性观望" if score >= 45 else "谨慎防守")

    # 生成小白版“人话涨跌逻辑”
    plain_logic = _build_plain_logic(
        name=name,
        role=role,
        stance=stance,
        score=score,
        mom_20=mom_20,
        confirmed_above_ma20=confirmed_above_ma20,
        confirmed_below_ma20=confirmed_below_ma20,
        qdii=qdii,
    )

    # 下单前防冲动 3 项检查清单（借鉴 daily_stock_analysis Action Checklist）
    checklist: List[Dict[str, str]] = []
    if confirmed_above_ma20:
        checklist.append({"status": "pass", "text": "连续2日站稳MA20生命线"})
    elif confirmed_below_ma20:
        checklist.append({"status": "fail", "text": "跌破MA20，严禁逆势抄底"})
    else:
        checklist.append({"status": "warn", "text": "均线临界点，等次日确认"})

    if rsi6 >= 80:
        checklist.append({"status": "warn", "text": f"RSI={rsi6:.0f}短线过热，勿一次性追高"})
    elif rsi6 <= 20:
        checklist.append({"status": "warn", "text": f"RSI={rsi6:.0f}超卖，关注企稳信号"})
    else:
        checklist.append({"status": "pass", "text": f"RSI={rsi6:.0f}情绪健康不拥挤"})

    if qdii:
        checklist.append({"status": "warn", "text": "QDII买入前核对溢价率(<3%)"})
    else:
        checklist.append({"status": "pass", "text": "场内高流动性，周一尾盘再平衡"})

    recent30 = data.tail(30)[["date", "close", "ma20"]].fillna(0.0).to_dict(orient="records")

    return {
        "code": code,
        "name": name,
        "role": role,
        "category": category,
        "max_weight": int(max_weight),
        "qdii": bool(qdii),
        "note": note,
        "trade_date": str(latest["date"]),
        "close": round(float(latest["close"]), 4),
        "pct_chg": round(pct_chg, 2),
        "amount_yi": round(float(latest["amount"]) / 1e8, 2),
        "turnover": round(float(latest["turnover"]), 2),
        "ma5": round(float(latest["ma5"]), 4),
        "ma10": round(float(latest["ma10"]), 4),
        "ma20": round(float(latest["ma20"]), 4),
        "ma60": round(float(latest["ma60"]), 4) if pd.notna(latest["ma60"]) else None,
        "mom_20": round(mom_20, 2),
        "mom_60": round(mom_60, 2),
        "volatility_20": round(vol20, 1),
        "confirmed_above_ma20": confirmed_above_ma20,
        "confirmed_below_ma20": confirmed_below_ma20,
        "dif": round(float(latest["dif"]), 4),
        "dea": round(float(latest["dea"]), 4),
        "macd_hist": round(float(latest["macd_hist"]), 4),
        "rsi6": round(rsi6, 1),
        "rsi12": round(float(latest["rsi12"]), 1),
        "vol_ratio": round(vol_ratio, 2),
        "support_20": round(support_20, 4),
        "resistance_20": round(resistance_20, 4),
        "score": score,
        "stance": stance,
        "plain_logic": plain_logic,
        "checklist": checklist,
        "signals": signals or ["暂无显著强势信号"],
        "risks": risks or ["暂无显著风险信号"],
        "recent30": recent30,
        "target_weight": 0,
    }


def compute_allocation(results: List[Dict[str, Any]], rebalance_threshold: int = 10) -> Dict[str, Any]:
    """基于趋势评分 + 20日动量 + 波动率倒数（风险平价思想）计算建议配置比例（总和严格 100%）。"""
    if not results:
        return {"regime": "无数据", "risk_temp": 50, "summary": "", "rebalance_threshold": rebalance_threshold}

    raw_weights: Dict[str, float] = {}
    for r in results:
        # 弱势过滤：评分 < 45 且确认跌破 MA20 时不逆势加仓（权重压至 0）
        if r["score"] < 45 and r["confirmed_below_ma20"]:
            raw_weights[r["code"]] = 0.0
            continue
        trend_strength = max(r["score"] - 35.0, 5.0)
        mom_bonus = 1.0 + max(-0.25, min(0.35, r["mom_20"] / 30.0))
        inv_vol = 1.0 / max(r["volatility_20"], 8.0)
        raw_weights[r["code"]] = trend_strength * mom_bonus * inv_vol

    # 若全部资产均触发弱势过滤（极端熊市），自动将仓位切入防守/避险资产
    if sum(raw_weights.values()) <= 0:
        for r in results:
            if r["category"] in ("hedge", "defense"):
                raw_weights[r["code"]] = 1.0 / max(r["volatility_20"], 6.0)
            else:
                raw_weights[r["code"]] = 0.0
        if sum(raw_weights.values()) <= 0:
            for r in results:
                raw_weights[r["code"]] = 1.0

    # 迭代归一化 + 单标的上限裁剪
    caps = {r["code"]: float(r.get("max_weight", 35)) for r in results}
    weights = _normalize_with_caps(raw_weights, caps)

    # 整数百分比化并保证严格合计 100%
    int_weights = _round_to_100(weights, caps)
    for r in results:
        r["target_weight"] = int_weights[r["code"]]

    # 计算「宏观风险偏好温度计」
    offense_scores = [r["score"] for r in results if r["category"] == "offense"]
    defense_scores = [r["score"] for r in results if r["category"] in ("defense", "hedge")]
    off_avg = sum(offense_scores) / len(offense_scores) if offense_scores else 50.0
    def_avg = sum(defense_scores) / len(defense_scores) if defense_scores else 50.0
    above_cnt = sum(1 for r in results if r["confirmed_above_ma20"])

    # 温度 0-100：越靠近 100 越偏进攻，越靠近 0 越偏防守避险
    risk_temp = int(round(max(0, min(100, 50 + (off_avg - def_avg) * 1.2 + (above_cnt - len(results) / 2) * 4))))
    if risk_temp >= 62:
        regime = "进攻占优（踩油门）"
        summary = f"进攻板块均分({off_avg:.0f})显著强于防守/避险({def_avg:.0f})，建议顺势超配强势科技/消费，同时保留底层避险仓位。"
    elif risk_temp <= 38:
        regime = "防守避险占优（踩刹车）"
        summary = f"防守/避险板块均分({def_avg:.0f})强于进攻板块({off_avg:.0f})，建议收缩股票进攻仓位，将资金切向黄金/国债/红利低波。"
    else:
        regime = "均衡震荡（稳字当头）"
        summary = f"进攻({off_avg:.0f})与防守/避险({def_avg:.0f})势均力敌，建议保持均衡对冲，仅在单一板块仓位偏离≥{rebalance_threshold}%或周五再平衡时微调。"

    return {
        "regime": regime,
        "risk_temp": risk_temp,
        "offense_avg": round(off_avg, 1),
        "defense_avg": round(def_avg, 1),
        "above_ma20_count": above_cnt,
        "total_count": len(results),
        "summary": summary,
        "rebalance_threshold": rebalance_threshold,
    }


def compute_allocation_history(
    etf_configs: List[Dict[str, Any]],
    dfs_by_code: Dict[str, pd.DataFrame],
    days: int = 10,
    rebalance_threshold: int = 10,
) -> List[Dict[str, Any]]:
    """基于已拉取的历史日线，回算最近 N 个交易日每一天的建议配置比例与风险温度趋势。"""
    # 取所有 ETF 共有的最近 N 个交易日
    date_sets = [set(df["date"].astype(str)) for df in dfs_by_code.values() if not df.empty]
    if not date_sets:
        return []
    common_dates = sorted(set.intersection(*date_sets))
    target_dates = common_dates[-days:]

    history: List[Dict[str, Any]] = []
    for d in target_dates:
        day_results = []
        valid = True
        for item in etf_configs:
            code = item["code"]
            sub = dfs_by_code[code][dfs_by_code[code]["date"] <= d]
            if len(sub) < 20:
                valid = False
                break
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
        if not valid or not day_results:
            continue
        macro = compute_allocation(day_results, rebalance_threshold=rebalance_threshold)
        history.append({
            "date": d,
            "risk_temp": macro["risk_temp"],
            "regime": macro["regime"],
            "weights": {r["code"]: r["target_weight"] for r in day_results},
        })
    return history


def _normalize_with_caps(raw: Dict[str, float], caps: Dict[str, float]) -> Dict[str, float]:
    weights = {k: 0.0 for k in raw}
    remaining = 100.0
    active = {k for k, v in raw.items() if v > 0}

    for _ in range(len(raw) + 2):
        if not active or remaining <= 1e-6:
            break
        total_raw = sum(raw[k] for k in active)
        if total_raw <= 0:
            break
        # 先基于本轮快照 iter_remaining 判定哪些标的会触顶，避免循环内提前改 remaining
        iter_remaining = remaining
        capped_this_round = []
        for k in active:
            alloc = iter_remaining * (raw[k] / total_raw)
            if weights[k] + alloc > caps[k] + 1e-9:
                capped_this_round.append(k)

        if capped_this_round:
            for k in capped_this_round:
                remaining -= (caps[k] - weights[k])
                weights[k] = caps[k]
                active.remove(k)
        else:
            for k in active:
                weights[k] += iter_remaining * (raw[k] / total_raw)
            remaining = 0.0
            break

    # 若所有活跃标的都触顶仍有余量，按剩余空间比例补齐到未触顶标的
    if remaining > 1e-4:
        slack = [k for k in weights if weights[k] < caps[k] - 1e-4]
        while remaining > 1e-4 and slack:
            per = remaining / len(slack)
            next_slack = []
            for k in slack:
                add = min(caps[k] - weights[k], per)
                weights[k] += add
                remaining -= add
                if weights[k] < caps[k] - 1e-4:
                    next_slack.append(k)
            slack = next_slack
    return weights


def _round_to_100(weights: Dict[str, float], caps: Dict[str, float]) -> Dict[str, int]:
    floored = {k: int(math.floor(v)) for k, v in weights.items()}
    diff = 100 - sum(floored.values())
    order = sorted(weights.keys(), key=lambda k: weights[k] - floored[k], reverse=True)
    while diff > 0:
        progressed = False
        for k in order:
            if diff <= 0:
                break
            if floored[k] < int(caps[k]):
                floored[k] += 1
                diff -= 1
                progressed = True
        if not progressed:
            break
    return floored


def _build_plain_logic(
    *,
    name: str,
    role: str,
    stance: str,
    score: int,
    mom_20: float,
    confirmed_above_ma20: bool,
    confirmed_below_ma20: bool,
    qdii: bool,
) -> str:
    if confirmed_above_ma20:
        if mom_20 >= 0:
            trend_txt = f"已连续站稳20日生命线，近20日上涨 {mom_20:+.1f}%，资金持续流入"
        else:
            trend_txt = f"已连续站稳20日生命线（近20日虽累计 {mom_20:+.1f}%，但近期已止跌企稳走强）"
    elif confirmed_below_ma20:
        trend_txt = f"连续运行在20日均线下方，近20日表现 {mom_20:+.1f}%，暂未形成安全上升趋势"
    else:
        trend_txt = f"正处在20日均线多空拉锯临界点（近20日 {mom_20:+.1f}%），需防假突破"

    qdii_tip = "（注意：属于QDII跨境ETF，买入前请核对券商软件里的场内溢价率，高于3%勿追高）" if qdii else ""
    return f"{name}在组合中扮演【{role}】，当前综合评分 {score} 分（{stance}）：{trend_txt}。{qdii_tip}"


def _calc_rsi(series: pd.Series, period: int) -> pd.Series:
    delta = series.diff()
    gain = delta.clip(lower=0.0).rolling(period).mean()
    loss = (-delta.clip(upper=0.0)).rolling(period).mean()
    rs = gain / loss.replace(0.0, float("nan"))
    return (100 - (100 / (1 + rs))).fillna(50.0)
