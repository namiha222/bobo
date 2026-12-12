#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""TVBox 接口自检工具（纯标准库，无需安装依赖）

用法：
    python tools/check.py                  本地结构 + 本地依赖文件 + 直播源格式
    python tools/check.py --net            额外检查所有远程地址能否直连（较慢）
    python tools/check.py --md5 jar/spider.jar   计算 jar 的 ;md5; 串

退出码 0 = 通过，1 = 有问题。
"""

import argparse
import hashlib
import json
import sys
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CFG = ROOT / "tvbox.json"
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"

problems = []
warnings = []
local_refs = {}


def problem(msg):
    problems.append(msg)


def warn(msg):
    warnings.append(msg)


def load_config():
    if not CFG.exists():
        problem(f"找不到主配置 {CFG.name}")
        return None
    raw = CFG.read_bytes()
    if raw[:3] == b"\xef\xbb\xbf":
        problem("tvbox.json 带 UTF-8 BOM，部分客户端会整体解析失败，请另存为「UTF-8 无 BOM」")
        raw = raw[3:]
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError as exc:
        problem(f"tvbox.json 不是 UTF-8 编码：{exc}")
        return None
    try:
        return json.loads(text)
    except json.JSONDecodeError as exc:
        problem(f"JSON 语法错误：第 {exc.lineno} 行第 {exc.colno} 列 —— {exc.msg}")
        return None


def check_top(cfg):
    if not isinstance(cfg, dict):
        problem("顶层必须是 JSON 对象 { }")
        return False
    if "sites" not in cfg and "lives" not in cfg:
        problem("sites 和 lives 至少要有一个，否则客户端首页是空的")
    return True


def check_spider(cfg):
    spider = cfg.get("spider")
    if not spider:
        warn("没有配置 spider，所有 csp_XXX 爬虫源都不会出内容")
        return
    if not isinstance(spider, str):
        problem("spider 必须是字符串")
        return
    if ";md5;" not in spider:
        warn("spider 没带 ;md5; 校验值，部分客户端会拒绝加载 jar")
        return
    _, md5 = spider.split(";md5;", 1)
    md5 = md5.strip()
    if len(md5) != 32 or any(c not in "0123456789abcdefABCDEF" for c in md5):
        problem(f"spider 的 md5 不是 32 位十六进制：{md5}")


def check_sites(cfg):
    sites = cfg.get("sites", [])
    if not isinstance(sites, list):
        problem("sites 必须是数组 [ ]")
        return
    seen = set()
    has_spider_site = False
    for i, site in enumerate(sites):
        tag = f"sites[{i}]({site.get('name', '?') if isinstance(site, dict) else '?'})"
        if not isinstance(site, dict):
            problem(f"{tag} 必须是对象")
            continue
        for field in ("key", "name", "type", "api"):
            if field not in site:
                problem(f"{tag} 缺少必填字段 {field}")
        key = site.get("key")
        if key in seen:
            problem(f"{tag} key 重复：{key}")
        seen.add(key)

        stype = site.get("type")
        api = str(site.get("api", ""))
        if stype == 3:
            has_spider_site = True
            if api.startswith("csp_"):
                pass
            elif api.startswith("./") and api.lower().endswith((".js", ".py")):
                pass  # drpy / pyspider 脚本源
            else:
                warn(f"{tag} type=3 的 api 既不是 csp_XXX 也不是 ./xxx.js|py：{api}")
        elif stype in (0, 1):
            if not api.startswith(("http://", "https://")):
                problem(f"{tag} type={stype} 的 api 必须是完整 http(s) 地址：{api}")
        elif stype != 4:
            warn(f"{tag} type={stype} 不常见，确认你的客户端是否支持")
    if has_spider_site and not cfg.get("spider"):
        problem("存在 type=3 爬虫源，但没配 spider —— 这些源不会出内容")


def check_lives(cfg, do_net):
    lives = cfg.get("lives", [])
    if not isinstance(lives, list):
        problem("lives 必须是数组 [ ]")
        return
    for i, live in enumerate(lives):
        tag = f"lives[{i}]({live.get('name', '?') if isinstance(live, dict) else '?'})"
        if not isinstance(live, dict):
            problem(f"{tag} 必须是对象")
            continue
        for field in ("name", "url"):
            if not live.get(field):
                problem(f"{tag} 缺少必填字段 {field}")
        url = str(live.get("url", ""))
        if url.startswith("http://") and do_net:
            ok, info = probe(url)
            if not ok:
                warn(f"{tag} 远程地址不可用：{url} —— {info}")
        epg = str(live.get("epg", ""))
        if epg and "{name}" not in epg:
            warn(f"{tag} 的 epg 里没有 {{name}} 占位符，可能取不到对应频道节目单")


def walk_local_refs(node, path=""):
    """收集所有以 ./ 开头的本地引用，记录出现位置"""
    if isinstance(node, dict):
        for k, v in node.items():
            walk_local_refs(v, f"{path}.{k}" if path else str(k))
    elif isinstance(node, list):
        for idx, v in enumerate(node):
            walk_local_refs(v, f"{path}[{idx}]")
    elif isinstance(node, str):
        if node.startswith("./"):
            local_refs.setdefault(node, []).append(path)


def check_local_refs():
    """本地引用必须真实存在，否则对应功能一定空白"""
    if not local_refs:
        warn("没有任何本地（./ 开头）引用，确认这是有意为之")
        return
    print(f"\n本地依赖 {len(local_refs)} 个：")
    for ref in sorted(local_refs):
        clean = ref.split(";md5;")[0]
        target = (ROOT / clean).resolve()
        if target.exists():
            size = target.stat().st_size
            print(f"  有   {clean:<34} {size:>9,} B   用于 {', '.join(local_refs[ref][:3])}")
        else:
            print(f"  缺   {clean:<34} {'':>9}     用于 {', '.join(local_refs[ref][:3])}")
            problem(f"本地依赖缺失：{clean}（被 {', '.join(local_refs[ref][:3])} 引用）")


def check_txt(path, label):
    try:
        text = path.read_text(encoding="utf-8-sig")
    except UnicodeDecodeError:
        problem(f"{label} 不是 UTF-8 编码，中文频道名会乱码")
        return
    bad = 0
    for lineno, line in enumerate(text.splitlines(), 1):
        line = line.strip()
        if not line or line.startswith("#") or line.endswith(",#genre#"):
            continue
        if "," not in line:
            bad += 1
            warn(f"{label} 第 {lineno} 行没有逗号，格式应为「频道名,地址」：{line[:40]}")
    if bad == 0:
        print(f"  {label} 格式正常")


def probe(url):
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    try:
        with urllib.request.urlopen(req, timeout=10) as resp:
            return True, f"HTTP {resp.status} {resp.headers.get('Content-Type')}"
    except urllib.error.HTTPError as exc:
        return False, f"HTTP {exc.code}"
    except Exception as exc:  # noqa: BLE001
        return False, type(exc).__name__


def compute_md5(path):
    p = Path(path)
    if not p.is_absolute():
        p = (ROOT / path).resolve()
    if not p.exists():
        print(f"找不到文件：{p}")
        return 1
    digest = hashlib.md5(p.read_bytes()).hexdigest()
    print(f"{p.name};md5;{digest}")
    print("\n把这一整行填进 tvbox.json 的 spider 字段（路径按你的实际位置写）。")
    return 0


def main():
    parser = argparse.ArgumentParser(description="TVBox 接口自检")
    parser.add_argument("--net", action="store_true", help="额外检查远程地址可达性")
    parser.add_argument("--md5", metavar="JAR", help="计算 jar 的 md5 串")
    args = parser.parse_args()

    if args.md5:
        return compute_md5(args.md5)

    print(f"检查 {CFG.name} ...")
    cfg = load_config()
    if cfg is not None and check_top(cfg):
        check_spider(cfg)
        check_sites(cfg)
        check_lives(cfg, args.net)
        walk_local_refs(cfg)
        check_local_refs()

    for w in warnings:
        print(f"  提醒  {w}")
    for p in problems:
        print(f"  错误  {p}")

    print()
    if problems:
        print(f"未通过：{len(problems)} 个错误，{len(warnings)} 个提醒")
        return 1
    print(f"通过，{len(warnings)} 个提醒")
    return 0


if __name__ == "__main__":
    sys.exit(main())
