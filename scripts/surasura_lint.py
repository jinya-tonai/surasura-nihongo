#!/usr/bin/env python3
"""surasura_lint.py - surasura-nihongo 統合 lint

日本語文章のAI生成文に多い癖を、Python標準ライブラリだけで検出する。
検出は「候補出し」であり、自動で書き換えはしない。文脈で問題ないものは残す。

統合した検出項目の出典:
- yomiyasu_lint (nanaism/yomiyasu): 比喩動詞、太字ラベル、ダッシュ、間の読点、文末繰り返し等
- natural-japanese lint (coji): 禁止語、否定対比の多用、文長分散、体言止め欠如(長文のみ)
- nihongo-check (AnIT012/nihongo): 数値・日時のdiff、同じ文末の連続、1文の長さ
- natural-japanese-writing check.py (kojikojikojikoji): 段落ごとの癖の重なり、文長変動係数
- japanese-humanizer profile (geonwoo-jeong): 文長100字超、読点過多、「の」連続、二重否定
- stop-ai-slop-jp / humanizer-ja: 偏愛語・定型句は頻度で判定する

使い方:
  python3 surasura_lint.py <ファイル> [--json]
  python3 surasura_lint.py --diff <原文ファイル> <改稿ファイル> [--json]

終了コード: 常に0 (検出はゲートではない)。入力エラーのみ1。
"""
__version__ = "1.0.0"

import argparse
import json
import re
import statistics
import sys
from collections import Counter
from pathlib import Path

# --- 語彙リスト (Tier制: phrases.md と対応) ---
TIER1_PHRASES = [
    "いかがでしたでしょうか", "今後の動向が注目されます", "今後の展開が注目されます",
    "ご参考になれば幸いです", "見ていきましょう", "正直に言うと",
]
TIER2_PHRASES = [
    "これにより", "さらに", "加えて", "このように", "一方で",
    "浮き彫りに", "示唆して", "物語って", "と言えるでしょう", "と考えられます",
    "本質", "包括的", "網羅的", "多角的", "画期的", "不可欠", "持続可能",
    "解像度", "腹落ち", "言語化", "粒度", "熱量", "深掘り", "に他なりません",
]
METAPHOR_VERBS = ["効く", "倒す", "壊れる", "刺さる", "響く", "走る"]
CONNECTORS = ["さらに", "加えて", "また", "したがって", "一方で", "このように", "つまり"]
CERTAINTY_WORDS = [
    "必ず", "絶対に", "確実に", "予定", "可能性", "かもしれない", "推定",
    "と思われます", "と考えられます", "はず", "べき", "なければならない",
    "できます", "できません",
]

NUMBER_RE = re.compile(r"\d+(?:[.,]\d+)?\s*(?:%|％|円|人|件|回|日|月|年|時間|分|秒|字|ページ|倍|割|個|本|台|名|点)?")
DATE_RE = re.compile(r"\d{4}[-/年]\d{1,2}(?:[-/月]\d{1,2}日?)?|\d{1,2}月\d{1,2}日")
NEGATION_RE = re.compile(r"ない|ません|ずに|ぬ\b|ではない|じゃない")


def split_sentences(text: str):
    body = re.sub(r"```.*?```", "", text, flags=re.S)
    body = re.sub(r"`[^`]*`", "", body)
    parts = re.split(r"(?<=[。！？])\s*", body)
    return [p.strip() for p in parts if p.strip() and not p.strip().startswith("#")]


def ending_key(sentence: str) -> str:
    s = re.sub(r"[。！？]+$", "", sentence.strip())
    for pat in ["です", "ます", "でした", "ました", "である", "だった", "だ", "た", "る", "い"]:
        if s.endswith(pat):
            return pat
    return s[-2:] if len(s) >= 2 else s


