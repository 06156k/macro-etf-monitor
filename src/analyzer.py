"""消费 ETF 技术指标计算与次日决策信号引擎。"""

from __future__ import annotations

from typing import Any, Dict, List

import pandas as pd


def analyze_etf(code: str, name: str, note: str, df: pd.DataFrame) -> Dict[str, Any]:
    """计算均线、MACD、RSI、布林带、量比、支撑/压力位及次日关注信号。"""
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

    # 布林带 (20, 2)
    std20 = close.rolling(20).std()
    data["boll_mid"] = data["ma20"]
    data["boll_up"] = data["ma20"] + 2 * std20
    data["boll_low"] = data["ma20"] - 2 * std20

    # 5 日量比
    vol_ma5 = volume.rolling(5).mean().shift(1)
    data["vol_ratio"] = (volume / vol_ma5).fillna(1.0)

    latest = data.iloc[-1]
    prev = data.iloc[-2]
    recent20 = data.tail(20)

    support_20 = float(recent20["low"].min())
    resistance_20 = float(recent20["high"].max())

    # 均线状态 & 综合评分 (0-100)
    score = 50
    signals: List[str] = []
    risks: List[str] = []

    if latest["close"] > latest["ma20"]:
        score += 12
        signals.append("站稳20日均线，中期趋势偏强")
    else:
        score -= 12
        risks.append("位于20日均线下方，中期趋势偏弱")

    if latest["ma5"] > latest["ma10"] > latest["ma20"]:
        score += 12
        signals.append("均线多头排列（MA5 > MA10 > MA20）")
    elif latest["ma5"] < latest["ma10"] < latest["ma20"]:
        score -= 12
        risks.append("均线空头排列（MA5 < MA10 < MA20）")

    # MACD 金叉/死叉
    if prev["dif"] <= prev["dea"] and latest["dif"] > latest["dea"]:
        score += 12
        signals.append("MACD 新出金叉，动能转强")
    elif prev["dif"] >= prev["dea"] and latest["dif"] < latest["dea"]:
        score -= 12
        risks.append("MACD 新出死叉，动能走弱")
    elif latest["macd_hist"] > 0:
        score += 5
    else:
        score -= 5

    # RSI 超买/超卖
    rsi6 = float(latest["rsi6"])
    if rsi6 >= 80:
        score -= 8
        risks.append(f"RSI(6)={rsi6:.1f} 处于超买区，次日警惕短线回踩")
    elif rsi6 <= 20:
        score += 8
        signals.append(f"RSI(6)={rsi6:.1f} 处于超卖区，关注次日反弹机会")

    # 量价配合
    vol_ratio = float(latest["vol_ratio"])
    pct_chg = float(latest["pct_chg"])
    if vol_ratio >= 1.5 and pct_chg > 0:
        score += 8
        signals.append(f"放量上涨（量比 {vol_ratio:.2f}），资金关注度提升")
    elif vol_ratio >= 1.5 and pct_chg < 0:
        score -= 8
        risks.append(f"放量下跌（量比 {vol_ratio:.2f}），注意抛压风险")

    score = max(0, min(100, int(round(score))))
    stance = "偏强关注" if score >= 65 else ("中性观望" if score >= 45 else "谨慎防守")

    recent30 = data.tail(30)[["date", "close", "ma20"]].fillna(0.0).to_dict(orient="records")

    return {
        "code": code,
        "name": name,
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
        "signals": signals or ["暂无显著强势信号"],
        "risks": risks or ["暂无显著风险信号"],
        "recent30": recent30,
    }


def _calc_rsi(series: pd.Series, period: int) -> pd.Series:
    delta = series.diff()
    gain = delta.clip(lower=0.0).rolling(period).mean()
    loss = (-delta.clip(upper=0.0)).rolling(period).mean()
    rs = gain / loss.replace(0.0, float("nan"))
    return (100 - (100 / (1 + rs))).fillna(50.0)
