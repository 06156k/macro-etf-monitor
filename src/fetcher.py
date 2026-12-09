"""消费/宏观 ETF 行情采集模块（优先腾讯财经直连绕过代理，备选新浪/东财，最后回退本地 CSV 缓存）。"""

from __future__ import annotations

import time
from datetime import datetime, timedelta
from pathlib import Path
from typing import Optional

import pandas as pd
import requests


REQUIRED_COLUMNS = ["date", "open", "high", "low", "close", "volume", "amount", "pct_chg", "turnover"]


def _market_symbol(code: str) -> str:
    return f"sh{code}" if code.startswith(("5", "6")) else f"sz{code}"


def _fetch_tencent_direct(code: str, lookback_days: int = 120, timeout: float = 8.0) -> pd.DataFrame:
    """直连腾讯财经前复权日线（trust_env=False 绕过系统代理，避免国内接口 SSL 断连）。"""
    sym = _market_symbol(code)
    url = f"https://web.ifzq.gtimg.cn/appstock/app/fqkline/get?param={sym},day,,,{lookback_days + 10},qfq"
    sess = requests.Session()
    sess.trust_env = False
    resp = sess.get(url, timeout=timeout, headers={"User-Agent": "Mozilla/5.0"})
    resp.raise_for_status()
    data = resp.json().get("data", {}).get(sym, {})
    rows = data.get("qfqday") or data.get("day") or []
    if not rows:
        raise ValueError(f"腾讯接口未返回 {sym} 日线数据")

    records = []
    for r in rows:
        # 腾讯日线格式: [date, open, close, high, low, volume, ...]
        if len(r) < 6:
            continue
        records.append({
            "date": str(r[0]),
            "open": float(r[1]),
            "close": float(r[2]),
            "high": float(r[3]),
            "low": float(r[4]),
            "volume": float(r[5]),
            "amount": 0.0,
            "pct_chg": 0.0,
            "turnover": 0.0,
        })
    return _normalize_dataframe(pd.DataFrame(records)).tail(lookback_days).reset_index(drop=True)


def fetch_etf_history(
    code: str,
    lookback_days: int = 120,
    cache_dir: str | Path = "data",
    retries: int = 2,
    retry_delay: float = 1.0,
) -> pd.DataFrame:
    """拉取单只 A 股 ETF 日线数据（优先腾讯直连，备选新浪/东财，失败回退本地缓存）。"""
    cache_path = Path(cache_dir)
    cache_path.mkdir(parents=True, exist_ok=True)
    csv_file = cache_path / f"{code}.csv"

    last_err: Optional[Exception] = None

    # 1. 优先腾讯财经直连（最快、绕过代理、含当日最新收盘）
    for attempt in range(1, retries + 1):
        try:
            df = _fetch_tencent_direct(code, lookback_days=lookback_days)
            df.to_csv(csv_file, index=False, encoding="utf-8-sig")
            return df
        except Exception as exc:  # noqa: BLE001
            last_err = exc
            if attempt < retries:
                time.sleep(retry_delay * attempt)

    # 2. 备选新浪财经 & 东方财富
    try:
        import akshare as ak

        raw = ak.fund_etf_hist_sina(symbol=_market_symbol(code))
        df = _normalize_dataframe(raw).tail(lookback_days).reset_index(drop=True)
        df.to_csv(csv_file, index=False, encoding="utf-8-sig")
        return df
    except Exception as exc:  # noqa: BLE001
        last_err = exc

    try:
        import akshare as ak

        end_date = datetime.now().strftime("%Y%m%d")
        start_date = (datetime.now() - timedelta(days=lookback_days * 2)).strftime("%Y%m%d")
        raw = ak.fund_etf_hist_em(
            symbol=code, period="daily", start_date=start_date, end_date=end_date, adjust="qfq"
        )
        df = _normalize_dataframe(raw).tail(lookback_days).reset_index(drop=True)
        df.to_csv(csv_file, index=False, encoding="utf-8-sig")
        return df
    except Exception as exc:  # noqa: BLE001
        last_err = exc

    if csv_file.exists():
        return pd.read_csv(csv_file)

    raise RuntimeError(f"拉取 ETF {code} 失败且无本地缓存: {last_err}")


def _normalize_dataframe(raw: pd.DataFrame) -> pd.DataFrame:
    col_map = {
        "日期": "date",
        "开盘": "open",
        "最高": "high",
        "最低": "low",
        "收盘": "close",
        "成交量": "volume",
        "成交额": "amount",
        "涨跌幅": "pct_chg",
        "换手率": "turnover",
    }
    df = raw.rename(columns=col_map).copy()
    for col in REQUIRED_COLUMNS:
        if col not in df.columns:
            df[col] = 0.0
    df = df[REQUIRED_COLUMNS]
    df["date"] = pd.to_datetime(df["date"]).dt.strftime("%Y-%m-%d")
    for col in REQUIRED_COLUMNS[1:]:
        df[col] = pd.to_numeric(df[col], errors="coerce").fillna(0.0)
    df = df.sort_values("date").reset_index(drop=True)
    if (df["pct_chg"] == 0).all() and len(df) > 1:
        df["pct_chg"] = (df["close"].pct_change() * 100).fillna(0.0)
    if (df["amount"] == 0).all():
        df["amount"] = df["close"] * df["volume"] * 100
    return df
