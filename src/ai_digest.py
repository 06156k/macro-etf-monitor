"""AI 宏观精读引擎：调用 DeepSeek API 将碎片国际/国内新闻提炼为免跳外链的 4 张精读卡。"""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any, Dict, List, Optional

import requests


DEEPSEEK_API_URL = "https://api.deepseek.com/chat/completions"


def _load_api_key() -> str:
    """优先从环境变量读取（GitHub Actions Secrets），本地备选读取被 .gitignore 忽略的 .env。"""
    key = os.environ.get("DEEPSEEK_API_KEY", "").strip()
    if key:
        return key
    env_file = Path(__file__).resolve().parent.parent / ".env"
    if env_file.exists():
        for line in env_file.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if line.startswith("DEEPSEEK_API_KEY="):
                return line.split("=", 1)[1].strip().strip('"').strip("'")
    return ""


def generate_ai_macro_digest(
    results: List[Dict[str, Any]],
    news_data: Dict[str, Any],
    timeout: float = 25.0,
) -> Optional[Dict[str, Any]]:
    """调用 DeepSeek 将当日权威新闻提炼为 3-4 张小白一分钟看懂的宏观精读卡。"""
    api_key = _load_api_key()
    if not api_key:
        return None

    headlines = news_data.get("headlines", [])
    if not headlines:
        return None

    etf_brief = "\n".join(
        f"- {r['name']}({r['code']}, {r['role']}): 日涨跌 {r['pct_chg']:+.2f}%, 20日动量 {r['mom_20']:+.1f}%, 建议仓位 {r['target_weight']}%"
        for r in results
    )
    news_brief = "\n".join(
        f"{i + 1}. [{h['source']}] {h['title']}"
        for i, h in enumerate(headlines[:12])
    )

    prompt = f"""你是一位面向投资小白的资深全球宏观策略师。请根据以下 6 只宏观对冲 ETF 的最新表现和今日权威财经快讯，提炼出今日最值得关注的 3 到 4 件宏观大事，帮助用户不用点开英文外链就能在 30 秒内看懂今日市场涨跌的底层逻辑。

【今日6只ETF状态】
{etf_brief}

【今日权威财经快讯】
{news_brief}

请严格按以下 JSON 格式输出（不要输出任何多余文字或 Markdown 代码块标记）：
{{
  "one_line_summary": "一句话概括今天全球宏观主线（35字以内，大白话）",
  "cards": [
    {{
      "title": "精炼中文事件标题（18字以内）",
      "source_hint": "信源简写（如：路透/彭博 或 国内宏观）",
      "what_happened": "用2句大白话讲透到底发生了什么（60-90字，完整可读，不留悬念）",
      "macro_logic": "1句话讲清楚宏观传导链条（如：降息预期降温 → 美债收益率上行 → 压制高估值科技股）",
      "impacts": [
        {{"etf": "纳指ETF", "direction": "利空"}},
        {{"etf": "30年国债ETF", "direction": "利好"}}
      ]
    }}
  ]
}}

要求：
1. impacts 中的 etf 必须严格从以下 6 个名称中选择：纳指ETF、科技50ETF、消费ETF、红利低波ETF、黄金ETF、30年国债ETF。
2. direction 只能是 "利好"、"利空" 或 "中性"。
3. 严禁编造快讯里没有提及的虚假数据，客观分析即可，不构成投资建议。"""

    try:
        sess = requests.Session()
        sess.trust_env = False  # 国内直连 api.deepseek.com 更稳更快
        resp = sess.post(
            DEEPSEEK_API_URL,
            headers={
                "Authorization": f"Bearer {api_key}",
                "Content-Type": "application/json",
            },
            json={
                "model": "deepseek-chat",
                "messages": [
                    {"role": "system", "content": "你是严谨客观的宏观策略助手，只输出合法 JSON。"},
                    {"role": "user", "content": prompt},
                ],
                "temperature": 0.3,
                "response_format": {"type": "json_object"},
            },
            timeout=timeout,
        )
        resp.raise_for_status()
        content = resp.json()["choices"][0]["message"]["content"]
        parsed = json.loads(content)
        if isinstance(parsed, dict) and parsed.get("cards"):
            return parsed
    except Exception:  # noqa: BLE001
        return None
    return None
