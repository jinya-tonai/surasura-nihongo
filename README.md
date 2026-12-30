# surasura-nihongo

AIが書いた日本語を、意味・事実・確信度を変えずに自然な日本語へ推敲する Agent Skill です。

日本語の推敲スキルは複数ありますが、併用すると指示が食い違います。このリポジトリは、公開されている日本語推敲スキル11件を全部読み、ルールの重複と矛盾を整理して、1つのスキルに統合したものです。各スキルの分析は [docs/analysis.md](docs/analysis.md) にあります。

## 統合したスキル

| スキル | リポジトリ | 統合した主な要素 |
|---|---|---|
| yomiyasu | nanaism/yomiyasu | 意味保持の4点、比喩動詞、文書種別ごとの規則、lint の検出項目 |
| natural-japanese | coji/natural-japanese | 「元にない内容を足さない」、統計的な検出、構成変更の歯止め |
| nihongo | AnIT012/nihongo | 場面別の判断、Lite/Full の二層、意味ずれの機械検査 |
| humanizer-ja | makotofalcon/humanizer-ja | 3層構造（記号・語彙・思考構造）、自己監査の手順 |
| humanizer-ja | gonta223/humanizer-ja | 誤検知ガード（クラスタ判定）、短文連打の歯止め |
| stop-ai-slop-jp | iKora128/stop-ai-slop-jp | 立場・主体を最優先にする順序、5軸50点スコア |
| natural-japanese-writing | kojikojikojikoji/natural-japanese-writing | 6層59項目、実測に基づく指標の格付け |
| ja-ai-polish | BrambleXu/ja-ai-polish | 場面の選択、入力台帳、段落スコア、誤検知ゲート |
| japanese-humanizer | geonwoo-jeong/japanese-humanizer | 翻訳調の分類、修正優先度、保護スパンの考え方 |
| humanizer | blader/humanizer | 書き手の結論と引用を保持する保護規定 |
| cognitive-rhythm-writing | k16shikano（gist） | 読み物の緩急と文の拍（読み物と長文だけに適用） |

参考として、派生統合スキルの ja-slop-review / ja-writing（ystk-kai/claude-harness）も読み、意味検算と文書種別による抑制の設計を取り入れました。

## 設計

### 最上位の原則

元の意味・事実・確信度を変えない。元にないことを足さない。これより下のルールはすべて、この原則と矛盾したら負けます。

### 層構造

直す順序は固定です。

1. 立場・主体 — 誰が何をしたか、書き手の立場があるか
2. 構造 — 見出し、段落、列挙、冒頭と結び
3. 語彙・表現 — AI頻出語、翻訳調、比喩動詞、定型句
4. リズム — 文長、文末、段落の緩急
5. 記号・表記 — 太字、ダッシュ、読点、表記統一

### 場面分岐

仕事文書、技術記事、読み物、チャット・メールで、適用するルールを切り替えます。たとえば議事録では主語のない文に主語を補わず、読み物でのみリズムの緩急を設計します。詳細は `references/scenes.md` です。

### 矛盾の裁き方

原スキル同士で食い違う点は、次で統一しました。根拠の詳細は `docs/analysis.md` の「矛盾と裁き方」にあります。

- 短くすること自体は目的にしない。削るのは定型、重複、水増しだけ
- 癖は単発では直さない。同じ段落に違う種類が3つ以上重なったら直す
- 意見は言い切る。調べた事実は伝聞を残してよい。正当な不確実さは消さない
- 体言止めは足さない（指摘に留める）
- 編集者が体験や意見を作って入れない

## 使い方

### スキルとして使う

このフォルダを、使用するエージェントのスキルフォルダに置きます（Claude Code の場合は `~/.claude/skills/surasura-nihongo/` など）。`SKILL.md` が本体で、場面と層に応じて `references/` を読みます。

原スキル（yomiyasu、natural-japanese 等）とは併用しないでください。

### lint として使う

Python 3.10 以上、標準ライブラリのみで動きます。

```bash
# 癖の候補を出す
python3 scripts/surasura_lint.py examples/ai-slop-sample.md

# 原文と改稿の意味ずれ（数値・日付・否定・確信度語の増減）を出す
python3 scripts/surasura_lint.py --diff examples/ai-slop-sample.md examples/ai-slop-sample-revised.md

# JSON出力
python3 scripts/surasura_lint.py examples/ai-slop-sample.md --json
```

lint は候補を出すだけです。自動で書き換えません。文脈で問題ないものは残します。

## 構成

```text
SKILL.md                 本体（判断の流れ）
references/
  stance-agency.md       第1層: 立場・主体
  structure.md           第2層: 構造
  vocabulary.md          第3層: 語彙・表現
  rhythm.md              第4層: リズム
  notation.md            第5層: 記号・表記
  scenes.md              場面別の適用
  phrases.md             語彙リスト（3段階）
  fidelity-check.md      推敲後の意味検算
scripts/
  surasura_lint.py       統合 lint（標準ライブラリのみ）
examples/                lint のサンプル入力と推敲例
docs/
  analysis.md            全スキルの比較分析と統合の根拠
```

## ライセンス

MIT License です。各原スキルの著作権表示は `LICENSE` に併記しています。cognitive-rhythm-writing は原著者が Unlicense（パブリックドメイン献呈）を適用しており、本リポジトリでは考え方のみを再構成しています。

ルール文は原リポジトリの文章をそのまま複製せず、本リポジトリの言葉で書き直しています。短い引用には出典を付けています。
