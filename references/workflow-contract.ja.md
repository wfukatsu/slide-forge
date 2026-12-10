*[English — normative](workflow-contract.md)*

# デッキ生成のワークフロー契約

これはエンドツーエンドのデッキ生成における唯一の共通契約である。Claude Code を
主たる配布ホストとし、Codex と Antigravity は薄いホスト適合レイヤーを通じて同じ
`skills/` と Python エンジンを使う。

**この日本語版は理解のための訳であり、実行時の正本は英語版
[`workflow-contract.md`](workflow-contract.ja.md) である。** 差異があれば英語版が優先する。

## 必須の状態

1. **ルーティング** — 生成スキルをちょうど 1 つ選び、そのスキルを最後まで読む。
2. **インテイク** — 欠けている分岐判断だけを聞く。[interactive-intake.md](interactive-intake.ja.md) は該当する
   質問群だけを読む。先に `config/settings.json` を読み（`scripts/settings.py --show`）、
   そこで答えが出ている質問は落とす — Gemini 画像生成の可否と、成果物を Google Slides
   に出すかローカルの `.pptx` に出すか（[references/settings.md](settings.ja.md)）。
3. **承認** — ページ数・レイアウト・すべてのアクションタイトルを提示する。利用者が
   既にそのアウトラインを提示・承認している場合を除き、承認前にデッキを書かない。
4. **執筆** — 仕様またはデッキモジュールを作る。色と書体はテンプレートのデザインシステム
   （`references/design-system.ja.md`）が決める。役割で表せる色や書体を、仕様に直接書かない。
   選んだ部品が必要とする参照だけを読み、
   生成スキル内のルーティング表に従う。
   デッキの数値をスプレッドシートに追従させる場合（計画・シミュレーション）は、
   先にモデルを作る（`spreadsheets` スキル、`build_model.py`）。spec は
   `{{sheet:名前}}` と `sheetsChart` でそれを参照する（[sheets-link.md](sheets-link.ja.md)）。
   デッキの数字や推奨を説明できる必要がある場合（提案・価格・取締役会や
   ステアリングコミッティの判断）は、すべての数字を出典か計算に結びつけ、
   ストーリーと反論チェックを加える（[evidence.md](evidence.ja.md)）。必要かどうかは
   それを求めるスキルに書いてある。
5. **検証** — API への書き込み前に、必ずオフラインの strict 検証を実行する。
6. **生成** — 先に Drive フォルダを作り、生成して編集可能なソースをアップロードする。
   生成に失敗したら、その実行が作った不完全なデッキを削除する。
7. **確認** — QA が選択されていれば `slide-qa` に従い、ローカルの QA ファイルを消す。
8. **納品** — デッキが最終版になってから、任意の PPTX ・スプレッドシートのスキルを
   実行する（デッキと連携する計画モデルは例外で、手順 4 で作成済み）。出典つきの
   デッキは生成前に Web の出典を再確認し（`verify_sources.py`）、出典ワークブック
   （`build_sources.py`）をデッキの隣に置いて納品する。URL、ローカル成果物、QA の範囲と結果、後片付けを報告する。
   `output: local` の場合、ジェネレーターが最後の実行で既に `.pptx` を書き出しているので、
   再度エクスポートせずそのパスを報告する。

アウトライン承認の後は、納品まで追加の承認ゲートを設けずに進める。ただし認証情報の
不足、外部権限、破壊的操作の対象が曖昧な場合、スコープが実質的に変わった場合は、
改めて利用者の入力を求めてよい。

## 不変条件

- 利用者所有のデッキをその場で編集する前にスナップショットを取る。
- デッキ全体の置換は破壊的操作として扱う。`build_deck.py --into` を許すのは、完全な
  ソース仕様が存在し、対象がマスターではなく生成されたデッキだと確認でき、スナップ
  ショットが成功し、かつ全ページ置換を利用者が明示的に承認した場合に限る。1 ページの
  編集・挿入・修正の依頼は、素の `--into` を許可しない。局所修正は
  `--into <deck> --update-slides <pages>` に回す。部分更新でも、完全なソース仕様・
  スナップショット・strict 検証・テンプレート一致・実ページ数一致は必要であり、
  未選択のページは保たれるが、置換されたページには新しい ID が割り当てられる。
- 認証情報・トークン・API キー・営業台帳の内部情報を露出させない。
- 特定個人への評価や社内向け営業資料を、顧客提示物に入れない。
- API の成功は視覚 QA ではない。
- ソースを直して再生成する。生成物だけにパッチを当ててソースの欠陥を隠さない。
  `sync_deck.py` はパッチではない。spec がバインドした箇所にスプレッドシートの値を
  反映するだけで（書き込み前に編集前のリビジョンを表示する）、spec とデッキは一致したまま。
