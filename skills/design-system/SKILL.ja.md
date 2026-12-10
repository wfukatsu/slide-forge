---
name: design-system
description: >-
  Create, check and apply a design system — a brand's colour roles, chart
  series, fonts per language and sizes, kept once as a DTCG token file — so
  every deck, chart, spreadsheet and draw.io diagram uses the same look.
  Use for: デザインシステムを作って, ブランドの色と書体を統一したい,
  配色を管理, テンプレートにデザインシステムを適用, 色のコントラストを確認,
  create a design system, unify slide design, design tokens.
  Not: designing a new Slides master (template-forge, which can take a
  design system as input); generating a deck (google-slides /
  google-slides-template); visual QA of a finished deck (slide-qa).
---

*[English](SKILL.md)*

# デザインシステム — 色と書体を 1 か所で持つ

デザインシステムを変更する前、またはテンプレートに結び付ける前に、
`references/design-system.ja.md` を読む。トークンの構成、役割の一覧、以下の規則の詳細が書いてある。

## 重要

- **デザインシステムはテンプレートではなくファイル。** 置き場所は
  `design-systems/<名前>/design.tokens.json`（DTCG 2025.10 形式）。テンプレートは
  `"designSystem": "<名前>"` で指し、デッキのエンジンはテンプレートを読み込むときに
  これを取り込む。ほかの処理は何も知らなくてよい。
- **ブランドとフォーマットは分ける。** デザインシステムはブランド（色、系列の配色、書体、
  文字サイズ）。フォーマット（`formats/consulting.json`、`formats/presentation.json`）は
  資料の型（章名と罫線、密度、単色のウォーターフォール、濃淡の系列）。テンプレートは
  それぞれ 1 つずつ指す。どのブランドでも consulting のフォーマットを使える。
- **マスターには書き込まない。** 社内マスター（copy 方式のテンプレート）はマスターが正。
  デザインシステムはマスターから抽出する（`create --from-template`）。結び付けても、
  変わるのはエンジンが描く部分（図、描画テキスト、共通部品）だけで、マスターのテーマ色と
  タイトルの書体には触れない。create 方式のテンプレート（blank、consulting）は
  デザインシステムが正で、テーマ色と書体もそこから決まる。
- **使用中のテンプレートを結び付けると、そのデッキの見た目が変わる。** 結び付ける前に
  そのテンプレートで `render_snapshot.py` を実行し（Phase 4）、何が変わるかを利用者に見せる。
  移行が目的なら、結び付けても見た目が変わらない状態を目指す。意図した変更は
  サムネイルで確認する。
- **検証の警告は情報で、失敗ではない。** エラー（読めない文字、役割の抜け）は直す。
  警告（3:1 未満のアクセント、色覚の多様性で見分けにくい系列）は、意味とともに利用者へ伝える。

## クイックリファレンス

| タスク | コマンド |
|---|---|
| デザインシステムの一覧 | `.venv/bin/python scripts/design_system.py list` |
| 登録済みマスターから作る | `… create <名前> --from-template templates/<id>.json` |
| template-forge のブランド仕様から作る | `… create <名前> --from-brand <spec.json>` |
| DTCG ファイルを取り込む（Figma、Tokens Studio など） | `… create <名前> --import <file.tokens.json>` |
| コントラスト・書体・系列を検証 | `… validate <名前>` |
| テンプレートに結び付ける | `… bind --template templates/<id>.json --ds <名前> [--format consulting]` |
| テンプレートとデザインシステムのずれを確認 | `… drift --template templates/<id>.json` |
| 見本デッキの仕様（色見本・系列・書体） | `… specimen <名前> --lang ja --out out/ds/<名前>-specimen.json` |
| draw.io の図のスタイル | `… drawio <名前> [--lang en]` |
| 参照を解決した DTCG を書き出す（Figma など向け） | `… export <名前> --out out/ds/<名前>.tokens.json` |
| 既存の見た目が変わったか | `.venv/bin/python scripts/render_snapshot.py --spec <spec> --template <tpl> --out out/snap.json` |

`…` は `.venv/bin/python scripts/design_system.py`。リポジトリのルートで実行する。

## ワークフロー

### Phase 1: 出発点を決める

ブランドをどこから取るかを利用者に聞く（`AskUserQuestion`）:

1. **登録済みのマスター**（Scalar、corporate など）→ `create --from-template`
2. **利用者が渡すブランドの値**（色、書体）→ template-forge と同じ形のブランド仕様を書いて
   `create --from-brand` を実行するか、既存のデザインシステムを複製して編集する
3. **デザインツールのトークンファイル** → `create --import`
4. **既存のデザインシステム** → フォルダを複製して編集する

名前は小文字のスラッグにする。この公開リポジトリに置くデザインシステムに、
顧客名や未公開のブランドの値を入れない。それらは `out/` か非公開のフォークに置く。

### Phase 2: 役割を埋める

トークンファイルを開き、`references/design-system.ja.md` の「役割」の各項目を確認する。
最低限 `primary`、`text`、`muted`、`page`。ブランドが定めていれば `highlight`
（アクセント 1 色）、`label`（章名）、2 種類の系列 `categorical`（見分ける系列）と
`sequential`（1 色相の濃から淡）も入れる。書体は `font.heading`、言語ごとの `font.body`
（`ja`、`en`、`default`）、`font.mono`。Slides のフォントメニューで確認できた書体は
すべて `$extensions["dev.slide-forge"].slidesFontMenu` に書く。

### Phase 3: 検証する

`validate` を実行する。エラーは直す。警告は意味とともに伝える。3:1 未満のアクセントは
白地の文字に使わない。ΔE 10 未満の隣り合う系列には直接ラベルを付けるか、順序を変える。

### Phase 4: 結び付けて確認する

1. 使用中のテンプレートを結び付ける前に、スナップショットを取る:
   `render_snapshot.py --spec examples/charts-demo.json --template <tpl> --out out/ds/before.json`
2. `bind --template … --ds … [--format …]`
3. もう一度スナップショットを取って比べる。差がなければ完了。差があれば、見本デッキと
   実際のデッキ 1 つを生成し、両方で `slide-qa` スキルを実行してから報告する。
4. テンプレートが `render_snapshot.CASES` に含まれる場合、`render_snapshot.py --update` は
   利用者が変更を見て了承してから実行する。

### Phase 5: ほかの場所で使う

- **新しいマスター:** template-forge の仕様に `"designSystem": "<名前>"` を書くと、
  ブランドの色と書体がそこから入る。
- **スプレッドシートのモデル:** モデル仕様の先頭に `"designSystem": "<名前>"`（と `"lang"`）
  を書くと、グラフの系列色と書体がそれに従う。
- **draw.io の図:** `drawio <名前>` を実行し、ノード・グループ・エッジにそのスタイル文字列を使う。

## 完了の条件

- `validate` にエラーがなく、警告を伝えた。
- 結び付けたテンプレートがすべて `drift` を通る。
- `python -m unittest tests.test_render_snapshot tests.test_design_system` が通る。
- 見た目が変わった場合は、見本デッキと実際のデッキ 1 つが `slide-qa` を通った。
