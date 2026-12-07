"""权威财经新闻采集与 6 大板块涨跌逻辑归因模块（新浪全球财经 7x24 实时快讯 + Reuters RSS 备选）。"""

from __future__ import annotations

import json
import xml.etree.ElementTree as ET
from typing import Any, Dict, List

import requests


SINA_7X24_URL = "https://zhibo.sina.com.cn/api/zhibo/feed?page=1&page_size=80&zhibo_id=152"
RSS_FEEDS = [
    ("Reuters 路透社", "https://news.google.com/rss/search?q=site:reuters.com+markets+OR+Fed+OR+gold+when:3d&hl=en-US&gl=US&ceid=US:en"),
]


def fetch_macro_news(
    etf_configs: List[Dict[str, Any]],
    timeout: float = 5.0,
    max_per_etf: int = 3,
) -> Dict[str, Any]:
    """拉取全球与国内权威财经快讯并按 6 大 ETF 关键词归类；失败时静默降级。"""
    all_items: List[Dict[str, str]] = []
    seen_titles = set()

    def _add(item: Dict[str, str]) -> None:
        key = item["title"].strip()[:40].lower()
        if key and key not in seen_titles:
            seen_titles.add(key)
            all_items.append(item)

    # 1. 主通道：新浪全球财经 7x24 快讯（实时、免代理、含路透/彭博/美联储/国内宏观）
    for item in _fetch_sina_7x24(timeout=timeout):
        _add(item)

    # 2. 补充通道：Reuters RSS（若本机可直连则自动补充英文原文）
    if len(all_items) < 20:
        for source_label, url in RSS_FEEDS:
            for item in _fetch_rss(url, source_label, timeout=timeout):
                _add(item)

    by_code: Dict[str, List[Dict[str, str]]] = {}
    for cfg in etf_configs:
        code = cfg["code"]
        kws = [k.lower() for k in cfg.get("keywords", [])]
        matched = []
        for item in all_items:
            text = f"{item['title']} {item['source']}".lower()
            if any(kw in text for kw in kws):
                matched.append(item)
            if len(matched) >= max_per_etf:
                break
        by_code[code] = matched

    # 头条优先展示包含宏观关键词（美联储/路透/黄金/AI/消费/国债/红利/纳指）的资讯
    macro_kws = ("路透", "美联储", "黄金", "国债", "降息", "消费", "人工智能", "ai", "纳指", "美股", "芯片", "央行", "cpi", "红利")
    prioritized = [it for it in all_items if any(k in it["title"].lower() for k in macro_kws)]
    headlines = (prioritized + [it for it in all_items if it not in prioritized])[:12]

    return {
        "headlines": headlines,
        "by_code": by_code,
        "total_fetched": len(all_items),
    }


def _fetch_sina_7x24(timeout: float = 5.0) -> List[Dict[str, str]]:
    headers = {"User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36"}
    try:
        resp = requests.get(SINA_7X24_URL, headers=headers, timeout=timeout)
        resp.raise_for_status()
        payload = resp.json()
    except Exception:  # noqa: BLE001
        return []

    feed_list = payload.get("result", {}).get("data", {}).get("feed", {}).get("list", [])
    items: List[Dict[str, str]] = []
    for row in feed_list:
        text = str(row.get("rich_text") or "").strip()
        if not text:
            continue
        link = str(row.get("docurl") or "https://finance.sina.com.cn/7x24/").strip()
        pub_date = str(row.get("create_time") or "").strip()[:16]
        source = "新浪财经(援引路透)" if "路透" in text else "新浪全球财经7x24"
        items.append({
            "title": text[:115] + ("..." if len(text) > 115 else ""),
            "link": link,
            "source": source,
            "pub_date": pub_date,
        })
    return items


def _fetch_rss(url: str, fallback_source: str, timeout: float = 5.0) -> List[Dict[str, str]]:
    headers = {"User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36"}
    try:
        resp = requests.get(url, headers=headers, timeout=timeout)
        resp.raise_for_status()
        xml_bytes = resp.content
    except Exception:  # noqa: BLE001
        return []

    try:
        root = ET.fromstring(xml_bytes)
    except ET.ParseError:
        return []

    items: List[Dict[str, str]] = []
    for node in root.findall(".//item")[:15]:
        title = (node.findtext("title") or "").strip()
        link = (node.findtext("link") or "").strip()
        pub_date = (node.findtext("pubDate") or "").strip()
        source_el = node.find("source")
        source = (source_el.text.strip() if source_el is not None and source_el.text else fallback_source)
        if title and link:
            items.append({
                "title": title,
                "link": link,
                "source": source,
                "pub_date": pub_date[:16],
            })
    return items
