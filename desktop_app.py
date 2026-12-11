"""全球宏观对冲 ETF 决策助手 — 原生 macOS 桌面软件入口 (pywebview)。"""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path
from typing import Any, Dict

import webview
import yaml

PROJECT_DIR = Path(__file__).resolve().parent
os.chdir(PROJECT_DIR)

from main import run as run_pipeline  # noqa: E402

CONFIG_FILE = PROJECT_DIR / "config.yaml"
STATE_FILE = PROJECT_DIR / "data" / "user_state.json"
LATEST_HTML = PROJECT_DIR / "reports" / "latest.html"


class DesktopAPI:
    """暴露给前端页面的原生桌面能力接口 (window.pywebview.api)。"""

    def __init__(self) -> None:
        self._window = None

    def attach(self, window: webview.Window) -> None:
        self._window = window

    def refresh_data(self) -> Dict[str, Any]:
        """重新拉取 6 只 ETF 最新收盘行情、近 10 日趋势与国际财经新闻，并原地刷新窗口。"""
        try:
            run_pipeline(CONFIG_FILE)
            if self._window is not None and LATEST_HTML.exists():
                self._window.load_url(LATEST_HTML.as_uri())
            return {"ok": True, "message": "已刷新最新行情与国际财经头条！"}
        except Exception as exc:  # noqa: BLE001
            return {"ok": False, "message": f"刷新失败：{exc}"}

    def load_user_state(self) -> Dict[str, Any]:
        """读取永久保存在本机的模拟仓位与历史复盘日记。"""
        if not STATE_FILE.exists():
            return {"sim_pos": {}, "diaries": {}}
        try:
            return json.loads(STATE_FILE.read_text(encoding="utf-8"))
        except Exception:  # noqa: BLE001
            return {"sim_pos": {}, "diaries": {}}

    def save_user_state(self, state: Dict[str, Any]) -> Dict[str, Any]:
        """将模拟仓位与复盘日记永久写入 data/user_state.json。"""
        try:
            STATE_FILE.parent.mkdir(parents=True, exist_ok=True)
            STATE_FILE.write_text(
                json.dumps(state, ensure_ascii=False, indent=2),
                encoding="utf-8",
            )
            return {"ok": True}
        except Exception as exc:  # noqa: BLE001
            return {"ok": False, "message": str(exc)}

    def get_config(self) -> Dict[str, Any]:
        """读取 config.yaml 供软件内可视化编辑。"""
        cfg = yaml.safe_load(CONFIG_FILE.read_text(encoding="utf-8"))
        return {
            "rebalance_threshold": int(cfg.get("rebalance_threshold", 10)),
            "etfs": [
                {
                    "code": str(e["code"]),
                    "name": str(e["name"]),
                    "role": str(e.get("role", "核心资产")),
                    "category": str(e.get("category", "offense")),
                    "max_weight": int(e.get("max_weight", 35)),
                    "qdii": bool(e.get("qdii", False)),
                    "note": str(e.get("note", "")),
                    "keywords": list(e.get("keywords", [])),
                }
                for e in cfg.get("etfs", [])
            ],
        }

    def save_config(self, new_cfg: Dict[str, Any]) -> Dict[str, Any]:
        """保存修改后的标的池与仓位上限到 config.yaml。"""
        try:
            etfs = new_cfg.get("etfs", [])
            if not etfs:
                return {"ok": False, "message": "至少需要保留 1 只监控标的"}
            cfg = yaml.safe_load(CONFIG_FILE.read_text(encoding="utf-8"))
            cfg["rebalance_threshold"] = int(new_cfg.get("rebalance_threshold", 10))
            cfg["etfs"] = etfs
            CONFIG_FILE.write_text(
                yaml.safe_dump(cfg, allow_unicode=True, sort_keys=False),
                encoding="utf-8",
            )
            return {"ok": True, "message": "配置已保存，点击刷新即可按新标的池重算！"}
        except Exception as exc:  # noqa: BLE001
            return {"ok": False, "message": f"保存失败：{exc}"}

    def open_external_url(self, url: str) -> None:
        """用系统默认浏览器打开财经新闻原文链接，不离开软件主界面。"""
        if url.startswith(("http://", "https://")):
            subprocess.Popen(["open", url])


def main() -> None:
    if not LATEST_HTML.exists():
        run_pipeline(CONFIG_FILE)

    api = DesktopAPI()
    window = webview.create_window(
        title="全球宏观对冲 ETF 决策助手",
        url=LATEST_HTML.as_uri(),
        js_api=api,
        width=1320,
        height=880,
        min_size=(960, 660),
        background_color="#070b14",
    )
    api.attach(window)
    webview.start(debug=False)


if __name__ == "__main__":
    main()
