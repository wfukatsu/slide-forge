*[English](feedback-log.md)*

# フィードバックログ

ルールの抜けが見つかったレビューの指摘を、ここに記録します。指摘ごとに、
それがどこに入ったか（参照文書のルール、スクリプトの検査、テスト、実例）を
書きます。同じ指摘が後の回で戻ってこないかを確かめるためです。戻ってきた
ら、最初の直し方の場所が違っていたということです（たいていは、検査が要る
ところを文章で済ませていた）。

## 回の追加のしかた

1. 1 回につき 1 つの表。日付と、もとになったデッキか変更を書きます（顧客名
   は書かない。このリポジトリは公開です）。
2. 指摘 1 つにつき 1 行。指摘はレビューした人の言葉を短くして残します。
3. 当てはまる列はすべて埋め、何も変えなかった列は `—` にします。「ルール」
   だけ埋まった行は、誰も検査しないルールです。検査できない理由を
   `judgment` と書けば、`references/evidence.ja.md` §9 の QA 項目に入ります。
4. 「確認」には、直す前の状態では失敗するテストか dry-run を書きます。

| 列 | 書くこと |
|---|---|
| 指摘 | レビューした人が言ったことと、そのページ |
| ルール | 指摘から作ったルールと、それを持つ参照文書 |
| 検査 | それを強制するスクリプトと指摘、その扱い（ブロック / 助言）。検査できないなら `judgment` |
| 実例 | 正しくできている実例 spec |
| 確認 | それがないと失敗するテスト |

## 第 0 回 · 2026-12-10 · hire-your-mck から取り入れたルール

slide-forge のデッキへのレビュー指摘ではありません。オープンソースの
[hire-your-mck](https://github.com/brianlee0113/hire-your-mck) スキル（MIT）の
ルールのうち slide-forge になかったものを、Google Slides の spec 向けに実装
し直したものです。

| # | 指摘 | ルール | 検査 | 実例 | 確認 |
|---|---|---|---|---|---|
| H1 | スライドの数字の出どころをたどれない | 数字はすべて、原文の引用と位置を持つデータポイントにする（`evidence.md` §3） | `evidence.py`: excerpt / 値が引用に含まれるか / locator（ブロック）、`{{dp:ID}}` でないタイトルの数字（ブロック）、それ以外の数字（助言） | `evidence-demo.json` | `test_evidence.AuditTest` |
| H2 | デッキを開かないと出典を確かめられない | ページごとのシート・生きた数式・出典をまとめた 1 冊のワークブック（`evidence.md` §6） | `build_sources.py` | `evidence-demo.json` | `test_evidence.WorkbookTest` |
| H3 | 計算した数字が再現しない | データポイントに対する `calc`。表示桁の丸めで照合 | `evidence.py` calc（ブロック） | `share_online`・`payback` | `test_a_calc_that_does_not_recompute_fails` |
| H4 | 推計に根拠がない、何で動くのかわからない | 推計は前提と根拠を書き、根拠を見せる。入力が 3 つ以上なら範囲を付ける。Sensitivity シート | `evidence.py`（ブロック）、`build_sources.py` の Sensitivity | `revenue`・`payback` | `test_an_estimate_on_three_inputs_needs_ranges` |
| H5 | ブログやベンダーの主張から取った数字 | 出典の tier。T4 は使えない、T3 は助言、古い版には理由が要る | `evidence.py` の tier / accessed / published | — | `test_sources_are_tiered_and_dated` |
| H6 | 引用した文がもうページにない | 納品前に Web の出典を開き直す | `verify_sources.py`。見つからなければ助言＋脚注＋評価 C | — | `test_evidence.VerifyTest` |
| H7 | 推測の数字を事実のように載せた | わからない値は「?」とシール。選択式で聞く。フルのデッキには残さない | `evidence.py` のプレースホルダ / `data_needed` / mode（ブロック） | — | `test_placeholders_need_a_sticker_and_block_a_full_deck` |
| H8 | タイトルだけでは話が通らない | 統括メッセージ、3〜5 章、本文スライドはどれか 1 章に順序どおり（`evidence.md` §4） | `storyline_audit.py`（ブロック） | `evidence-demo.json` | `test_evidence.StorylineTest` |
| H9 | タイトルが見出しやグラフの読み上げになっている | アクションタイトル: 判断の文、全角 40 文字分以内、句点なし。読み上げでなく示唆 | `storyline_audit.py` の長さ / 句点 / 見出しの語尾（ブロック）。読み上げかどうかは `judgment` | — | `test_titles_are_judgments` |
| H10 | 「3つの打ち手」なのに 4 項目ある | 数を表す語をスライド上のリストに合わせる | `storyline_audit.py`（ブロック） | `s-gates` | `test_a_count_word_matches_a_list` |
| H11 | タイトルの数字がスライドのどこにもない | タイトルの数字はスライド上で示すか、そこから計算する | `storyline_audit.py`（ブロック） | `s-demand` | `test_a_title_number_is_shown_or_built_on_the_slide` |
| H12 | どのスライドも同じ「示唆」の箱で終わる | `so_what` は本文スライドの 2 割まで、3 枚続けない | `storyline_audit.py`（助言） | — | `test_so_what_is_rationed` |
| H13 | 推奨が一度も反論にさらされていない | 反論チェック: 制約、最も強い代案、崩れる閾値、ベース/ストレス、本編に載る 2〜5 個のゲート、振り分けた指摘（`evidence.md` §5） | `storyline_audit.py`（ブロック） | `evidence-demo.json` | `test_evidence.DecisionAuditTest` |
| H14 | データ作業のあとで話を変えている | データ作業の前にストーリーを承認する。最初の下書きはゴーストデッキ | 作業順序 — `judgment` | — | 契約 eval `evidence-deck-receipts-and-audit` |

## 第 1 回 · 2026-12-10 · 作例を公開データで作り直したときの指摘

hire-your-mck の作例と同じ作り方（調査、13 ページ、実在の日本の公開データ、
架空の会社）で作り直したときに、サムネイル QA と下書きのレビューで見つけたもの。

| # | 指摘 | ルール | 検査 | 実例 | 確かめるテスト |
|---|---|---|---|---|---|
| R1 | 横の箇条書きで、折り返した行ごとに点が付いた | 文節での改行は、ネイティブの箇条書きの中には入れない | `pages.bullet_list`（`phrase_wrap=False`） | `s-shortage` | `test_bullet_list.test_a_long_japanese_item_is_not_split_into_two_items` |
| R2 | 提案値だけのページに「出典: —」が出た | 根拠の注だけのときは、空の出典行を出さない | `evidence.substitute`・`pages.source_note` | `s-gates` | `test_evidence.BuildDeckTest.test_a_page_of_proposals_only_gets_notes_without_a_source_line` |
| R3 | 競合の表の事実に、宣言済みの発表資料が引かれていなかった | 数字でない記述は引用つきの `claims` にし、注から引く | `evidence.py`：未知の cite（失敗）、どこからも引かれない出典・記述（助言）。`verify_sources.py` が記述も確かめる | `s-competitors` | `test_evidence.ClaimTest` |
| R4 | 出典の多いページが、出典の文字数で文字量の上限を超えた | 出典注は本文の文字量に数えない | `visual_density.page_width` | `s-competitors` | `test_evidence.DensityTest` |
| R5 | PDF の出典がすべて読めず、図の数字が見つからなかった | `pdftotext` で代替する。図の数字は PDF の本文ではなく図のデータ（CSV）を引く | `verify_sources.py` | `wp26csv` | `test_evidence.VerifyTest` |
