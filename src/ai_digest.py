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
        for i, h in enumerate(headlines[:18])
    )

    prompt = f"""你是一位面向投资小白的资深全球宏观基金经理兼导师。请根据以下 6 只宏观对冲 ETF 的最新表现和今日权威财经快讯，撰写一份**内容扎实、逻辑透彻、无需点击外链就能看懂全局**的今日宏观深度精读。

【今日6只ETF状态】
{etf_brief}

【今日权威财经快讯】
{news_brief}

请严格按以下 JSON 格式输出（不要输出任何多余文字或 Markdown 代码块标记）：
{{
  "one_line_summary": "一段 140-200 字的今日宏观全景总评：把海外（美联储/美债/汇率/美股）与国内（政策/消费/科技/债市）的主线串成一个连贯故事，解释为什么今天市场呈现这种分化。",
  "bull_bear_debate": {{
    "bull_points": [
      "看多研究员观点1（40-65字：当前市场最硬的上涨催化或资金支撑是什么）",
      "看多研究员观点2（40-65字：哪类资产具备顺势盈利的宏观护城河）"
    ],
    "bear_points": [
      "看空研究员泼冷水1（40-65字：当前最容易被忽视的下跌风险或反转隐患是什么）",
      "看空研究员泼冷水2（40-65字：如果追高或重仓可能踩什么坑）"
    ],
    "risk_verdict": "风控经理一句话裁决（40-65字：综合多空双方，给小白最克制的一句仓位纪律建议）"
  }},
  "cards": [
    {{
      "title": "精炼中文事件标题（22字以内）",
      "source_hint": "信源简写（如：路透 / 彭博 / 国内宏观）",
      "what_happened": "130-200 字的完整事件脉络：讲清楚谁发声了、核心数据或政策细节是什么、市场当下是怎么反应的，让读者不点开原文也能彻底看懂。",
      "macro_logic": "60-100 字的宏观传导逻辑：拆解从宏观事件 → 资金/利率/盈利预期 → 对应资产价格的完整因果链条。",
      "watch_point": "40-60 字的小白实操观察点：告诉用户接下来几天应该盯什么具体信号或指标（如某个数据公布、20日生命线得失等），帮助其建立框架。",
      "impacts": [
        {{"etf": "纳指ETF", "direction": "利空"}},
        {{"etf": "30年国债ETF", "direction": "利好"}}
      ]
    }}
  ]
}}

要求：
1. cards 生成 **4 到 5 张**，尽量覆盖美股/美联储、A股政策与消费、科技/AI、黄金/汇率/地缘、国债/红利防守等不同维度。
2. impacts 中的 etf 必须严格从以下 6 个名称中选择：纳指ETF、科技50ETF、消费ETF、红利低波ETF、黄金ETF、30年国债ETF。
3. direction 只能是 "利好"、"利空" 或 "中性"。
4. 语言通俗专业、有血有肉，严禁编造快讯里没有提及的虚假数据，不构成投资建议。"""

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
                    {"role": "system", "content": "你是严谨客观、善于给小白讲透宏观逻辑的资深基金经理，只输出合法 JSON。"},
                    {"role": "user", "content": prompt},
                ],
                "temperature": 0.35,
                "max_tokens": 2400,
                "response_format": {"type": "json_object"},
            },
            timeout=90.0,
        )
        resp.raise_for_status()
        content = resp.json()["choices"][0]["message"]["content"]
        parsed = json.loads(content)
        if isinstance(parsed, dict) and parsed.get("cards"):
            return parsed
    except Exception:  # noqa: BLE001
        return None
    return None
