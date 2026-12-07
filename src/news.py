"""高信噪比全球宏观财经新闻筛选与板块归因模块（严滤个股与盘面噪音，只留能影响中期趋势的大事）。"""

from __future__ import annotations

import re
from typing import Any, Dict, List, Tuple

import requests


# 新浪财经 7x24 分频道接口：tag_id=1(宏观) / 3(国际) / 6(期货商品与债汇)
SINA_CHANNELS = [
    ("宏观政策", "https://zhibo.sina.com.cn/api/zhibo/feed?page=1&page_size=100&zhibo_id=152&tag_id=1"),
    ("全球市场", "https://zhibo.sina.com.cn/api/zhibo/feed?page=1&page_size=100&zhibo_id=152&tag_id=3"),
    ("商品债汇", "https://zhibo.sina.com.cn/api/zhibo/feed?page=1&page_size=100&zhibo_id=152&tag_id=6"),
]

# 严格噪音黑名单：个股公告、琐碎国标、纯盘面复读机一律剔除
NOISE_PATTERNS = (
    "*st", "公告", "减持", "增持", "回购", "中标", "问询函", "互动平台", "龙虎榜",
    "涨停", "跌停", "股权划转", "实控人", "控股股东", "董事会", "监事会", "聘任",
    "国家标准", "新国标", "标准物质", "防滑性", "春运", "领导干部会议", "人事任免",
    "短线走低", "短线走高", "短线拉升", "短线跳水", "集体高开", "集体低开", "午盘", "收评",
    "净买入", "净卖出", "成交额突破", "主力资金", "大宗交易", "新股申购",
)

# 高价值宏观事件白名单与权重（宁缺毋滥，只留真正影响几周~几个月趋势的大事）
MACRO_WEIGHTS: List[Tuple[str, int, str]] = [
    ("政治局", 10, "国内顶层定调，直接影响A股整体与消费/科技预期"),
    ("中央经济工作", 10, "年度宏观政策总纲，决定财政与货币力度"),
    ("美联储", 9, "全球流动性总开关，影响纳指、黄金与美债"),
    ("鲍威尔", 9, "美联储主席表态，直接牵动降息预期"),
    ("非农", 8, "美国就业核心数据，影响美联储降息节奏"),
    ("pce", 8, "美联储最看重的通胀指标"),
    ("cpi", 7, "通胀核心指标，影响利率与消费/黄金"),
    ("降息", 8, "宽松货币信号，通常利好黄金、国债与科技成长"),
    ("降准", 8, "国内释放流动性，利好债市与A股风险偏好"),
    ("央行", 7, "货币政策与流动性风向标"),
    ("财政部", 8, "财政发力/发债/补贴政策核心来源"),
    ("特别国债", 8, "影响国债供给与内需刺激力度"),
    ("社保基金", 8, "长期增量资金入市信号，利好红利低波与核心权益"),
    ("促消费", 8, "直接催化消费ETF基本面预期"),
    ("以旧换新", 8, "消费补贴核心抓手，直接关联消费板块"),
    ("社零", 7, "国内消费景气度核心数据"),
    ("关税", 8, "贸易与通胀冲击，直接影响美股、A股与避险黄金"),
    ("制裁", 7, "地缘与供应链冲击，利好黄金避险或国产替代"),
    ("英伟达", 7, "全球AI算力风向标，联动纳指与A股科技50"),
    ("openai", 7, "全球AI产业迭代核心事件"),
    ("半导体", 6, "科技周期核心链条，联动科技50与纳指"),
    ("人工智能", 6, "科技主线核心叙事"),
    ("美债收益率", 8, "全球资产定价之锚，牵动纳指与黄金"),
    ("购金", 8, "各国央行购金是黄金长期牛市硬支撑"),
    ("黄金储备", 8, "央行黄金储备变化，决定黄金中长期底座"),
    ("地缘", 7, "冲突升温直接驱动黄金与国债避险"),
    ("路透", 5, "国际权威媒体信源"),
    ("彭博", 5, "国际权威媒体信源"),
    ("高盛", 4, "顶级投行宏观研判"),
    ("摩根", 4, "顶级投行宏观研判"),
]


def fetch_macro_news(
    etf_configs: List[Dict[str, Any]],
    timeout: float = 5.0,
    max_per_etf: int = 2,
) -> Dict[str, Any]:
    """拉取并严格筛选高价值宏观新闻（剔除个股与盘面噪音），按 6 大板块精准归因。"""
    scored_items: List[Tuple[int, Dict[str, str]]] = []
    seen_titles = set()

    for channel_name, url in SINA_CHANNELS:
        for raw_item in _fetch_sina_channel(url, channel_name, timeout=timeout):
            title = raw_item["title"]
            key = re.sub(r"\s+", "", title)[:35].lower()
            if not key or key in seen_titles:
                continue
            if _is_noise(title):
                continue

            importance, reason = _score_macro_importance(title)
            if importance < 6:
                continue

            seen_titles.add(key)
            raw_item["importance"] = str(importance)
            raw_item["reason"] = reason
            scored_items.append((importance, raw_item))

    # 按宏观重要性从高到低排序，宁缺毋滥
    scored_items.sort(key=lambda x: x[0], reverse=True)
    quality_items = [it for _, it in scored_items]

    # 按 6 大 ETF 关键词归类
    by_code: Dict[str, List[Dict[str, str]]] = {}
    for cfg in etf_configs:
        code = cfg["code"]
        kws = [k.lower() for k in cfg.get("keywords", [])]
        matched = []
        for item in quality_items:
            text = f"{item['title']} {item['reason']}".lower()
            if any(kw in text for kw in kws):
                matched.append(item)
            if len(matched) >= max_per_etf:
                break
        by_code[code] = matched

    return {
        "headlines": quality_items[:10],
        "by_code": by_code,
        "total_fetched": len(quality_items),
    }


def _is_noise(text: str) -> bool:
    low = text.lower()
    return any(p in low for p in NOISE_PATTERNS)


def _score_macro_importance(text: str) -> Tuple[int, str]:
    low = text.lower()
    score = 0
    best_reason = ""
    best_w = 0
    for kw, w, reason in MACRO_WEIGHTS:
        if kw in low:
            score += w
            if w > best_w:
                best_w = w
                best_reason = reason
    return score, best_reason


def _fetch_sina_channel(url: str, channel_name: str, timeout: float = 5.0) -> List[Dict[str, str]]:
    headers = {"User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36"}
    try:
        resp = requests.get(url, headers=headers, timeout=timeout)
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
        source = f"{channel_name}·援引路透" if "路透" in text else f"新浪{channel_name}"
        items.append({
            "title": text[:120] + ("..." if len(text) > 120 else ""),
            "link": link,
            "source": source,
            "pub_date": pub_date,
        })
    return items
