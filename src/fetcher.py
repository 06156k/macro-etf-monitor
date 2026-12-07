"""消费 ETF 行情采集模块（支持 akshare 拉取、重试与本地 CSV 缓存）。"""

from __future__ import annotations

import time
from datetime import datetime, timedelta
from pathlib import Path
from typing import Optional

import pandas as pd


REQUIRED_COLUMNS = ["date", "open", "high", "low", "close", "volume", "amount", "pct_chg", "turnover"]


def fetch_etf_history(
    code: str,
    lookback_days: int = 120,
    cache_dir: str | Path = "data",
    retries: int = 3,
    retry_delay: float = 1.5,
) -> pd.DataFrame:
    """拉取单只 A 股 ETF 日线数据，失败时自动回退到本地缓存。"""
    import akshare as ak  # 延迟导入，方便无网络环境下做离线测试

    cache_path = Path(cache_dir)
    cache_path.mkdir(parents=True, exist_ok=True)
    csv_file = cache_path / f"{code}.csv"

    end_date = datetime.now().strftime("%Y%m%d")
    start_date = (datetime.now() - timedelta(days=lookback_days * 2)).strftime("%Y%m%d")

    last_err: Optional[Exception] = None
    for attempt in range(1, retries + 1):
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
            if attempt < retries:
                time.sleep(retry_delay * attempt)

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
    return df.sort_values("date").reset_index(drop=True)
