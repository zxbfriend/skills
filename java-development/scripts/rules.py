"""按章、条号或关键词读取随技能分发的黄山版规约。只读取本地参考文件。"""
import argparse
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[1] / "references"
HEADER = re.compile(r"^### (\d+\.\d+\.\d+) · (.+)$", re.M)
NUMBER = re.compile(r"[1-7]\.\d+\.\d+")


def sections(section=None):
    if section is None:
        yield from sorted(ROOT.glob("??-??.md"))
        return
    if not re.fullmatch(r"[1-7]\.\d{1,2}", section):
        raise ValueError("专题编号示例 1.7")
    chapter, part = map(int, section.split("."))
    path = ROOT / f"{chapter:02d}-{part:02d}.md"
    if not path.is_file():
        raise ValueError(f"未知专题 {section}")
    yield path


def rules(path):
    text = path.read_text(encoding="utf-8")
    matches = list(HEADER.finditer(text))
    for index, match in enumerate(matches):
        stop = matches[index + 1].start() if index + 1 < len(matches) else len(text)
        yield match[1], match[2], text[match.start():stop].strip()


def lookup(ids):
    # 先核实全部编号，避免错号与部分成功混在一起。
    cache = {}
    for key in dict.fromkeys(ids):
        if not NUMBER.fullmatch(key):
            raise ValueError(f"无效条号 {key}，示例 1.7.4")
        section = key.rsplit(".", 1)[0]
        if section not in cache:
            cache[section] = {k: body for k, _, body in rules(next(sections(section)))}
        if key not in cache[section]:
            raise ValueError(f"无此条号 {key}")
        yield cache[section][key]


def search(args):
    hits = []
    for path in sections(args.section):
        for key, info, body in rules(path):
            ranks = re.findall(r"P[012]", info)
            grades = re.findall(r"【(强制|推荐|参考)】", body)
            if not any(
                (not args.tier or tier == args.tier) and (not args.level or level == args.level)
                for tier, level in zip(ranks, grades)
            ):
                continue
            title = body.splitlines()[2].replace("**", "")
            haystack = body.casefold()
            if not all(word.casefold() in haystack for word in args.words):
                continue
            rank = sum(word.casefold() in title.casefold() for word in args.words)
            hits.append((rank, f"{key} · {info}  {title[:70]}"))
    hits.sort(key=lambda item: -item[0])
    if not hits:
        raise ValueError("未匹配，尝试换用原文术语或查询专题。")
    shown = hits[args.offset:args.offset + args.limit]
    if not shown:
        raise ValueError(f"超出范围，共 {len(hits)} 条。")
    return [f"匹配 {len(hits)} 条，本页 {args.offset + 1}–{args.offset + len(shown)}"] + [
        line for _, line in shown
    ]


def error_code(code):
    for row in (ROOT / "appendix.md").read_text(encoding="utf-8").splitlines():
        if row.startswith(f"| {code.upper()} |"):
            return row
    raise ValueError("附录未找到该错误码，请另核项目错误码。")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    cmds = parser.add_subparsers(dest="mode", required=True)
    cmds.add_parser("get", help="输出指定主条目及其子项、说明和示例").add_argument("ids", nargs="+")
    cmd = cmds.add_parser("find", help="只返回摘要，多个关键词同时匹配")
    cmd.add_argument("words", nargs="*")
    cmd.add_argument("--section", help="限定专题，如 5.4")
    cmd.add_argument("--tier", choices=("P0", "P1", "P2"))
    cmd.add_argument("--level", choices=("强制", "推荐", "参考"))
    cmd.add_argument("--limit", type=int, default=8)
    cmd.add_argument("--offset", type=int, default=0)
    cmds.add_parser("code", help="按手册错误码查附录").add_argument("value")
    args = parser.parse_args()
    try:
        if args.mode == "get":
            print("\n\n".join(lookup(args.ids)))
        elif args.mode == "code":
            print(error_code(args.value))
        else:
            if args.limit <= 0 or args.offset < 0:
                parser.error("limit 应为正数，offset 不能为负。")
            print("\n".join(search(args)))
    except ValueError as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")
    main()
