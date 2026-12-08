# -*- coding: utf-8 -*-
"""习思测试：题库整理 + 单文件网页生成

用法：
    python build.py

输入：
    questions_raw.json  —— 由 docx 解析出的原始题目数组
    app_template.html   —— 网页模板，内含 /*__BANK__*/ 占位符

输出：
    bank.json           —— 整理后的题库（章节分组）
    index.html          —— 最终单文件网页
"""
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent
RAW = ROOT / "questions_raw.json"
BANK_PATH = ROOT / "bank.json"
TEMPLATE = ROOT / "app_template.html"
OUT = ROOT / "index.html"


def clean_text(s: str) -> str:
    s = str(s).replace("\u3000", " ")
    s = re.sub(r"\s+", " ", s)
    return s.strip()


def chapter_info(filename: str):
    """把 docx 文件名规范成 (排序号, 显示名, id)。"""
    m = re.search(r"(导论|专题\s*\d+)", filename)
    if not m:
        raise ValueError("无法识别章节名: " + filename)
    prefix = m.group(1)
    rest = filename[m.end():]
    rest = re.sub(r"^[\s：:]+", "", rest)
    rest = re.sub(r"\s*(章节测试|章节测验)\s*$", "", rest)
    rest = clean_text(rest)
    if prefix.startswith("导论"):
        return 0, "导论", "intro"
    n = int(re.search(r"\d+", prefix).group())
    title = f"专题{n} {rest}".strip()
    return n, title, f"t{n}"


def normalize_question(item):
    stem = clean_text(item["stem"])
    opts = [clean_text(t) for _, t in item["opts"]]
    extra = item.get("extra") or []
    if extra:
        # docx 里被换行截断的选项续行：接到“还没写完”的那个选项（末尾没有句读的）
        joined = clean_text("".join(extra))
        target = len(opts) - 1
        for k in range(len(opts) - 1, -1, -1):
            if not re.search(r"[。．.；;！!？?）)]$", opts[k]):
                target = k
                break
        opts[target] = opts[target] + joined
    ans = re.sub(r"\s+", "", str(item["ans"])).upper()

    if not stem:
        raise ValueError("空题干: %r" % (item,))
    if len(opts) < 2 or any(not o for o in opts):
        raise ValueError("选项异常: %r" % (item,))
    letters = set("ABCDEFGH"[: len(opts)])
    if not ans or any(ch not in letters for ch in ans):
        raise ValueError("答案越界: %r" % (item,))
    return {"q": stem, "o": opts, "a": ans}


def main():
    raw = json.loads(RAW.read_text(encoding="utf-8"))

    groups = {}
    order = []
    for item in raw:
        name = item["chapter"]
        if name not in groups:
            groups[name] = []
            order.append(name)
        groups[name].append(item)

    chapters = []
    for name in order:
        sort_no, title, cid = chapter_info(name)
        single, multiple = [], []
        for item in groups[name]:
            q = normalize_question(item)
            if item["type"] == "单选题":
                single.append(q)
            elif item["type"] == "多选题":
                multiple.append(q)
            else:
                raise ValueError("未知题型: " + item["type"])
        chapters.append(
            {
                "id": cid,
                "name": title,
                "sort": sort_no,
                "single": single,
                "multiple": multiple,
            }
        )

    chapters.sort(key=lambda c: c["sort"])
    for c in chapters:
        del c["sort"]

    bank = {"title": "习思测试", "chapters": chapters}
    BANK_PATH.write_text(
        json.dumps(bank, ensure_ascii=False, separators=(",", ":")),
        encoding="utf-8",
    )

    single_n = sum(len(c["single"]) for c in chapters)
    multi_n = sum(len(c["multiple"]) for c in chapters)
    print(f"章节 {len(chapters)} 个，题目 {single_n + multi_n} 道（单选 {single_n} / 多选 {multi_n}）")
    for c in chapters:
        print(f"  {c['id']:>4}  {c['name']}  {len(c['single'])}/{len(c['multiple'])}")

    tpl = TEMPLATE.read_text(encoding="utf-8")
    payload = json.dumps(bank, ensure_ascii=False, separators=(",", ":"))
    payload = payload.replace("</", "<\\/").replace("\u2028", "\\u2028").replace("\u2029", "\\u2029")
    html = tpl.replace("/*__BANK__*/", payload)
    OUT.write_text(html, encoding="utf-8")
    print(f"已生成 {OUT}（{OUT.stat().st_size} 字节）")


if __name__ == "__main__":
    main()
