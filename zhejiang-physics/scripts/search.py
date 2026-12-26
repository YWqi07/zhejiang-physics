"""从题目索引筛选参考情境，不输出原文。只需 Python 3.8+。"""
import argparse
import csv
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1] / "references"
INDEXES = {"资料": ROOT / "questions.tsv", "真题": ROOT / "exams.tsv"}


def normalize(text):
    text = text.replace("图象", "图像").replace("电磁感应现象", "电磁感应")
    text = text.replace("不定项", "选择Ⅱ").replace("选择题Ⅱ", "选择Ⅱ")
    text = re.sub(r"仿真模拟卷", "仿真", text)
    text = re.sub(r"(?:题)?增分练", "练", text)
    text = re.sub(r"月第(\d+)题", r"月·\1", text)
    return re.sub(r"[\s()（）]", "", text).casefold()


def search(index, terms, kind, source):
    words = [normalize(t) for t in terms]
    with index.open(encoding="utf-8", newline="") as file:
        rows = csv.reader(file, delimiter="\t")
        next(rows)
        for row in rows:
            ref, actual, label, keys, topic = row
            if kind and actual != normalize_kind(kind):
                continue
            if source:
                prefix = normalize(source)
                location = normalize(ref)
                if "·" in prefix or re.fullmatch(r"热点\d+", prefix):
                    if prefix not in (location, location.split("·")[0]):
                        continue
                elif not location.startswith(prefix):
                    continue
            fields = [normalize(s) for s in (label, keys, topic, ref, actual)]
            score = 0
            for word in words:
                if "·" in word and word != normalize(ref):
                    break
                if not any(word in field for field in fields):
                    break
                score += max(p + int(word == field) for p, field in
                             zip((6, 4, 2, 3, 1), fields) if word in field)
            else:
                yield score, row


def normalize_kind(kind):
    return "选择Ⅱ" if kind == "不定项" else kind


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("terms", nargs="*", help="一个或多个关键词，分开输入时必须全部命中")
    parser.add_argument("--bank", choices=["资料", "真题", "全部"], default="全部")
    parser.add_argument("--kind", choices=["单选", "选择Ⅱ", "不定项", "多选", "实验", "计算"])
    parser.add_argument("--source", help="原位置前缀，如 第9讲、热点12、仿真一、实验练三")
    parser.add_argument("-n", "--limit", type=int, default=8, help="最多展示多少条")
    args = parser.parse_args()
    if args.limit <= 0:
        parser.error("条数须为正整数")
    paths = INDEXES.values() if args.bank == "全部" else [INDEXES[args.bank]]
    hits = [hit for path in paths for hit in search(path, args.terms, args.kind, args.source)]
    hits.sort(key=lambda item: (item[0], item[1][0].split("·")[0] if item[1][-1]=="浙江选考真题" else ""), reverse=True)
    print(f"命中 {len(hits)} 个位置，显示 {min(args.limit,len(hits))} 个。")
    for _, row in hits[:args.limit]:
        print(" ｜ ".join(field for field in row if field))
    if not hits:
        print("可去掉一个条件，改用较短的物理名词，或查阅 models.md 中的相近模型。")


if __name__ == "__main__":
    main()