- 顧客提示用の最終 URL を 1 つに保ち、その実行中に作った旧版を削除する。

## 参照の段階的読み込み

スキルが名前を挙げたファイルをすべて先読みしてはいけない。選んだ `SKILL.md` を
完全に読み、そのうえでタスクが有効化した参照だけを読む。

| きっかけ | 読むもの |
|---|---|
| インテイクの判断が欠けている | [interactive-intake.md](interactive-intake.ja.md) の該当節 |
| 仕様スキーマ・プレースホルダ | [template-schema.md](template-schema.ja.md) |
| ブランドの色・書体、テンプレートの `designSystem` / `format` | [design-system.md](design-system.ja.md) |
| Canvas・コネクタ | [diagrams.md](diagrams.ja.md)。合致するレシピがあるときだけ [diagram-cookbook.md](diagram-cookbook.ja.md) を足す |
| グラフ・表 | [charts.md](charts.ja.md) の該当節 |
| スプレッドシートと連携する数値・グラフ | [sheets-link.md](sheets-link.ja.md) |
| 出典が必要な数字、ストーリー、ゴーストデッキ、反論チェック | [evidence.md](evidence.ja.md) |
| ELI5・はじめての人向けのやさしいデッキ（`readingLevel: eli5`） | [eli5.md](eli5.ja.md) |
| ビジネスフレームワーク | [patterns.md](patterns.ja.md) の該当節 |
| ページの骨格 | [slide-patterns.md](slide-patterns.ja.md) の該当節 |
| 出来合いの 1 枚テンプレート（`$template`） | `list_slide_templates.py --tag <term>` で探し、そのテンプレートの `template.json` でスロットを見る。[slide-template-catalog.md](slide-template-catalog.ja.md) は描画画像を見るときだけ開く |
| セミナー・イベント告知の図 | [events.md](events.ja.md) の該当節 |
| カレンダーの図（月間、日単位ガント、日次タスク、週間、スプリント、年間、期限カウントダウン、日次ヒートマップ、当番表） | [calendars.md](calendars.ja.md) の該当節 |
| 名前でピクトグラム・アイコンを指定 | 有効な名前は `illustrations.py --list`（または `--search <term>`）、配置は [diagrams.md](diagrams.ja.md) |
| 画像・画像枠 | [images.md](images.ja.md) の該当節 |
| クラウドアイコン | [cloud-icons.md](cloud-icons.ja.md) の該当節 |
| コードブロック | [code-blocks.md](code-blocks.ja.md) |
| API エラー・実測された制約 | [api-notes.md](api-notes.ja.md) を検索し、解決しないときだけ [google-slides-api.md](google-slides-api.ja.md) |
| 大規模・複雑な執筆や QA | [parallel-generation.md](parallel-generation.ja.md) の該当節 |
| 視覚 QA | `slide-qa/SKILL.md` と [validation.md](validation.ja.md) のゲート 2 |

長い参照はまず該当見出しを検索する。1 つの節で答えが出るときに、カタログや API
マニュアルを通読しない。

## 委譲の方針

委譲は所要時間と主エージェントのコンテキストを最適化するものであって、総トークン
量を減らすものではない。通常のデッキは 17 ページまで 1 エージェントで作成する。
18〜20 ページを目安にページ単位のファンアウトを検討し、それより早い分割は、独立した
ページ群がそれぞれ異なる複雑な図を必要とする場合に限る。各ワーカーに渡すのは、
関連する 2〜3 ページと、名前を指定した参照節を最大 2 つまで。

画像が主コンテキストを圧迫する場合は、QA をレンジに分割してよい。ワーカーが返すのは
所見のみで、画像の説明や生成した JSON は返さない。

委譲が使えない、または禁止されている環境では、同じ手順を逐次実行する。出力と検証の
挙動は変わらず、所要時間と主コンテキストの消費だけが増える。

## 視覚 QA の範囲

- 初回 QA パス: 全ページを検査する。
- ページ単位の修正後: 変更したページとその前後を検査する。
- 共有レイアウト・共通部品の修正後: それを使っている全ページを検査する。
- マスター・テーマ・フッター・ページ番号の変更後: 全ページを検査する。
- サムネイルを開く前にオフライン監査を実行する。避けられる画像確認を減らせるが、
  初回の目視パスの代わりにはならない。

## 関連

- [対話でデッキの設計を固める](interactive-intake.ja.md)
- [Codex 互換性](codex-compatibility.ja.md)
- [検証ゲート](validation.ja.md)
- [ページ単位の分担生成](parallel-generation.ja.md)
