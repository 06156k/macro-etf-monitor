"""高信噪比全球宏观财经新闻筛选与板块归因模块（Reuters 路透社 + Bloomberg/FT + 国内宏观政策）。"""

from __future__ import annotations

import re
import xml.etree.ElementTree as ET
from typing import Any, Dict, List, Tuple

import requests


# 一手国际顶级财经媒体（通过 Google News RSS 精准定向检索）
INTL_RSS_FEEDS = [
    ("Reuters 路透社", "https://news.google.com/rss/search?q=site:reuters.com+(Fed+OR+inflation+OR+gold+OR+Nasdaq+OR+China+economy+OR+treasury)+when:3d&hl=en-US&gl=US&ceid=US:en"),
    ("Bloomberg/FT", "https://news.google.com/rss/search?q=(site:bloomberg.com+OR+site:ft.com)+(Fed+OR+rates+OR+gold+OR+AI+OR+China+OR+bonds)+when:3d&hl=en-US&gl=US&ceid=US:en"),
]

# 国内宏观政策补充（仅取宏观政策与商品债汇频道，不拉个股杂讯）
SINA_CHANNELS = [
    ("国内宏观", "https://zhibo.sina.com.cn/api/zhibo/feed?page=1&page_size=60&zhibo_id=152&tag_id=1"),
    ("商品债汇", "https://zhibo.sina.com.cn/api/zhibo/feed?page=1&page_size=60&zhibo_id=152&tag_id=6"),
]

# 严格噪音黑名单
NOISE_PATTERNS = (
    "*st", "公告", "减持", "增持", "回购", "中标", "问询函", "互动平台", "龙虎榜",
    "涨停", "跌停", "股权划转", "实控人", "控股股东", "董事会", "监事会", "聘任",
    "国家标准", "新国标", "标准物质", "防滑性", "春运", "领导干部会议", "人事任免",
    "短线走低", "短线走高", "短线拉升", "短线跳水", "集体高开", "集体低开", "午盘", "收评",
    "净买入", "净卖出", "成交额突破", "主力资金", "大宗交易", "新股申购",
)

# 高价值中英文宏观事件白名单与权重
MACRO_WEIGHTS: List[Tuple[str, int, str]] = [
    # 英文国际宏观关键词（Reuters / Bloomberg / FT）
    ("fed", 9, "美联储货币政策风向，直接影响纳指、黄金与全球利率"),
    ("powell", 9, "美联储主席表态，牵动全球降息/加息预期"),
    ("payroll", 8, "美国非农就业数据，决定美联储利率路径"),
    ("inflation", 8, "全球通胀趋势，影响利率、黄金与股市估值"),
    ("cpi", 8, "通胀核心指标，影响利率与消费/黄金"),
    ("rate cut", 9, "降息预期升温，通常利好黄金、国债与科技股"),
    ("rate hike", 9, "加息预期升温，通常压制科技估值与黄金"),
    ("treasury", 8, "美债收益率变化，全球资产定价之锚"),
    ("yield", 7, "债券收益率异动，牵动股债跷跷板"),
    ("gold", 8, "黄金/避险主线动态，直接关联黄金ETF"),
    ("bullion", 8, "贵金属与央行购金主线"),
    ("tariff", 8, "关税与贸易政策冲击，影响美股、A股与避险黄金"),
    ("nvidia", 7, "全球AI算力风向标，联动纳指与科技50"),
    ("nasdaq", 7, "美股科技风向，直接对应纳指ETF"),
    ("china", 6, "海外机构对中国宏观与政策的最新定价"),
    ("stimulus", 8, "宏观刺激政策预期，催化顺周期与消费板块"),
    ("pboc", 8, "中国央行货币政策信号，影响国债与A股流动性"),
    ("boj", 7, "日本央行加息/汇率风险，影响全球套息交易与美股"),
    # 中文宏观关键词
    ("政治局", 10, "国内顶层定调，直接影响A股整体与消费/科技预期"),
    ("中央经济工作", 10, "年度宏观政策总纲，决定财政与货币力度"),
    ("美联储", 9, "全球流动性总开关，影响纳指、黄金与美债"),
    ("非农", 8, "美国就业核心数据，影响美联储利率路径"),
    ("降息", 8, "宽松货币信号，通常利好黄金、国债与科技成长"),
    ("降准", 8, "国内释放流动性，利好债市与A股风险偏好"),
    ("财政部", 8, "财政发力/发债/补贴政策核心来源"),
    ("特别国债", 8, "影响国债供给与内需刺激力度"),
    ("社保基金", 8, "长期增量资金入市信号，利好红利低波与核心权益"),
    ("促消费", 8, "直接催化消费ETF基本面预期"),
    ("以旧换新", 8, "消费补贴核心抓手，直接关联消费板块"),
    ("关税", 8, "贸易与通胀冲击，直接影响美股、A股与避险黄金"),
    ("央行", 7, "货币政策与流动性风向标"),
    ("黄金", 7, "避险与贵金属主线动态"),
    ("人工智能", 6, "科技主线核心叙事"),
    ("半导体", 6, "科技周期核心链条"),
    ("高盛", 5, "顶级投行宏观研判"),
    ("中金", 4, "国内头部机构宏观研判"),
]