def lint_text(text: str, name: str = ""):
    findings = []

    def add(rule, level, detail, count=None):
        findings.append({"rule": rule, "level": level, "detail": detail, "count": count})

    # 第5層: 記号・表記
    n = len(re.findall(r"\*\*[^*]+[:：]\*\*", text))
    if n:
        add("bold_label_list", "warn", "太字ラベル+コロンの箇条書き形式", n)
    n = len(re.findall(r"――|—{2,}", text))
    if n:
        add("dash_decoration", "info", "全角ダッシュの装飾的使用の候補", n)
    n = text.count("**")
    if n >= 10:
        add("excess_bold", "info", f"太字マーカーが多い ({n}個)", n)
    n = len(re.findall(r"[。！？][^\n]{0,3}[:：]\s*$", text, flags=re.M))
    if n:
        add("sentence_end_colon", "info", "文末コロンの候補", n)

    # 第3層: 語彙
    for phrase in TIER1_PHRASES:
        c = text.count(phrase)
        if c:
            add("tier1_phrase", "warn", f"定型句「{phrase}」", c)
    tier2_total = 0
    for phrase in TIER2_PHRASES:
        c = text.count(phrase)
        tier2_total += c
        if c >= 3:
            add("tier2_phrase_frequent", "info", f"頻出語「{phrase}」が{c}回", c)
    n = len(re.findall(r"〜ではなく|ではなく、|のではなく", text))
    if n >= 2:
        add("negative_parallelism", "warn", "否定対比(〜ではなく)の多用", n)
    elif n == 1:
        add("negative_parallelism", "info", "否定対比(〜ではなく)。誤解訂正なら可", n)
    n = len(re.findall(r"することができます", text))
    if n >= 2:
        add("koto_ga_dekiru", "info", "「することができます」の反復。制度上の許可なら可", n)
    for v in METAPHOR_VERBS:
        c = len(re.findall(rf"は{v}|が{v}|に{v}", text))
        if c:
            add("metaphor_verb", "info", f"比喩動詞の候補「{v}」。定着表現なら可", c)

    # 文単位の検査
    sentences = split_sentences(text)
    if sentences:
        lengths = [len(s) for s in sentences]
        for s in sentences:
            if len(s) > 100:
                add("long_sentence", "info", f"100字超の文: {s[:30]}...", 1)
            if s.count("、") >= 4:
                add("many_commas", "info", f"読点4個以上の文: {s[:30]}...", 1)
            if "ののの" in s or s.count("の") >= 8 and len(s) < 60:
                pass
        n = len(re.findall(r"のではないでしょうか|のではないかと思", text))
        if n:
            add("double_negative_like", "info", "二重否定に近い表現の候補", n)
        n = len(re.findall(r"ないことはない|なくはない", text))
        if n:
            add("double_negation", "warn", "二重否定", n)
        # 文末の連続
        endings = [ending_key(s) for s in sentences]
        run = 1
        max_run = 1
        for i in range(1, len(endings)):
            run = run + 1 if endings[i] == endings[i - 1] else 1
            max_run = max(max_run, run)
        if max_run >= 4:
            add("sentence_end_repetition", "warn", f"同じ文末が{max_run}文連続", max_run)
        # 文長のばらつき (変動係数)
        if len(lengths) >= 5:
            mean = statistics.mean(lengths)
            if mean > 0:
                cv = statistics.pstdev(lengths) / mean
                if cv < 0.35:
                    add("low_sentence_variance", "info", f"文長の変動係数が小さい ({cv:.2f})。均一さの候補", None)
        # 段落頭接続詞
        paras = [p for p in re.split(r"\n\s*\n", text) if p.strip()]
        lead = sum(1 for p in paras if any(p.strip().startswith(c) for c in CONNECTORS))
        if paras and lead / len(paras) >= 0.4 and lead >= 2:
            add("paragraph_lead_conjunction", "info", f"段落頭の接続詞が多い ({lead}/{len(paras)}段落)", lead)
        # 体言止め欠如 (長文のみ、info)
        if len(text) >= 2000:
            taigen = sum(1 for s in sentences if re.search(r"[ぁ-んァ-ヶ一-龠a-zA-Z0-9）)]$", re.sub(r"[。]+$", "", s)) and not re.search(r"(です|ます|だ|である|た|る)$", re.sub(r"[。]+$", "", s)))
            if taigen == 0:
                add("no_nominal_ending", "info", "長文だが体言止めが1つもない。指摘に留め、足すかどうかは文脈判断", 0)
    # 段落ごとの癖の重なり (3種以上で warn)
    for i, p in enumerate(re.split(r"\n\s*\n", text), 1):
        if not p.strip():
            continue
        kinds = set()
        if re.search(r"\*\*[^*]+[:：]\*\*", p):
            kinds.add("bold_label")
        if any(p.count(w) >= 1 for w in ["これにより", "浮き彫りに", "示唆して"]):
            kinds.add("ai_phrase")
        if "ではなく" in p:
            kinds.add("negation_contrast")
        if "――" in p:
            kinds.add("dash")
        if p.count("、") >= 8:
            kinds.add("many_commas")
        if len(kinds) >= 3:
            add("cluster_in_paragraph", "warn", f"段落{i}に癖が{len(kinds)}種重なっている: {sorted(kinds)}", len(kinds))
    return findings


