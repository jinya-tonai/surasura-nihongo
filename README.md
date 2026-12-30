# surasura-nihongo

AIが書いた日本語を、意味・事実・確信度を変えずに自然な日本語へ推敲する Agent Skill です。

## インストール

### skills CLI を使う場合

```bash
npx skills add jinya-tonai/surasura-nihongo
```

### git clone を使う場合

使用するエージェントのスキルフォルダに clone します。Claude Code の場合は次のとおりです。

```bash
git clone https://github.com/jinya-tonai/surasura-nihongo ~/.claude/skills/surasura-nihongo
```

Codex、Cursor など、SKILL.md 形式を読むエージェントでは、そのエージェントのスキルフォルダに置いてください。

## 使い方

文章と一緒に頼むだけです。スキルが自動で選ばれる環境では、次のような頼み方で使えます。

```text
この文章を推敲して:
（文章）
```

```text
この文章のAIっぽいところを、直さずに指摘だけして:
（文章）
```

ファイルを指定することもできます。

```text
docs/report.md を推敲して
```

## lint スクリプト

推敲の前後に、機械で拾える癖の候補出しと、原文と改稿のずれの確認ができます。Python 3.10 以上で動き、標準ライブラリだけを使います。リポジトリのルートで実行します。

```bash
# 癖の候補を出す
python3 scripts/surasura_lint.py examples/ai-slop-sample.md

# 原文と改稿を比べて、数値・日付・否定・確信度語の増減を出す
python3 scripts/surasura_lint.py --diff examples/ai-slop-sample.md examples/ai-slop-sample-revised.md

# JSON で出す
python3 scripts/surasura_lint.py examples/ai-slop-sample.md --json
```

lint は候補を出すだけです。自動で書き換えはしません。

## 対応環境

- SKILL.md 形式の Agent Skill を読めるエージェント（Claude Code、Codex、Cursor など）
- lint スクリプト: Python 3.10 以上

## ライセンス

MIT（LICENSE を参照）