def fetch_macro_news(
    etf_configs: List[Dict[str, Any]],
    timeout: float = 6.0,
    max_per_etf: int = 2,
) -> Dict[str, Any]:
    """拉取 Reuters/Bloomberg/FT 一手国际宏观新闻 + 国内核心政策快讯，严滤噪音。"""
    intl_items: List[Tuple[int, Dict[str, str]]] = []
    cn_items: List[Tuple[int, Dict[str, str]]] = []
    seen_titles = set()

    def _process(raw_item: Dict[str, str], bucket: List[Tuple[int, Dict[str, str]]], min_score: int) -> None:
        title = raw_item["title"]
        key = re.sub(r"\s+", "", title)[:35].lower()
        if not key or key in seen_titles or _is_noise(title):
            return
        importance, reason = _score_macro_importance(title)
        if importance < min_score:
            return
        seen_titles.add(key)
        raw_item["importance"] = str(importance)
        raw_item["reason"] = reason
        bucket.append((importance, raw_item))

    # 1. 一手国际顶级媒体（Reuters / Bloomberg / FT）
    for label, url in INTL_RSS_FEEDS:
        for item in _fetch_rss(url, label, timeout=timeout):
            _process(item, intl_items, min_score=6)

    # 2. 国内核心宏观政策
    for channel_name, url in SINA_CHANNELS:
        for item in _fetch_sina_channel(url, channel_name, timeout=timeout):
            _process(item, cn_items, min_score=8)

    intl_items.sort(key=lambda x: x[0], reverse=True)
    cn_items.sort(key=lambda x: x[0], reverse=True)

    # 头条强制均衡配比：前 9 条国际一手媒体 + 前 9 条国内高价值宏观
    top_intl = [it for _, it in intl_items[:9]]
    top_cn = [it for _, it in cn_items[:9]]
    headlines: List[Dict[str, str]] = []
    for a, b in zip(top_intl, top_cn):
        headlines.extend([a, b])
    if len(top_intl) > len(top_cn):
        headlines.extend(top_intl[len(top_cn):])
    elif len(top_cn) > len(top_intl):
        headlines.extend(top_cn[len(top_intl):])

    all_quality = [it for _, it in intl_items] + [it for _, it in cn_items]

    by_code: Dict[str, List[Dict[str, str]]] = {}
    for cfg in etf_configs:
        code = cfg["code"]
        kws = cfg.get("keywords", [])
        matched = []
        for item in all_quality:
            text = f"{item['title']} {item.get('orig_title', '')} {item['reason']}"
            if any(_keyword_match(kw, text) for kw in kws):
                matched.append(item)
            if len(matched) >= max_per_etf:
                break
        by_code[code] = matched

    final_headlines = headlines[:18]
    # 一次性合并批量翻译所有展示的英文国际标题（1 次请求 < 1 秒，替代逐条串行请求）
    all_to_translate = list(final_headlines)
    for items_list in by_code.values():
        all_to_translate.extend(items_list)
    _translate_items_to_zh(all_to_translate, timeout=timeout)

    return {
        "headlines": final_headlines,
        "by_code": by_code,
        "total_fetched": len(all_quality),
    }