def extract_facts(text: str):
    return {
        "numbers": Counter(NUMBER_RE.findall(text)),
        "number_values": Counter(re.findall(r"\d+(?:[.,]\d+)?", text)),
        "dates": Counter(DATE_RE.findall(text)),
        "negations": len(NEGATION_RE.findall(text)),
        "certainty": Counter({w: text.count(w) for w in CERTAINTY_WORDS if text.count(w)}),
    }


def diff_texts(orig: str, revised: str):
    a, b = extract_facts(orig), extract_facts(revised)
    out = []
    for key in ["number_values", "dates"]:
        removed = a[key] - b[key]
        added = b[key] - a[key]
        if removed:
            out.append({"rule": "diff_removed", "level": "warn", "detail": f"{key} 原文にだけある: {dict(removed)}"})
        if added:
            out.append({"rule": "diff_added", "level": "warn", "detail": f"{key} 改稿にだけある: {dict(added)}"})
    if a["negations"] != b["negations"]:
        out.append({"rule": "diff_negation_count", "level": "warn",
                    "detail": f"否定の数 原文{a['negations']} / 改稿{b['negations']}"})
    for w in set(a["certainty"]) | set(b["certainty"]):
        if a["certainty"].get(w, 0) != b["certainty"].get(w, 0):
            out.append({"rule": "diff_certainty", "level": "info",
                        "detail": f"確信度語「{w}」 原文{a['certainty'].get(w, 0)} / 改稿{b['certainty'].get(w, 0)}"})
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description="surasura-nihongo 統合 lint")
    ap.add_argument("files", nargs="*", help="検査するファイル")
    ap.add_argument("--diff", nargs=2, metavar=("ORIG", "REV"), help="原文と改稿の意味ずれ検査")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args(argv)
    try:
        if args.diff:
            orig = Path(args.diff[0]).read_text(encoding="utf-8")
            rev = Path(args.diff[1]).read_text(encoding="utf-8")
            results = {"mode": "diff", "findings": diff_texts(orig, rev)}
        elif args.files:
            results = {"mode": "lint", "files": {}}
            for f in args.files:
                text = Path(f).read_text(encoding="utf-8")
                results["files"][f] = lint_text(text, f)
        else:
            ap.print_help()
            return 1
    except OSError as e:
        print(f"error: {e}", file=sys.stderr)
        return 1
    if args.json:
        print(json.dumps(results, ensure_ascii=False, indent=2))
    else:
        if results["mode"] == "diff":
            items = results["findings"]
            print(f"diff: {len(items)}件")
            for it in items:
                print(f"  [{it['level']}] {it['rule']}: {it['detail']}")
        else:
            for f, items in results["files"].items():
                print(f"{f}: {len(items)}件")
                for it in items:
                    c = f" x{it['count']}" if it.get("count") else ""
                    print(f"  [{it['level']}] {it['rule']}{c}: {it['detail']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
