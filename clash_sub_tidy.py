#!/usr/bin/env python3
"""clash-sub-tidy —— 整理 Clash 订阅：去重、统计、脱敏导出。

用法:
    python3 clash_sub_tidy.py stats    sub.yaml [--json]
    python3 clash_sub_tidy.py dedupe   sub.yaml -o clean.yaml
    python3 clash_sub_tidy.py sanitize sub.yaml -o safe.yaml

依赖: PyYAML  (pip install pyyaml)
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from collections import Counter
from pathlib import Path
from typing import Any

try:
    import yaml
except ImportError:  # pragma: no cover
    sys.exit("缺少依赖: pip install pyyaml")

REGION_KEYWORDS = [
    ("HK", ["香港", "hongkong", "hong kong", "hk"]),
    ("TW", ["台湾", "台灣", "taiwan", "tw"]),
    ("JP", ["日本", "japan", "jp", "东京", "大阪"]),
    ("SG", ["新加坡", "singapore", "sg"]),
    ("KR", ["韩国", "韓國", "korea", "kr", "首尔"]),
    ("US", ["美国", "美國", "united states", "usa", "us"]),
    ("UK", ["英国", "英國", "united kingdom", "uk"]),
]

SECRET_KEYS = {"server", "port", "uuid", "password", "psk", "sni", "servername", "host"}
PLACEHOLDERS = {
    "server": "203.0.113.1",
    "port": 443,
    "uuid": "00000000-0000-4000-8000-000000000000",
    "password": "REDACTED",
    "psk": "REDACTED",
    "sni": "example.com",
    "servername": "example.com",
    "host": "example.com",
}


def load_config(path: Path) -> dict[str, Any]:
    try:
        data = yaml.safe_load(path.read_text(encoding="utf-8"))
    except yaml.YAMLError as exc:
        sys.exit(f"YAML 解析失败: {exc}")
    if not isinstance(data, dict):
        sys.exit("这个文件看起来不是 Clash 配置 (顶层不是映射)")
    return data


def proxies_of(cfg: dict[str, Any]) -> list[dict[str, Any]]:
    proxies = cfg.get("proxies") or []
    return [p for p in proxies if isinstance(p, dict)]


def region_of(name: str) -> str:
    low = name.lower()
    for code, words in REGION_KEYWORDS:
        if any(w in low for w in words):
            return code
    return "??"


def identity(proxy: dict[str, Any]) -> tuple:
    """与名字无关的节点身份, 用来判断两个节点是不是同一条线路。"""
    return (
        proxy.get("type"),
        str(proxy.get("server", "")).strip().lower(),
        proxy.get("port"),
        proxy.get("uuid") or proxy.get("password") or proxy.get("psk"),
    )


def dedupe(proxies: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], int]:
    seen: set[tuple] = set()
    kept: list[dict[str, Any]] = []
    for p in proxies:
        key = identity(p)
        if key in seen:
            continue
        seen.add(key)
        kept.append(p)
    return kept, len(proxies) - len(kept)


def sanitize_proxy(proxy: dict[str, Any]) -> dict[str, Any]:
    out = {}
    for k, v in proxy.items():
        if k in SECRET_KEYS and k in PLACEHOLDERS:
            out[k] = PLACEHOLDERS[k]
        else:
            out[k] = v
    return out


def build_stats(cfg: dict[str, Any]) -> dict[str, Any]:
    proxies = proxies_of(cfg)
    _, removed = dedupe(proxies)
    by_type = Counter(str(p.get("type", "?")) for p in proxies)
    by_region = Counter(region_of(str(p.get("name", ""))) for p in proxies)
    return {
        "proxies": len(proxies),
        "duplicates": removed,
        "unique": len(proxies) - removed,
        "groups": len(cfg.get("proxy-groups") or []),
        "rules": len(cfg.get("rules") or []),
        "by_type": dict(by_type.most_common()),
        "by_region": dict(by_region.most_common()),
    }


def cmd_stats(args: argparse.Namespace) -> int:
    stats = build_stats(load_config(Path(args.file)))
    if args.json:
        print(json.dumps(stats, ensure_ascii=False, indent=2))
        return 0
    print(f"节点总数   {stats['proxies']}")
    print(f"重复节点   {stats['duplicates']}")
    print(f"去重后     {stats['unique']}")
    print(f"策略组     {stats['groups']}")
    print(f"规则数     {stats['rules']}")
    print("按类型     " + ", ".join(f"{k}×{v}" for k, v in stats["by_type"].items()))
    print("按地区     " + ", ".join(f"{k}×{v}" for k, v in stats["by_region"].items()))
    return 0


def cmd_dedupe(args: argparse.Namespace) -> int:
    cfg = load_config(Path(args.file))
    kept, removed = dedupe(proxies_of(cfg))
    cfg["proxies"] = kept
    Path(args.out).write_text(
        yaml.safe_dump(cfg, allow_unicode=True, sort_keys=False, width=4096),
        encoding="utf-8",
    )
    print(f"去重完成: {len(kept) + removed} → {len(kept)} 个节点, 已写入 {args.out}")
    return 0


def cmd_sanitize(args: argparse.Namespace) -> int:
    cfg = load_config(Path(args.file))
    cfg["proxies"] = [sanitize_proxy(p) for p in proxies_of(cfg)]
    text = yaml.safe_dump(cfg, allow_unicode=True, sort_keys=False, width=4096)
    text = re.sub(
        r"[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}",
        PLACEHOLDERS["uuid"],
        text,
    )
    Path(args.out).write_text(text, encoding="utf-8")
    print(f"已脱敏 {len(cfg['proxies'])} 个节点, 写入 {args.out} (可安全分享)")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="clash-sub-tidy",
        description="整理 Clash 订阅: 去重 / 统计 / 脱敏导出",
    )
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_stats = sub.add_parser("stats", help="统计节点数量、类型和地区分布")
    p_stats.add_argument("file")
    p_stats.add_argument("--json", action="store_true", help="输出 JSON")
    p_stats.set_defaults(func=cmd_stats)

    p_dedupe = sub.add_parser("dedupe", help="去掉重复线路")
    p_dedupe.add_argument("file")
    p_dedupe.add_argument("-o", "--out", default="clean.yaml")
    p_dedupe.set_defaults(func=cmd_dedupe)

    p_san = sub.add_parser("sanitize", help="导出脱敏配置, 用于分享求助")
    p_san.add_argument("file")
    p_san.add_argument("-o", "--out", default="safe.yaml")
    p_san.set_defaults(func=cmd_sanitize)

    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