def _needs_translation(text: str) -> bool:
    """若标题几乎不含中文字符，则判定为英文新闻需要翻译。"""
    return not bool(re.search(r"[\u4e00-\u9fff]", text))


def _translate_items_to_zh(items: List[Dict[str, str]], timeout: float = 5.0) -> None:
    unique_en: List[str] = []
    seen = set()
    for item in items:
        t = item.get("title", "")
        if t and _needs_translation(t) and t not in seen:
            seen.add(t)
            unique_en.append(t)
    if not unique_en:
        return

    # 合并为一次请求批量翻译，按行拆分映射
    joined = "\n".join(unique_en)
    translated_all = _translate_en_to_zh(joined, timeout=timeout)
    if not translated_all:
        return
    zh_lines = [line.strip() for line in translated_all.splitlines() if line.strip()]
    if len(zh_lines) != len(unique_en):
        return
    mapping = dict(zip(unique_en, zh_lines))
    for item in items:
        t = item.get("title", "")
        if t in mapping:
            item["orig_title"] = t
            item["title"] = mapping[t]


def _translate_en_to_zh(text: str, timeout: float = 5.0) -> str:
    try:
        resp = requests.get(
            "https://translate.googleapis.com/translate_a/single",
            params={"client": "gtx", "sl": "en", "tl": "zh-CN", "dt": "t", "q": text},
            timeout=timeout,
        )
        resp.raise_for_status()
        data = resp.json()
        return "".join(seg[0] for seg in data[0] if seg and seg[0]).strip()
    except Exception:  # noqa: BLE001
        return ""


def _is_noise(text: str) -> bool:
    low = text.lower()
    return any(p in low for p in NOISE_PATTERNS)


def _keyword_match(kw: str, text: str) -> bool:
    """英文关键词按完整单词边界匹配（防止 'ai' 误匹配 said/gain），中文直接包含匹配。"""
    if re.fullmatch(r"[A-Za-z0-9\s]+", kw):
        return bool(re.search(rf"\b{re.escape(kw)}\b", text, flags=re.I))
    return kw.lower() in text.lower()


def _score_macro_importance(text: str) -> Tuple[int, str]:
    score = 0
    best_reason = ""
    best_w = 0
    for kw, w, reason in MACRO_WEIGHTS:
        if _keyword_match(kw, text):
            score += w
            if w > best_w:
                best_w = w
                best_reason = reason
    return score, best_reason


def _fetch_rss(url: str, fallback_source: str, timeout: float = 6.0) -> List[Dict[str, str]]:
    headers = {"User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36"}
    try:
        resp = requests.get(url, headers=headers, timeout=timeout)
        resp.raise_for_status()
        root = ET.fromstring(resp.content)
    except Exception:  # noqa: BLE001
        return []

    items: List[Dict[str, str]] = []
    for node in root.findall(".//item")[:25]:
        title = (node.findtext("title") or "").strip()
        link = (node.findtext("link") or "").strip()
        pub_date = (node.findtext("pubDate") or "").strip()[:16]
        source_el = node.find("source")
        raw_source = (source_el.text.strip() if source_el is not None and source_el.text else fallback_source)
        source = re.sub(r"\.com$", "", raw_source, flags=re.I)
        # 去掉 Google News 标题尾部重复的 " - Reuters / Bloomberg.com / Financial Times"
        clean_title = re.sub(r"\s+-\s+[^-]+$", "", title).strip() if " - " in title else title
        if clean_title and link:
            items.append({
                "title": clean_title,
                "link": link,
                "source": source,
                "pub_date": pub_date,
            })
    return items


def _fetch_sina_channel(url: str, channel_name: str, timeout: float = 5.0) -> List[Dict[str, str]]:
    headers = {"User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36"}
    try:
        sess = requests.Session()
        sess.trust_env = False
        resp = sess.get(url, headers=headers, timeout=timeout)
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
        source = f"{channel_name}·援引路透" if "路透" in text else channel_name
        items.append({
            "title": text[:115] + ("..." if len(text) > 115 else ""),
            "link": link,
            "source": source,
            "pub_date": pub_date,
        })
    return items
