# 登録テンプレートからの Google Slides 生成

*[English — normative skill](SKILL.md)*

この日本語文書は運用概要であり、実行時の正本は `SKILL.md` と
[references/workflow-contract.md](../../references/workflow-contract.ja.md) である。Claude Code を主ホストとし、Codex と
Antigravity も同じ `skills/` と Python エンジンを利用する。

## 適用範囲

- 登録済みテンプレートから新しいデッキを作る
- 未登録のマスターを検査・登録してから作る
- 完全なソースSpecからslide-forge管理デッキの指定ページだけを更新する、または
  全ページ置換の明示承認後にURLを維持したまま再構築する

マスターなしは `google-slides`、新規マスター作成は `template-forge`、既存デッキの
空画像枠だけを埋める場合は `image-slots` を使う。

## 必須ルール

- ユーザー所有デッキを直接更新する前に `snapshot_version.py` を実行する。
- 局所修正はsnapshot後に `--into <deck> --update-slides <pages>` を使い、未選択ページを
  保持する。`--update-slides` なしの `--into` は全ページを置換するため、対象確認と
  全ページ置換の明示承認を必須とする。
- 未指定の分岐だけを質問し、既に指定された内容を聞き直さない。
- 作成前に枚数、各ページのレイアウト、全アクションタイトル、各ページを担う図の承認を得る。
- API書込み前に `--dry-run --strict` を通す。
- マスターのロゴ、フッター、装飾を重ね描きしない。
- 図の色と書体は、テンプレートがデザインシステムを指していればそこから
  （`"designSystem"`、`references/design-system.ja.md`）、なければマスターのテーマから取る。
  ブランドの hex 値や書体名を仕様に書かない。
- Canvas の矢印は箱どうしをつなぐ（`d.node()` と `vlink` / `hlink` / `elbow`）。座標を手打ちしない。
- 不具合はソースを直して再生成する。
- API成功をVisual QAの代わりにしない。

## 段階的な参照読込

選択した `SKILL.md` は最後まで読むが、referenceを一括で読み込まない。

| 必要な作業 | 読むもの |
|---|---|
| インテイク | `interactive-intake.md` の該当節 |
| Spec／placeholder／画像枠 | `template-schema.md` |
| Canvas／connector | `diagrams.md` の該当節 |
| chart／table | `charts.md` の該当component |
| スプレッドシートに追従する数値・グラフ | `sheets-link.md`（spec より先にモデルを作る） |
| 出典が必要な数字・ストーリー・ゴーストデッキ・反論チェック | `evidence.md` |
| business framework | `patterns.md` の該当component |
| page skeleton／density／ELI5 | `slide-patterns.md` の該当skeleton。印刷用なら spec に `"density": "print"`（適合で 8pt まで縮小可）。はじめての人向けなら `"readingLevel": "eli5"` と `eli5.md` |
| 読み物（印刷）デッキ（マスターあり） | タイトル・図表・注は `references/consulting-format.ja.md`。色と書体はマスターのものを使う |
| 画像 | `images.md` の該当節 |
| 画像生成の ON/OFF・成果物の出力先 | `settings.md` |
| API問題 | `api-notes.md` を検索し、未解決時だけ `google-slides-api.md` |
| 大規模・複雑デッキ | `parallel-generation.md` の該当節 |
| Visual QA | `slide-qa/SKILL.md` と `validation.md` のGate 2 |

## 実行フロー

1. `.venv/bin/python scripts/list_templates.py` で環境と候補を確認する。
   copy モードのテンプレートが 404 で複製できないときは `scripts/check_template_access.py --id <id>` で到達可否を確かめ、手が届かなければ `template-forge` で自前のマスターを作る道を提示する。
2. テンプレート、用途、枚数、アウトライン、密度、Drive、QA、納品形式の未指定分だけを確定する。
   先に `scripts/settings.py --show` を読み、画像生成と出力先が設定済みならその質問は省く。
   テンプレートの指定がなければ、新規デッキは既定の `scalar-technical` で作る（`list_templates.py`
   が先頭に印付きで出し、`build_deck.py` は `--template` 省略時にこれを使う）。spec を書く前に
   その `__layoutUse_note` を読む。本文系レイアウトは `body` 1 つではなく `bodies` を
   `[リード, 本文, 出典]` で埋める。既存デッキはそのデッキを作ったテンプレートのまま
   （`--into` には常に `--template` が要る）。同じマスターで読む資料を作るときは
   `consulting-scalar-technical`（コンサルティング形式・Scalar 配色、`references/consulting-format.ja.md`）。
3. 枚数、レイアウト、全アクションタイトル、各ページを担う図を提示して承認を得る。
   本文のページには必ず図を置く。図は中身の形から選び（`slide-patterns.md` の
   「語る前に見せる」）、文字だけのページは理由のある例外として示す。
4. 未登録URLのときだけ `inspect_template.py --emit ... --thumbnails ...` を実行し、画像を目視する。
5. Specを作り、次のオフライン検証を通す。箱に入った文字（`icons` なしの `cards`・
   `table`・`lead_in`・`so_what`）は図にできないときの代わり。`--strict` は
   図のない本文ページで失敗する。承認済みの例外だけ `"textOnly"` に理由を書く。
   数字や推奨を説明できる必要があるデッキ（提案・価格・取締役会の判断）は、すべての
   数字を出典か計算に結びつけ、ストーリーと反論チェックを加える（`evidence.md`。同じ
   `--dry-run` が検査し、`build_sources.py` の出典ワークブックをデッキと一緒に納品する）。

```bash
.venv/bin/python scripts/build_deck.py \
  --template templates/<id>.json --spec out/<deck>/deck.json \
  --dry-run --strict
```

   問題がなければ 3 行の要約だけが出る。スライドごとのレイアウト一覧や、
   縮めたテキストの全件が要るときだけ `--verbose` を付ける。

6. Driveフォルダを先に作り、デッキを生成し、Specと図の編集ソースをアップロードする。
7. QAを選択した場合は `slide-qa` を実行し、最後にローカルQAファイルを削除する。
8. 最終版に対してだけPPTXまたは明細Spreadsheetを生成し、URL、検証、QA範囲を報告する。
   デッキと連携する計画モデルは例外で、spec より先に `build_model.py` で作る。シート変更後は
   再生成ではなく `sync_deck.py <deck>` で反映する。

通常は17枚以下を単一エージェントで作る。18〜20枚以上、または独立した複雑図が
複数ある場合に限りファンアウトを検討する。分割時は1エージェント2〜3枚、参照は
最大2セクションとする。

QA初回は全ページを確認する。修正後は変更ページと前後ページを確認し、共通レイアウト、
マスター、テーマ、フッター、ページ番号を変えた場合だけ影響ページまたは全ページへ広げる。
