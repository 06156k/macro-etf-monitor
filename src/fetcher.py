"""消费 ETF 行情采集模块（支持 akshare 拉取、重试与本地 CSV 缓存）。"""

from __future__ import annotations

import time
from datetime import datetime, timedelta
from pathlib import Path
from typing import Optional

import pandas as pd


REQUIRED_COLUMNS = ["date", "open", "high", "low", "close", "volume", "amount", "pct_chg", "turnover"]


def _sina_symbol(code: str) -> str:
    return f"sh{code}" if code.startswith(("5", "6")) else f"sz{code}"


def fetch_etf_history(
    code: str,
    lookback_days: int = 120,
    cache_dir: str | Path = "data",
    retries: int = 2,
    retry_delay: float = 1.0,
) -> pd.DataFrame:
    """拉取单只 A 股 ETF 日线数据（优先新浪源，备选东财源，失败回退本地缓存）。"""
    import akshare as ak  # 延迟导入，方便无网络环境下做离线测试

    cache_path = Path(cache_dir)
    cache_path.mkdir(parents=True, exist_ok=True)
    csv_file = cache_path / f"{code}.csv"

    last_err: Optional[Exception] = None
    # 1. 优先新浪财经源（稳定、不易限流）
    for attempt in range(1, retries + 1):
        try:
            raw = ak.fund_etf_hist_sina(symbol=_sina_symbol(code))
            df = _normalize_dataframe(raw).tail(lookback_days).reset_index(drop=True)
            df.to_csv(csv_file, index=False, encoding="utf-8-sig")
            return df
        except Exception as exc:  # noqa: BLE001
            last_err = exc
            if attempt < retries:
                time.sleep(retry_delay * attempt)

    # 2. 备选东方财富源
    end_date = datetime.now().strftime("%Y%m%d")
    start_date = (datetime.now() - timedelta(days=lookback_days * 2)).strftime("%Y%m%d")
    try:
        raw = ak.fund_etf_hist_em(
            symbol=code,
            period="daily",
            start_date=start_date,
            end_date=end_date,
            adjust="qfq",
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
    # 若数据源未提供涨跌幅或成交额，自动补算
    if (df["pct_chg"] == 0).all() and len(df) > 1:
        df["pct_chg"] = (df["close"].pct_change() * 100).fillna(0.0)
    if (df["amount"] == 0).all():
        df["amount"] = df["close"] * df["volume"]
    return df
