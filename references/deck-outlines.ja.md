*[English](deck-outlines.md)*

# デッキの構成テンプレート

「何の図を描くか」の前に「どの順で何を話すか」。定番のデッキ構成と、
各セクションで使う部品の対応表。構成は間引いてよいが、**順序は保つ**こと
（結論を支える論点が先に出ていないと、後のスライドが宙に浮く）。

対話でどれを使うか決める手順は [references/interactive-intake.md](interactive-intake.ja.md)。
ここの見出しがそのまま選択肢になる。

各章の部品は**図を先に**挙げている。表を選ぶのは、3 つ以上の属性で値を
見比べる箇所だけ。それ以外は `references/slide-patterns.ja.md` の
「語る前に見せる」に従う。

| 型 | 向いている場面 | 標準の枚数 |
|---|---|---|
| [課題解決型の提案](#課題解決型の提案営業導入提案) | 営業・導入提案。相手の課題が起点 | 12〜20 |
| [新規事業・企画の社内提案](#新規事業企画の社内提案稟議) | 稟議・投資判断。承認者が読む | 20〜60 |
| [製品・サービス紹介](#製品サービス紹介) | 初回訪問・製品説明 | 10〜20 |
| [登壇・勉強会](#登壇勉強会技術解説) | 外部登壇・社内勉強会 | 15〜30 |

---

## 課題解決型の提案（営業・導入提案）

一番よく使う型。**相手の課題から始めて自社の話は後**に置く。「弊社は…」で
始まるデッキは読まれる前に閉じられる。

| # | セクション | 主なスライドと使う部品 |
|---|---|---|
| 0 | 表紙・アジェンダ | `COVER` + `storyline`（章タイトルを並べたアジェンダ） |
| 1 | 背景と現状 | `before_after`、`icon_flow`（現状の業務フロー）、`metric` |
| 2 | 課題 | `icons` 付きの `cards`（3 点に絞る）、`hbars` / `vbars`（課題の大きさを数値で）、`iceberg`（見えている問題と根本原因） |
| 3 | 打ち手 | `flow` / `steps`（打ち手の全体像）、`layers`（構成）、`cloud_zone` + `cloud_icon_row`（構成図） |
| 4 | 期待効果 | `vbars_grouped`（従来 vs 提案）、`metric`、`table`（定量効果の内訳） |
| 5 | 進め方 | `gantt`、`journey`（フェーズ） |
| 6 | 体制・費用 | `orgchart`、`table`（費目）、`vbars_stacked`（コスト構成） |
| 7 | 次のステップ | `flow`（今日決めること → 次回まで） |

- **課題は 3 点まで。** 5 点並べると全部が薄くなる。
- 効果の数値は**必ず算定根拠を `label` で添える**。根拠が無いなら書かない。
- 費用に触れないデッキは意思決定に乗らない。概算でも幅で示す。

---

## 製品・サービス紹介

| # | セクション | 主なスライドと使う部品 |
|---|---|---|
| 0 | 表紙 | `COVER` |
| 1 | 顧客の課題 | `icons` 付きの `cards`、`icon_flow` |
| 2 | 製品の位置づけ | `posmap`、`venn`（バリュープロポジション） |
| 3 | 特長（3 つ） | `asset_icon_cards` / `icons` 付きの `cards` |
| 4 | 仕組み・アーキテクチャ | `layers`、`cloud_zone` + `cloud_icon_flow`、`code_block` |
| 5 | 導入事例 | `testimonial`、`metric`、`before_after` |
| 6 | 次のステップ | `flow`、`journey` |

- 特長は **3 つに固定**する。機能一覧はここではなく Appendix。
- 日本語デッキで特長の帯ラベルに "Value Proposition" と書かない（「特長」と書く）。

---

## 登壇・勉強会（技術解説）

この節は登壇用の資料向け。読むための資料（分析・配布）は [consulting-format.ja.md](consulting-format.ja.md) に従う。本文 9〜10pt、2 階層までの箇条書き、1,800 文字までの太字の結論による要約、グラフ横の「主要な示唆」パネルを使う。

Presentation 系レイアウト（`CONTENT_PRESENTATION` / `TITLE_ONLY_PRESENTATION`）を使う。
**1 枚 1 メッセージ**。読み物ではないので本文は箇条書き 3 行までにし、説明は
スピーカーノートへ移す。仕様に `"density": "presentation"` を書くと、dry-run が
1 ページ全角 150 文字を目安に助言する。

| # | セクション | 主なスライドと使う部品 |
|---|---|---|
| 0 | 表紙・自己紹介 | `COVER`、`asset_icon` + `icons` 付きの `cards` |
| 1 | 今日話すこと | `storyline`（アジェンダ）、`flow` |
| 2 | 前提・背景 | `icon_flow`、`timeline` |
| 3 | 本題（3〜5 章） | `SECTION` で章を区切る。章ごとに `layers` / `code_block` / `linechart` |
| 4 | デモ・実例 | `code_block`、`cloud_icon_flow` |
| 5 | まとめ | `icons` 付きの `cards`（持ち帰ってほしい 3 点） |
| 6 | 参考資料 | `list`（URL 一覧。登壇デッキで文字だけにしてよい唯一のページ） |

- 章ごとに `SECTION` を挟む。挟まないと聴衆が現在地を見失う。
- コードは**画面で読める分量**まで削る（[references/code-blocks.md](code-blocks.ja.md) の高さ見積もり）。

---

## 新規事業・企画の社内提案（稟議）

出典: 才流「新規事業社内会議用プレゼンテーションテンプレート」の 15 セクション
構成を、このスキルの部品にマッピングしたもの。社内承認が目的のデッキは
「市場性 → 競争 → 収益 → リスク → 体制」の順で、承認者の不安を先回りして潰す。

| # | セクション | 主なスライドと使う部品 |
|---|---|---|
| 0 | 表紙・アジェンダ | `COVER` レイアウト + `storyline`（アジェンダ） |
| 1 | 背景 | `before_after`（現状 → 新規事業の影響）、`cards` |
| 2 | 課題と市場性 | `testimonial`（顧客インタビュー）、`table`（購買事例）、`cards` + `arrow`（悩み → 課題） |
| 3 | ターゲット・市場規模 | `posmap`（セグメンテーション）、`table`（ペルソナ比較）、`nested_circles`（TAM/SAM/SOM）、`linechart`（市場推移） |
| 4 | 事業内容 | `lean_canvas`、`cards`（料金プラン）、`venn`（バリュープロポジション）、`table`（エレベーターピッチ・ジャーニーマップ）、`pyramid`（顧客層別施策）、`steps`（階段設計） |
| 5 | 顧客の生の声 | `testimonial`、`cards` + `arrow`（声 → インサイト） |
| 6 | 競争環境 | `table`（競合一覧・KBF 比較）、`posmap`（現状 / 参入後の 2 枚） |
| 7 | スケジュール | `flow` か `journey`（中長期ロードマップ）、`gantt`（進め方。施策はその行にする） |
| 8 | 収益性 | `vbars` / `linechart`（損益・販売計画）、`flow` + `metric`（KPI の連鎖）、`table`（KPI 詳細） |
| 9 | 投資・コスト | `table`（費目一覧）、`vbars_stacked`（コスト構成の推移） |
| 10 | リスクと撤退ライン | `linechart`（ベスト / ワーストシナリオ）、`cards` + `arrow`（要因 → 対策） |
| 11 | 体制 | `orgchart`（プロジェクト体制）、`icons` 付きの `cards`（役割分担） |
| 12 | 実行方法 | `orgchart`（拡大後体制）、`table`（業務分担） |
| 13 | 関連法規 | `table`（Q&A 形式） |
| 14 | キーマン・有識者の声 | `testimonial` |
| 15 | 全社戦略との関連 | `cards` + `arrow`（中計目標 → 貢献） |

使い方のヒント:

- セクション区切りは `SECTION` ロールのレイアウトを使う（自分で描かない）。
- 8〜10 は承認者が最初に見る場所。数値は必ず出典か算定根拠を `label` で添える。
- ポジショニングマップは「現状」と「参入後（自社入り）」の 2 枚に分けると
  参入インパクトが伝わる（1 枚に押し込まない）。
- 全 15 セクションで 60 枚超になる。役員会 15 分なら 1・3・4・8・10 に絞り、
  残りは Appendix に回す。

### 収益・投資・リスク・体制は business-plan パックを使う

8〜12 は毎回同じ形になるので、`slide-templates/business-plan/` に 8 種の既製
テンプレートがある。部品から組み直さず、意味のあるスロットにデータを入れる:

| セクション | テンプレート | 何を答えるか |
|---|---|---|
| 8 収益性 | `revenue-plan` | 何年目にいくらの売上・利益になり、いつ黒字化するか |
| 8 収益性 | `sales-buildup` | 計画売上はどのドライバーの積み上げか、どこに依存するか |
| 9 投資・コスト | `cost-structure` | いくら必要で、費用は何にどの順で使われるか |
| 9 投資・コスト | `break-even` | どれだけ売れば赤字を脱するか、計画にどれだけ余裕があるか |
| 9 投資・コスト | `roi-payback` | 投じた資金はいつ回収でき、投資判断として見合うか |
| 10 リスク | `scenario-comparison` | 前提が振れると業績はどこまで動くか、最悪ケースは許容できるか |
| 10 リスク | `risk-register` | 何が計画を壊しうるか、どう手当てし、どうなったら止めるか |
| 11・12 体制 | `execution-structure` | 誰が実行し、どの役割に何人必要か |

```bash
.venv/bin/python scripts/render_slide_template.py \
    --template revenue-plan --data my-pl.json --out out/pl.json \
    --density print          # print=事業計画書、presentation=役員会での説明
```

数字の整合はテンプレート側のガードレールに書いてある。`sales-buildup` の合計 =
`revenue-plan` の売上高、`cost-structure` の人件費 = `execution-structure` の
人数、`scenario-comparison` の標準 = `revenue-plan`、という対応を必ず取る。

## 関連

- [対話でデッキの設計を確定する](interactive-intake.ja.md)
- [スライドパターン（骨格 × 中身）](slide-patterns.ja.md)
