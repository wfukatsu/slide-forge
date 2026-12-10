*[English](README.md)*

# slide-forge

Claude Code を主ホストとするエージェント駆動 Google Slides デッキ生成。Codex と
Antigravity は薄いホスト互換レイヤーを通じて同じ共有スキルを利用する。共有 Python
エンジンの上に、25 の生成/支援スキルと 1 つのエンドツーエンドワークフローを載せる。
Claude Code のプラグインコマンドと共有 `skills/` を動作の正本とし、ホスト固有文書へ
ワークフローを複製しない。コーポレートテンプレートのデッキ、ゼロからのアーキテクチャ図、デザイン
仕様からのテンプレート作成、生成前の検証、任意のサムネイルベース視覚 QA
（既定で有効）、PowerPoint（`.pptx`）エクスポート、見積もり・BOM 向けの
明細スプレッドシート（Excel / Google Spreadsheet）までをカバーする。

```
intake → author (spec JSON or Python) → validate (offline, free) → generate → visual QA (opt-in, default on) → cleanup → PPTX export (opt-in)
                                            ↑____________fix_____________________|
```

## 目次

- **マシンを用意する** — [動作要件](#動作要件) · [セットアップ](#セットアップ) · [Claude Code プラグインとしてのインストール](#claude-code-プラグインとしてのインストール) · [Codex での利用](#codex-での利用)
- **デッキを作る** — [クイックスタート: テンプレート駆動](#クイックスタートテンプレート駆動) · [コードファースト](#クイックスタートコードファースト) · [スライドテンプレート](#クイックスタートスライドテンプレート) · [エンドツーエンドワークフロー](#エンドツーエンドワークフロー)
- **何を作るか選ぶ** — [スキル](#スキル) · [スライドパターンカタログ](#スライドパターンカタログ) · [サンプル](#サンプル)
- **挙動を知る** — [テキストの適合](#テキストの適合) · [出典のある数字](#出典のある数字) · [リポジトリ構成](#リポジトリ構成) · [ライセンス](#ライセンス)

はじめての場合は [セットアップ](#セットアップ)から。
[ガイド付きセットアップのプロンプト](#ガイド付きセットアップ--このプロンプトをコピーする)を
エージェントに貼り付けて 4 つの質問に答える方法でもよい。

このファイルの外に 2 つの入口がある:
[`references/commands.md`](references/commands.ja.md) は `/forge`・`/account`・
`/visit` の 3 コマンド、[`references/README.md`](references/README.ja.md) は
参照ドキュメント 49 本の索引である。

## スキル

スキルは 25 種。それぞれの完全な契約 — 入力・ルール・ガードレール — は
`skills/<name>/SKILL.md` にある。下の表は「何のためのものか」「他と何が違うか」
だけを示す。

**デッキを生成する**

| スキル | 何をするか |
|---|---|
| `google-slides-template` | 登録済みの Google Slides マスターからデッキを生成する: 対話的インテイク、テンプレート解析・登録（`template.json`）、`--dry-run` 検証つきの仕様作成、大規模デッキのページ分割執筆、生成。**メインのワークフロー。** |
| `google-slides` | コーポレートマスターを使わないデッキ生成。仕様パス（`templates/blank-16x9.json`、エンジンは同一）と、コードファーストパス（`deckkit.py` + コネクタの多い図向けのオフライン検証）。 |
| `nexus-report-slides` | **nexus-architect** プロジェクトのレポートと UI モックから説明デッキを作る（パイプラインが途中でも可）。構造図は mermaid、UI モックはヘッドレス Chrome で画像化。プロジェクトは読むだけで書き込まない。 |
| `scalar-product-slides` | `scalar-2026` テンプレートによる Scalar Inc. の会社・製品・機能デッキ。 |
| `scalar-proposal-slides` | 顧客の課題を起点とする顧客別 Scalar ソリューション提案: ヒアリングチェックリスト、課題 → 製品マッピング、書き換え可能な実例つきの課題解決型構成。 |

**テンプレートとフレームワーク**

| スキル | 何をするか |
|---|---|
| `template-forge` | デザイン仕様 — ブランドカラー、フォント、ロゴ、フッター — から**新しいテンプレート（マスター）**を作成・登録する。Slides API はマスターを作れないため、ベースをコピーして再スタイルし、結果を `templates/<id>.json` に登録する。デザインプリセットを 3 つ同梱。 |
| `design-system` | ブランドの**色・グラフの配色・書体**を DTCG のトークンファイルで 1 か所に持ち、テンプレート・スプレッドシートのグラフ・draw.io の図に適用する。コントラストと色覚の多様性での見分けやすさを検証し、テンプレートとのずれも確認する。 |
| `slide-template-creator` | 意味づけされた入力スロット・作例・オフライン検証・カタログプレビューを備えた、再利用可能な**1 枚ものコンテンツテンプレート**を作成・登録する。`slide-templates/` 配下に置かれ、Slides のマスターからは独立している。 |
| `current-state-analysis` | 提供された材料に**現状分析・課題特定のフレームワーク**を適用する: PEST、Five Forces、業務プロセスのペインポイント、ロジックツリー、KPI ツリー、なぜなぜ、フィッシュボーン、パレート、As-Is/To-Be ギャップ、インパクト×工数マトリクス。事実は図に、解釈は示唆に置き、出典は必須。 |
| `pricing-strategy` | Nagle & Müller の価値ベースの方法で、根拠の数字が付いた価格の推奨を出す: セグメント別の経済的価値、価格変更の損益分岐、顧客規模別の価格構造、競合への対応、ギブ・ゲットの値引きポリシー。同梱の計算スクリプト（`scripts/pricing/`）は `pricing` テンプレートパック用のスロットデータも書き出す（計算ロジックのスライドは任意）。 |
| `analysis-template-creator` | **分析フレームワークのテンプレート**そのもの（`slide-templates/analysis/`）とその描画プリミティブを作成・保守する — 1 テンプレート 1 問い、事実と解釈のスロット分離、出典必須、誤用ガードレール。 |
| `calendar-slides` | 日付つきのタスク・予定を**カレンダースライド**にし、`slide-templates/calendar/` パックを保守する: 月間カレンダー、日単位ガント、日次タスクリスト、週間タイムテーブル、スプリントカレンダー、年間カレンダー、期限カウントダウン、日次ヒートマップ、当番表。日本の祝日データを同梱し、長い期間はページに分割する。月単位の計画（`planning/gantt-schedule`）やマイルストーン年表には使わない。 |

**営業ワークフロー（社内）**

| スキル | 何をするか |
|---|---|
| `b2b-account-maps` | B2B ソフトウェア商談の帰趨を左右する 2 つのマップ: 購買委員会の**インフルエンスマップ**（影響力 × 賛否）と、MEDDPICC の各項目を確認済み / 一部把握 / 推測で塗り分ける**ディスカバリーマップ**。加えて委員会テーブル、承認経路、ペインチェーン、ギャップ一覧。顧客提示用ではなく社内の作業成果物。 |
| `scalar-account-plan` | 顧客ごとに 1 つの**営業台帳**を維持し — 発言 / 観察 / 推測のラベルつき事実、購買委員会、MEDDPICC、ペインチェーン、Exit 条件と顧客側エビデンス — それを **URL の変わらない** 9 ページの活動計画として描く。未回答のレビュー質問は期限つきアクションになる。 |
| `scalar-account-planning-session` | 台帳が既にカバーしているアカウントの、年次 **Account Planning Session** デッキ: フル Plan Document と 9 ページのエグゼクティブレビューを 1 つの `aps.json` から作る。各提案を顧客の中期経営計画に結びつけ、次に誰と会うべきかを導く。 |
| `scalar-ae-materials` | 商談フェーズ（0–6）× 相手 × 目的でルーティングして**1 回の訪問の資料**を作り、顧客提示のワンページャー・社内向け訪問計画・ウィンプラン・稟議パケットが同じファイルにならないようにする。未確認の情報が顧客の目に触れないことを生成前に確認する。 |
| `scalar-deal-intake` | 議事録・メール・Slack・CRM エクスポートといった生の材料を、**ステージ別記録（0〜6）・ヒアリングシート・商談ログ**に整理する。事実には必ず出典と確度を付け、ゲートは顧客側の証拠がある場合だけ通す。Markdown のみでスライドは作らない。 |
| `scalar-nurture-intake` | ウェビナー・問い合わせ・資料ダウンロード・展示会メモといった**商談化前のシグナル**を、セグメント定義・5 段のナーチャリングトラック・コンテンツ台帳に整理する。扱うのはセグメントという**型**で、個人名・会社名は書かない。Markdown のみ。 |
| `hearing-sheet` | ヒアリングシートをデータとして持つ。**JSON を正本**に Markdown / Excel / Google Spreadsheet を出し、設問の安定 ID でどれも読み戻せる。返ってきた回答は黙って上書きせず競合を検出して取り込み、未確認のものを一覧にする。 |
| `hearing-slides` | 伝えるためではなく**集めるため**のスライドを、ヒアリングシートの空きから作る: 議題、こちらの理解、その場で記入する欄、当てはまるものを聞くページ、回答先。**材料が無いページは推測で埋めずに作成を拒否する。** 顧客提示物のみ。 |

**図・QA・納品**

| スキル | 何をするか |
|---|---|
| `drawio-diagrams` | 密度の高いクラウドアーキテクチャ / データフロー / ネットワーク図を draw.io で作成し、ヘッドレスで PNG 化して QA し、デッキに挿入する。編集可能な `.drawio` はデッキの隣にアーカイブされる。 |
| `image-slots` | **既存**デッキの空の画像フレームを AI 生成画像で埋める。テンプレート登録と同じ 3 通りの方法でフレームを見つけ、任意のデッキ URL で動く — slide-forge が生成していないデッキも含む。 |
| `slide-qa` | 生成済みデッキのサムネイルベース**視覚 QA**: 全ページを欠陥チェックリストに照らして点検し、修正と再生成のループを回し、最後にローカルの QA ファイルを削除する。初回パスは 6〜8 枚のレンジに分けて委譲し、所見をテキストで返させるため、ページ画像は主コンテキストに載らない。 |
| `pptx-export` | 生成済みデッキを納品形式として **PowerPoint** にエクスポートする。Drive の 10MB エクスポート制限は自動でフォールバックする。ゼロからの PPTX 作成は `document-skills:pptx` の担当。 |
| `spreadsheets` | **見積もり・BOM・コスト内訳**の明細を、1 つの JSON 仕様から Excel および/または Google Spreadsheet として生成する: 型付きカラム、実数式、`--dry-run` 検証、URL を保ったままのインプレース更新。 |
| `settings` | `config/settings.json` の 2 つのスイッチを選択式の対話で確認・変更する: Gemini による画像生成を使うか、成果物を Drive / Slides に出すかローカルの `.pptx` に出すか。認証情報には触れない。 |

## エンドツーエンドワークフロー

`forge` ワークフローはパイプライン全体を 1 つの連続した流れとして実行する:
適切な生成スキルへのルーティング → 対話的インテイク（視覚 QA と出力形式の
選択を含む）→ アウトライン承認 → 仕様 + オフライン検証 → 生成 →
`slide-qa` による視覚 QA（選択時）→ QA ファイルの後片付け → `pptx-export` に
よる PPTX エクスポート（選択時）→ 最終報告。

- Codex: `forge` スキルを名前で呼び出す。
- Claude Code: `/forge` または `/slide-forge:forge` を使う。
- Antigravity: `.agents/skills/` から該当する共有スキルを使う。

3ホストとも [references/workflow-contract.md](references/workflow-contract.ja.md) に従う。選択した生成スキルを1つだけ
最後まで読み、その後はタスクが有効化するreferenceの該当節だけを読む。

ホスト互換レイヤー、コマンド、スキル、共通契約を変更した後は次を実行する。

```bash
.venv/bin/python scripts/validate_agent_contracts.py
```

既存のslide-forgeデッキで指定ページだけを再生成する場合も、完全なSpecを正本として
live実行前にstrict dry-runを行う。

```bash
.venv/bin/python scripts/build_deck.py --template templates/<id>.json \
  --spec out/<deck>/deck.json --into <deck-url> --update-slides 3,7 \
  --dry-run --strict
```

`--dry-run` を外す前にsnapshotを取得する。未選択ページ、デッキURL、タイトル、Drive
フォルダは変わらない。置換ページには新しいslide IDが付くため、そのページのコメントと
旧IDへのリンクは維持されない。`--update-slides` なしの `--into` は引き続き、明示承認を
得た全ページ置換専用である。

### Account Executive ワークフロー

成果物がデッキではなく AE の次のアクションになる営業側は、さらに 2 つの
コマンドがカバーする:

- `/account <顧客名>` — 顧客の活動計画を作成・更新する。台帳を読み、直近の
  ミーティングで分かったことを記録し、プレイブックの 10 のレビュー質問を
  照合し、未回答のものを期限つきアクションに変換して、同じ活動計画デッキの
  中身を差し替える（共有リンクはそのまま使い続けられる）。
- `/visit <顧客名>` — 1 回の訪問を準備する。フェーズ × 相手から適切な資料
  タイプへルーティングし、顧客提示物と社内資料をファイルもフォルダも分けた
  まま生成・格納し、訪問結果を台帳へ書き戻して活動計画を更新する。

どちらも情報源は `accounts/<AE 名>/<顧客名>/account.json`（git-ignored）に
一本化し、出力は `<Drive ルート>/<AE 名>/<顧客名>/` 配下に格納する。
Drive ルートは最初に一度だけ聞かれ、`config/sales.json` に記憶される。
フェーズ、ゲート ID、5 つの資料タイプ、10 のチェックポイントはすべて
`references/scalar/sales-playbook.ja.md` にある。

Scalar 製品の事実と価格 — 機能・エディション・バージョン・リリース状況・課金モデル・
定価・Pod 数の数え方 — は、記憶や Web 検索ではなく OKF バンドル
([OKF-ScalarDB-ScalarDL](https://github.com/wfukatsu/OKF-ScalarDB-ScalarDL)) から取る。
所在と引用ルールは `references/scalar/okf-bundle.ja.md`。バンドルは公開リポジトリなので
定価は引用してよい（定価・税抜と明示し、参考見積の材料として扱う）。「非公開」と
書かれている項目は引用しない。

## クイックスタート（テンプレート駆動）

```bash
.venv/bin/python scripts/list_templates.py                 # registered templates
.venv/bin/python scripts/build_deck.py \
    --template templates/scalar-2026.json --spec deck.json --dry-run --strict
.venv/bin/python scripts/build_deck.py \
    --template templates/scalar-2026.json --spec deck.json
.venv/bin/python scripts/fetch_thumbnails.py <URL> --out out/qa   # visual QA (slide-qa skill)
.venv/bin/python scripts/cleanup_qa.py                            # delete QA files when done
.venv/bin/python scripts/export_pptx.py <URL> --folder <FOLDER>   # optional PPTX delivery (pptx-export skill)
```

`--dry-run` は問題がなければ 3 行の要約だけを出す。スライドごとのレイアウト一覧や
自動フィットしたテキストの全件が要るときは `--verbose` を付ける。失敗時は、
スライド番号だけが違う指摘はまとめて 1 件として該当ページ番号とともに報告される。

新しいマスターの登録: `scripts/inspect_template.py <URL> --emit templates/<id>.json --name <id>`
を実行し、推測されたロールを手で確認する（google-slides-template スキル参照）。

## クイックスタート（コードファースト）

デッキは 1 つの Python モジュール、関数は 1 枚のスライド。
`examples/pattern-gallery/deck.py` と `references/diagram-cookbook.ja.md`
を参照。

```bash
.venv/bin/python scripts/validate_layout.py mydeck.py --quiet   # offline checks, no API calls
.venv/bin/python scripts/render_deck.py     mydeck.py           # validates, then generates
```

`--quiet` を付けると、問題がなければ何も出力しない。自動フィットされた
テキストを確認したいときは外す。どちらの場合も、問題があれば終了コードは 1 で、
問題そのものは必ず出力される。

`validate_layout.py` は、フッターへの侵入、スライド外のジオメトリ、
タイトルの折り返し、浮いた/埋もれたコネクタ端点、後から描かれた図形の
背後に隠れたテキスト、テキストのあふれを — API 呼び出しの前に — 検出する。
これが判定できないこと（矢印の経路、コントラスト、図が伝わるかどうか）を
担うのが `slide-qa` スキルのサムネイル QA:
`references/validation.ja.md` を参照。

## クイックスタート（スライドテンプレート）

`slide-templates/` には 15 パック・116 種の 1 枚ものテンプレートがある。座標では
なく意味のある入力スロットを受け取って 1 枚分の spec を生成するので、登録済みの
どのマスターとも組み合わせられる。

```bash
.venv/bin/python scripts/list_slide_templates.py --pack analysis   # 登録済み一覧
.venv/bin/python scripts/validate_slide_templates.py --pack analysis   # オフライン検証
.venv/bin/python scripts/render_slide_template.py \
    --template swot-analysis --data my-swot.json --out out/swot.json \
    --density print                                # 配布資料 / 登壇スライド
```

`--density` は `$density` バリアントを宣言しているテンプレート（`read-alone`
と `business-plan` パック）にだけ効き、それ以外は無視する。全テンプレートはレンダリング画像つきで
[`references/slide-template-catalog.ja.md`](references/slide-template-catalog.ja.md)
にカタログ化してある。

**デッキ仕様からテンプレートを名指しする。** スライドに `$template` を書くと、その
テンプレートが 1 枚に展開される。`data` のキーは各テンプレートの**入力**表にある
スロット名で、型・必須・制約つきでカタログに載っている。

```json
{
  "slides": [
    {
      "$template": "swot-analysis",
      "data": {
        "title": "自社の戦略ポジション",
        "quadrants": ["強み: …", "弱み: …", "機会: …", "脅威: …"],
        "insight": "…",
        "source": "2026 年 3 月 経営会議資料"
      },
      "notes": "スピーカーノート（任意）"
    }
  ]
}
```

`$template` / `data` / `density` / `lang` 以外のキーは展開後のスライドに上書きで合流するので、
`notes` を足したり `layout` を差し替えたりできる。密度はスライドの `density` → spec の
`density` → テンプレート既定の順に決まる。展開は検証・生成・`--into` のどれよりも前に
走るため、`--dry-run --strict` でそのまま検査でき、入力が足りなければ生成前に落ちる。

**スライドに出る語の言語は `lang` で決める。** テンプレートが自分で刷る語（表の見出し、
軸の両端、`出典:` のような添え物）は `slide-templates/i18n/<lang>.json` から引く。
`data` に書いた内容そのものは翻訳されない — 言語を切り替えても原稿はそのまま出る。

```json
{ "lang": "en", "slides": [{ "$template": "gap-analysis", "data": { … } }] }
```

`lang` はスライド単位でも spec 全体でも書ける（スライド → spec → 既定の `ja` の順）。
図形を直接描く部品（`source_note` の `出典`、カレンダーの曜日見出しなど）も同じ resource
を見るので、1 枚の中でテンプレートと図の言語が食い違うことはない。訳が無いキーは既定
言語のまま出るので、未翻訳は空欄ではなく日本語として目に見える。1 枚だけ描くときは
`render_slide_template.py --lang en`。

## Claude Code プラグインとしてのインストール

このリポジトリはプラグインマーケットプレイスを兼ねる
（`.claude-plugin/marketplace.json`、25 スキルすべてを束ねた 1 プラグイン）:

```
/plugin marketplace add wfukatsu/slide-forge
/plugin install slide-forge@slide-forge
```

スキルは `slide-forge:<skill-name>` として、パイプラインコマンドは
`/slide-forge:forge` として使えるようになる。インストール後、プラグイン
ルート（`${CLAUDE_PLUGIN_ROOT}`）の中で後述のセットアップを実行すること —
venv、OAuth 認証情報、クラウドアイコンはマシンローカルであり、同梱されない。
[ガイド付きセットアップのプロンプト](#ガイド付きセットアップ--このプロンプトをコピーする)を使えば対話的に進められる。
別の方法として、リポジトリをクローンして `skills/*` を `~/.claude/skills/`
にシンボリックリンクしてもよい（開発中に使っている構成）。ただし 2 つの
方法はどちらか一方だけを選ぶこと。両方使うとスキルが二重に列挙される。

## Codex での利用

Codex も同じスキルと Python エンジンを使う。リポジトリのクローンでは、
`.agents/skills/` のエントリが 25 の生成/支援スキルすべてと、エンドツー
エンドの `forge` スキルを公開する。リポジトリルートから Codex を起動し、
`forge` を名前で呼び出せばよい。Claude 固有の `/slide-forge:forge`
コマンドやプラグインマーケットプレイスのマニフェストは不要。

プロジェクト全体の Codex 向け指示は [AGENTS.md](AGENTS.ja.md) にある。ホストツールの
マッピング、エージェント委譲が使えない環境向けの逐次フォールバック、
セットアップの詳細は
[`references/codex-compatibility.md`](references/codex-compatibility.ja.md)
に記載している。

`.agents/skills/*` のシンボリックリンクは `skills/*` を指しているため、
Codex と Claude Code はコピーを二重管理せず、同じスキル定義を読む。

リポジトリルートから、Codex に `forge`・`google-slides`・`slide-qa`
スキルの列挙や利用を頼んで、スキル発見を確認するとよい。Codex に
Claude プラグインのインストールは不要。

## 動作要件

- **Python 3.10+**（macOS / Linux）
- Google Slides / Drive のファイルを作成できる Google アカウント
- **draw.io desktop** — `drawio-diagrams` スキルでのみ必要:
  `brew install --cask drawio`（エクスポートスクリプトは
  `/Applications/draw.io.app` のアプリバンドル内バイナリも見つける）
- **mermaid CLI** — `nexus-report-slides` スキルでレポートの構造図を
  画像化するときだけ必要: `npm i -g @mermaid-js/mermaid-cli`（Node.js が要る。
  エクスポートスクリプトは `PATH` 上の `mmdc` を探す）
- **Google Chrome** — `nexus-report-slides` スキルで製品 UI モックを
  撮影するときだけ必要: `PATH` 上の `google-chrome` / `chromium` / `chrome`、
  macOS なら `/Applications/Google Chrome.app`、または `$CHROME_BINARY`
- Gemini API キー — 任意の AI 画像生成でのみ必要

## セットアップ

コマンドはすべて slide-forge のルートから実行する: Codex やローカルの
Claude 構成ではクローンしたディレクトリ、Claude プラグインとしての
インストールでは `${CLAUDE_PLUGIN_ROOT}`。

**一部のものはコミットされておらず、各自のマシン上で生成する** — クラウド
ベンダーアイコンとスライドマスターがそれにあたる。サイズが大きい（マスターは
1 つ 6–8MB）、マシン固有、あるいは当方に再配布権がないため、リポジトリは
ファイルそのものではなく生成する手段を同梱している。クローンは、必要な
下記の手順を実行して初めてフルに使える状態になる。

| ここで生成されるもの | コミットしない理由 | 手順 |
|---|---|---|
| `assets/cloud-icons/` | AWS / Google Cloud / Azure が再配布を許可していない | [4](#4-クラウドベンダーアイコンクラウドアーキテクチャ図を描く場合のみ) |
| `templates/masters/*.pptx` | 1 つ 6–8MB。マスターは*自分の* Drive にあって初めてコピーできる | [5](#5-スライドマスターcopy-モードのテンプレート用) |

### ガイド付きセットアップ — このプロンプトをコピーする

下の手順 1〜8 がリファレンス。案内されながら進めたい場合は、slide-forge の
ルートを作業ディレクトリにしてエージェント（Claude Code、Codex など）を
起動し、次のプロンプトを貼り付ける。何を使うつもりなのかを先に尋ね、その
回答から必要になる手順だけを実行し、ブラウザでの作業はこちらに返してくる。

```text
このマシンで slide-forge を初めてセットアップして。

作業は slide-forge のルートで行う — クローンしたディレクトリ、Claude
プラグインなら ${CLAUDE_PLUGIN_ROOT}。そこにある README.ja.md の
「セットアップ」節を読むこと。手順 1〜8 が正典なので、独自に判断せず
そのとおりに進める。README.ja.md が見つからない場合は、何かをする前に
パスを尋ねること。

まず AskUserQuestion で質問する — 4 問を 1 回の呼び出しにまとめ、推奨の
選択肢を先頭に置く。そのツールが無いホストなら、同じ 4 問を番号付きで
提示して回答を待つ:
1. 何を使うつもりか。どのオプション手順が必要かを決めるため — 複数選択、
   「基本だけ」の選択肢も用意する: 会社テンプレートからのデッキ生成
   （スライドマスターが要る — 既存のもの、またはこちら用に新しく作る）、
   クラウドアーキテクチャ図（ベンダーアイコンと draw.io）、
   nexus-architect の説明デッキ（mermaid CLI と Chrome）、
   AI 画像生成（Gemini API キー）。
2. 成果物の出力先 — Google Drive / Slides か、ローカルの .pptx か。
3. Gemini による画像生成をそもそも許可するか。
4. CLI メッセージを英語と日本語のどちらにするか（GSLIDES_LANG）。

そのうえで、この順に進め、回答から不要になったものは飛ばす:
- 手順 1（Python 環境）: .venv を作り requirements.txt を入れる。.venv が
  既にあるなら作り直さず、動くことを確認する。
- 手順 2（OAuth クライアント）: これはこちらがブラウザでやる作業。Google
  Cloud Console を自動化しようとしないこと。config/credentials.json が
  既にあるかを確認し、無ければ README の番号付き手順をそのまま提示して、
  こちらがファイルを保存するまで待ってから次に進む。
- 手順 3（確認）: scripts/list_templates.py を実行し、同意画面はこちらに
  操作させる。テンプレート一覧が出れば認証は成功。
- 手順 8（設定）: 回答を scripts/settings.py で適用し、--show で結果を
  読み戻す。日本語を選んだ場合は GSLIDES_LANG の設定方法も伝える。
- 手順 5（スライドマスター）: 会社テンプレートからのデッキ生成を選んだ
  場合だけ。まず scripts/check_template_access.py を実行する — このアカウ
  ントで実際に複製できる登録済みマスターがどれかが分かる。OK と出た
  テンプレートは何もしなくてよい。残りについては、他人のマスターへの
  アクセス権があると前提しないこと。次の 3 つのどれに当たるかを、
  (a) を先頭にして尋ねる:
  a. 指す先のマスターが無い — template-forge スキル
     （scripts/build_template.py）でこちらのブランドから新しく作る。
     他者の許可は一切要らず、これだけで登録まで終わる。
  b. Drive でマスターを開ける — URL をこちらが渡すので、
     scripts/inspect_template.py --emit templates/<id>.json --name <id>
     で登録する。
  c. .pptx を受け取っている — こちらが templates/masters/<id>.pptx に
     置くので、scripts/import_template_master.py --id <id> を実行する。
  終わったら check_template_access.py をもう一度実行して差分を示す。
  マスターに到達できないままでも構わない: どのテンプレートが使えない
  ままかと、blank-16x9 はマスター無しで動くことを述べる。
- 手順 4 と 7: 選択されたものだけ — クラウドアイコン、Gemini キー。
  パターンカタログ画像（手順 6）はコミット済みで、あれは再生成用で
  セットアップ用ではないので飛ばす。

ルール:
- 入れる前に確認する。既にある状態を報告し、それには手を出さない。
- config/ 配下の中身 — 認証情報、トークン、API キー — は表示も echo も
  cat もしない。ファイルの有無だけを報告する。
- こちらのブラウザやアカウントが要ること — Google Cloud Console、同意
  画面、Gemini キー、マスターの Drive へのアップロード — はいったん止めて
  こちらに尋ねる。代わりにアカウントを作ったり認証情報を入力したりしない。
- 途中で 1 つ失敗しても終わらせない。独立して進む分は最後までやり、
  残っているものを述べる。

最後に短い表でまとめる — 各手順が 完了 / 省略（理由）/ こちら待ち、
動作確認のために叩けるコマンドを 1 つ、そして今使えるスキルと
まだ使えないスキル。
```

### 1. Python 環境

リポジトリはルート直下の `.venv` を前提とする。ローカル環境が最も簡単な
クロスホスト構成になる:

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
```

アップグレード時に置き換えられうる Claude プラグインインストールでは、
実体の環境をプラグインルートの外に置くと都合がよい。共有の venv を作り、
絶対パスのシンボリックリンクで `.venv` からそこを指す。歴史的な
`~/.claude/venvs/gslides` の場所も引き続きサポートされるが、Codex にも
エンジンにも必須ではない。

### 2. Google Cloud OAuth クライアント（初回のみ）

エンジンは OAuth デスクトップクライアント経由で、**あなた自身として**
Slides + Drive API を呼び出す（スコープ: `auth/presentations`、
`auth/drive`）。[Google Cloud Console](https://console.cloud.google.com/) で:

1. プロジェクトを作成する（または既存のものを選ぶ）。
2. **APIs & Services → Library** — **Google Slides API** と
   **Google Drive API** を有効化する。
3. **APIs & Services → OAuth consent screen** — アプリを設定する
   （Workspace 組織なら Internal。External でも動作する — アプリが
   Testing の間は自分をテストユーザーに追加すること）。
4. **APIs & Services → Credentials → Create credentials → OAuth client ID →
   Desktop app** — JSON をダウンロードして `config/credentials.json` として
   保存する（`chmod 600`）。認証情報を別の場所に置く場合は
   `$GSLIDES_CONFIG_DIR` でディレクトリを上書きできる。PATH と同じく `:` で
   区切って複数指定でき、サービスごとに分けて置ける（例:
   `~/.config/google-workspace:~/.config/gemini` に OAuth のファイルと
   `gemini_api_key` を置く）。

### 3. 初回実行と確認

```bash
.venv/bin/python scripts/list_templates.py
```

CLI メッセージは既定で英語。日本語にするには `GSLIDES_LANG=ja` を設定する
（`export GSLIDES_LANG=ja`、またはコマンドごとに指定）。これはスクリプトの
端末出力にだけ効き、生成されるデッキやスプレッドシートの内容には決して
影響しない。

初回の呼び出しではブラウザに同意画面が開き、`config/token.json` が書き
出される（以後は自動更新）。テンプレート一覧が表示されれば認証は成功。

### 4. クラウドベンダーアイコン（クラウドアーキテクチャ図を描く場合のみ）

AWS / Google Cloud / Azure のアイコンセットはベンダーの資産であり、
**コミットされていない**。一度だけ取得する:

```bash
.venv/bin/python scripts/fetch_cloud_icons.py
```

### 5. スライドマスター（`copy` モードのテンプレート用）

`scalar-technical`（新規デッキの既定）と `consulting-scalar-technical` は、リポジトリのレシピから組み立てる。`scripts/master_recipe.py build` がマスターを書き出し、自分の Drive に取り込み、2 つのテンプレートを登録する（`templates/masters/README.md`）。`scalar-fy27`、`scalar-2026`、`scalar-2026-boilerplate`、`corporate`、
`aixdevops` は `generationMode: copy` のテンプレートで、生成は実在する Google Slides
プレゼンテーションの複製として行われる。`templates/<id>.json` はそれを
*指している*だけなので、フレッシュなクローンでは、マスターが自分の
Drive に存在するまでこれらのテンプレートは動かない。

マスター自体は**コミットされていない** — 1 つ 6–8MB あり、マスターは
自分の Drive にあって初めて意味を持つ。**他人のマスターへのアクセス権は
前提ではない**: 下の (a) はマスターを新しく作る道で、手元に何も無いなら
それだけでこの手順は終わる。

まず、このアカウントで実際に複製できる登録済みテンプレートがどれかを
確認する（手順 2 の認証情報が要る。`--json` で機械可読、使えないものが
あれば終了コード 1）:

```bash
.venv/bin/python scripts/check_template_access.py
```

`OK` と出たものはそのまま生成できる。そうでないもの — マスターが自分の
所属しない組織のものである、共有されていない、削除されている — について
は、次から道を選ぶ:

**a. 指す先のマスターが無いなら、自分で作る。** `template-forge` スキルが
デザイン仕様 — ブランドカラー、フォント、ロゴ、フッター — から新しい
マスターを作成・登録し、そのまま `google-slides-template` で使える。他には
何も、誰も要らない。既存のコーポレートデッキを使わない場合、あるいは
それに手が届かない場合はこの道。

```bash
.venv/bin/python scripts/build_template.py --help
```

**b. Drive でマスターを開けるなら、それを登録する。** 一度解析し、推測
されたロールを手で確認する:

```bash
.venv/bin/python scripts/inspect_template.py <URL> --emit templates/<id>.json --name <id>
```

**c. マスターの `.pptx` を受け取っているなら、インポートする。**
`templates/masters/<id>.pptx` として保存し、アップロードと再登録を一度に
行う:

```bash
.venv/bin/python scripts/import_template_master.py --all
# or one at a time
.venv/bin/python scripts/import_template_master.py --id scalar-2026
```

`.pptx` をインポートすると Slides はすべてのレイアウト・マスター・装飾に
新しいオブジェクト ID を発行するため、スクリプトはインポートされた
プレゼンテーションに対して `inspect_template.py` を再実行し、その結果で
`templates/<id>.json` を上書きする。人手で確認済みの**ロール割り当ては
保持され**、識別子だけが移る。以後 `templates/*.json` はローカル変更
ありと表示されるはずだが、それはあなたのマシン上の登録情報であり、
コミットして戻すものではない。

既にマスターへの編集権限があるなら、
`scripts/export_template_master.py --all` でチームメイト向けに書き出せる。Drive は 10MB を超える
Docs-editors ファイルのエクスポートを拒否する（`exportSizeLimitExceeded`）
ため、それより大きいマスターは Slides の UI から手動でダウンロードする
（File > Download > Microsoft PowerPoint）。制限内に収めるために
スライドを削除しては**いけない**: Slides はどのスライドからも使われて
いないレイアウトを落とすため — `aixdevops` はこれで登録済みレイアウトを
3 つ失う — また `existingSlideIds` に列挙された同梱スライドはこれらの
テンプレートが提供する価値の一部でもある。
[`templates/masters/README.md`](templates/masters/README.md) を参照。

どの道を通った場合も、最後に `scripts/check_template_access.py` をもう
一度実行し、登録が複製できるものを指しているか確かめる。

`blank-16x9` は `generationMode: create` でマスターを必要としないため、
`google-slides` の仕様パスとすべての `--dry-run` 検証は素のクローンでも
動く。手が届かないテンプレートを使えないままにしておくのも正当な終着点
であり、リポジトリの他の部分がそれらに依存することはない。

### 6. スライドパターンカタログ画像

[`references/slide-pattern-catalog.md`](references/slide-pattern-catalog.ja.md)
は全 52 ページパターンをレンダリング済み画像つきで見せる。テキストも画像
（約 2MB、`references/images/slide-patterns/` 配下）もコミット済みなので、
素のクローンでも図入りで読める。パターンを追加したり描画が変わったりした
ときは、カタログを再生成して画像ごとコミットする:

```bash
.venv/bin/python scripts/build_deck.py \
    --template templates/scalar-2026.json --spec examples/slide-pattern-index.json
.venv/bin/python scripts/fetch_thumbnails.py <URL printed above> --out out/patterns --size MEDIUM
.venv/bin/python scripts/build_pattern_catalog.py --thumbs out/patterns
```

再生成には動作する `scalar-2026` マスター（手順 5）と、3 つのクラウド
アーキテクチャパターンについてはベンダーアイコン（手順 4）が必要。

どちらのカタログ生成器もバイリンガルで、1 回の実行で英語版を元のパスに、
日本語版をその `.ja.md` の隣ファイルに書き出す。日本語テキストはソース
データ（パターン仕様 / 各 `template.json`）から、英語テキストは
`references/i18n/` 配下のサイドカーから来る。サイドカーにエントリのない
新しいパターンやテンプレートは警告つきで日本語にフォールバックするので、
追加時には英語文字列もそこへ足すこと。

スライドテンプレートカタログ
（[`references/slide-template-catalog.md`](references/slide-template-catalog.ja.md)、
画像は `references/images/slide-templates/` 配下、こちらもコミット済み）も
同じ仕組みで動く: `scripts/build_slide_template_catalog.py` で各パックの
カタログ仕様を組み、デッキを生成し、サムネイルを取得し、
`scripts/build_template_catalog_doc.py` を実行する — 再生成コマンドは
その文書の冒頭にある。

### 7. 任意: AI 画像生成

`scripts/images.py` を使うには、`GEMINI_API_KEY` を設定するか、キーを
`config/gemini_api_key` に保存する（OAuth ファイル同様 gitignored）。
キーは**課金設定済み**プロジェクトのものであること — 画像モデルには
無料枠のクォータがない。

キーをファイルではなく 1Password に置く場合は、`GEMINI_API_KEY_OP_REF` に
`op://API Key/Gemini API Key/credential` のような参照を設定する。実行のたびに
`op read` で読み、読めなければ生成を止める（鍵ファイルには戻らない）。
`op` 以外のコマンド（サービスアカウントで `op` を動かすラッパーなど）を
使うときは `GEMINI_API_KEY_OP_CMD` に指定する。

### 8. 設定 — 画像生成と成果物の出力先

`config/settings.json`（gitignored。雛形は `config/settings.example.json`）で
一度決めれば以降の全実行に効く 2 つのスイッチ。選択式で変更したいときは
`settings` スキル（`/slide-forge:settings`）に頼む。直接叩くなら以下。

```bash
.venv/bin/python scripts/settings.py --show                  # 現在値

.venv/bin/python scripts/settings.py --image-generation off  # Gemini 画像生成を使わない
.venv/bin/python scripts/settings.py --output local          # 成果物をローカルの .pptx に
.venv/bin/python scripts/settings.py --output google         # 成果物を Drive / Slides に（既定）
```

| キー | 値 | 効果 |
|---|---|---|
| `imageGeneration` | `true` / `false` | `false` で `aiImage` 図・`images.py`・`fill_image_slots.py` を拒否する（オフラインで、課金前に止める） |
| `output` | `"google"` / `"local"` | `local` は生成後にデッキを `localOutputDir`（既定 `out/pptx`）へ `.pptx` として書き出す |

既定値はこのファイルが無かった頃の挙動と同じなので、`settings.json` が無くても
何も変わらない。`GSLIDES_IMAGE_GENERATION` / `GSLIDES_OUTPUT` /
`GSLIDES_LOCAL_DIR` は 1 回の実行だけ、`build_deck.py --output` は 1 コマンド
だけ上書きする。`output: local` でも生成は Slides API 経由 — 変わるのは成果物で
あって生成方法ではない — で、生成されたデッキは編集可能な原本として Drive に
残る。詳細は `references/settings.ja.md`。

### 各スキルに必要なもの

| スキル | venv + OAuth | スライドマスター | クラウドアイコン | 外部 CLI | Gemini キー |
|---|---|---|---|---|---|
| `google-slides-template` | ✔ | ✔ copy モードのテンプレートで必要 | クラウド図を描くとき | — | 任意 |
| `google-slides` | ✔ | —（blank-16x9 は不要） | クラウド図を描くとき | — | 任意 |
| `scalar-product-slides` | ✔ | ✔ scalar-2026 | クラウド図を描くとき | — | — |
| `scalar-proposal-slides` | ✔ | ✔ scalar-2026 | — | draw.io（同梱の環境図を編集するとき） | — |
| `drawio-diagrams` | ✔（デッキ挿入時） | — | — | draw.io | — |
| `slide-qa` | ✔ | — | — | — | — |
| `pptx-export` | ✔ | — | — | — | — |
| `spreadsheets` | ✔（OAuth は Google Spreadsheet 出力時のみ） | — | — | — | — |
| `settings` | —（ローカル JSON の読み書きのみ） | — | — | — | — |
| `nexus-report-slides` | ✔ | —（blank-16x9 は不要） | — | 構造図は mermaid（`mmdc`）、UI モックは Chrome | — |
| `template-forge` | ✔ | コピーする場合はベースのマスター | — | — | — |
| `design-system` | —（ローカルのファイルだけ。見本デッキの生成にだけ OAuth が必要） | — | — | — | — |
| `slide-template-creator` | ✔（カタログ画像の生成時） | — | — | — | — |
| `current-state-analysis` | ✔ | ✔ copy モードのテンプレートで必要 | — | — | — |
| `pricing-strategy` | venv は常に、OAuth はスライド生成時のみ | — | — | — | — |
| `analysis-template-creator` | ✔（カタログ画像の生成時） | — | — | — | — |
| `calendar-slides` | ✔（デッキ生成とカタログ画像の生成時） | — | — | — | — |
| `b2b-account-maps` | ✔ | ✔ copy モードのテンプレートで必要 | — | 出力したマップを編集するとき | — |
| `scalar-account-plan` | ✔ | ✔ scalar-2026 | — | — | — |
| `scalar-account-planning-session` | ✔ | ✔ scalar-2026 | — | — | — |
| `scalar-ae-materials` | ✔ | ✔ scalar-2026 | — | — | — |
| `scalar-deal-intake` | —（Drive / Gmail の材料を読むときのみ） | — | — | — | — |
| `scalar-nurture-intake` | —（Drive / Gmail の材料を読むときのみ） | — | — | — | — |
| `hearing-sheet` | ✔（OAuth は Google スプレッドシート出力のときのみ） | — | — | — | — |
| `hearing-slides` | ✔ | ✔ copy モードのテンプレートの場合 | — | — | — |
| `image-slots` | ✔ | —（任意のデッキ URL で動作） | — | — | ✔ |

*スライドマスター*欄の「✔ copy モードのテンプレートで必要」は、自分が複製
できるマスターであれば何でも満たせる — `template-forge` が自分のブランド向けに
作ったものでもよい（[手順 5a](#5-スライドマスターcopy-モードのテンプレート用)）。
今どの状態かは `scripts/check_template_access.py` が答える。`scalar-2026` と
書かれた行だけは例外で、これらのスキルは Scalar 固有の内容を持つため、その
マスターを前提とする。

秘密情報の衛生: `config/`（認証情報、トークン、API キー）、`out/`、
`cache/`、`assets/cloud-icons/` は gitignored — マシンローカルなものが
コミットされることはない。マスターデッキの Drive 共有は制限したままに
すること。それらのファイル ID は `templates/*.json` に現れる。マスターも
コミットされない: `templates/masters/` は gitignored なので、そこに置いた
マスター .pptx はローカルに留まる。マスターを共有する前には中身を確認する
こと — `scalar-2026-boilerplate` は会社紹介や顧客提示用のスライドを含む。

## リポジトリ構成

```
.agents/      Codex のスキル発見用リンクと Codex ネイティブの forge スキル
AGENTS.md     Codex 向けプロジェクトルールとホストツール互換マッピング
skills/       Codex と Claude Code が共用する SKILL.md 定義
commands/     Claude Code スラッシュコマンド (/forge, /account, /visit)
accounts/     顧客ごとの営業台帳 (git-ignored。コミット禁止)
scripts/      共有エンジン — 1 つのインポート可能なパッケージ
  _auth.py        OAuth ヘルパー (Slides + Drive)
  settings.py     画像生成と出力先のスイッチ (config/settings.json)
  build_deck.py   テンプレート駆動ジェネレーター (TemplateDeck)。--dry-run 検証
  diagrams.py     Canvas 描画ハブ (下記の mixin を集約)
  charts.py illustrations.py patterns.py pages.py events.py calendars.py   図表ライブラリ
  icons.py cloud_icons.py images.py                 ピクトグラム、ベンダーアイコン、AI 画像
  inspect_template.py assemble_spec.py layout_sample.py list_templates.py
  build_template.py               デザイン仕様 -> 新規マスター (template-forge)
  slide_templates.py render_slide_template.py list_slide_templates.py validate_slide_templates.py
                                  slide-templates/ パックのエンジン、レンダラー、レジストリ、オフライン検証
  build_slide_template_catalog.py build_pattern_catalog.py build_template_catalog_doc.py
                                  カタログ用 spec と生成されるカタログドキュメント
  fill_image_slots.py             既存デッキの空の画像枠を埋める (image-slots)
  nexus/collect.py nexus/build_nexus_deck.py   nexus-architect のカバレッジとデッキ背骨
  html_shot.py mermaid_export.py  HTML / mermaid を PNG 化してスライドへ
  validate_agent_contracts.py     ホスト / コマンド / スキル共通のプロンプト契約 eval
  account_graph.py build_account_graph.py   インフルエンス / ディスカバリーグラフ -> .drawio
  scalar/account_ledger.py       顧客ごとの営業台帳: 検証、gaps、スロットデータ
  scalar/account_workspace.py    Drive ツリー <root>/<AE>/<customer>/… (冪等)
  scalar/build_account_plan.py   台帳 -> 活動計画デッキ (更新後も同じ URL)
  scalar/build_account_planning.py   aps.json -> アカウントプランニングセッションのデッキ
  scalar/export_ledger_md.py     台帳 -> CRM 貼り付け用 Markdown
  hearing/hearing_sheet.py hearing/model.py   ヒアリングシートの正本 <-> Markdown / xlsx / Google スプレッドシート
  hearing/hearing_slots.py hearing/qr.py      空き -> 収集スライドのスロット、回答先 QR
  export_template_master.py import_template_master.py   同梱マスター <-> Drive
  fetch_thumbnails.py cleanup_qa.py fetch_cloud_icons.py export_pptx.py
  build_sheet.py  明細スプレッドシート (xlsx + Google Spreadsheet)
  build_model.py  デッキと連携する計画モデル（入力・シナリオ・グラフ）
  sheets_link.py  {{sheet:名前}} のバインド数値と sheetsChart 図
  sync_deck.py    リンクグラフとバインド数値をシートからデッキへ反映
  evidence.py storyline_audit.py audit_evidence.py   出典つきの {{dp:ID}} 数字、ストーリーと反論チェック
  build_sources.py verify_sources.py   出典ワークブック（-sources.xlsx）、Web の出典の再確認
  deckkit.py render_deck.py validate_layout.py      コードファーストパス (オフライン検証)
  drawio_export.py drive_folder.py snapshot_version.py   draw.io 書き出し、Drive フォルダ、バージョンスナップショット
  design_system.py render_snapshot.py   デザインシステム（作成・検証・適用・ずれ検出・書き出し）、オフラインのリクエストスナップショット
  scalar/         Scalar デッキビルダー
templates/    登録済みマスター (scalar-technical = 新規デッキの既定・recipes/ から組み立て, scalar-fy27, scalar-2026*, aixdevops, corporate) + blank-16x9 + themes/ + presets/ (template-forge のデザインプリセット)
design-systems/  ブランドの色・グラフの配色・書体を DTCG トークンで持つ。テンプレートは "designSystem" で 1 つを指す (references/design-system.ja.md)
formats/      資料の型 (consulting = 読む資料、presentation = 投影用)。テンプレートは "format" で 1 つを指す
  masters/        マスター .pptx をここに置いてインポートする (gitignored。同ディレクトリの README 参照)
  sales/ nurture/ marketing/   Markdown 様式: 段階記録とヒアリングシート、ナーチャリングトラックとセグメント、コンテンツブリーフとイベント計画 (各ディレクトリに README あり。スライドテンプレートではなく記入様式)
slide-templates/ 再利用可能な 1 枚ものコンテンツテンプレート + レジストリ (15 パック 116 種、manifest.json)
assets/       scalar/ (ブランド: ピクトグラム、ロゴ、製品ロゴ), holidays/ (日本の祝日 CSV), cloud-icons/ (gitignored)
references/   エンジン・ワークフロー・ホスト互換のドキュメント
  images/slide-patterns/  パターンカタログ画像 (コミット済み。セットアップ 6 で再生成)
  i18n/           生成される 2 つのカタログ用の英語サイドカー文字列
examples/     実行可能な仕様カタログとコードファーストのサンプルデッキ
config/       credentials.json + token.json (gitignored, 0600) + settings.json（スイッチ）
cache/ out/   一時レンダーキャッシュと QA 出力 (gitignored)
```

## テキストの適合

Slides API では Slides 自身の「はみ出す場合はテキストを縮小」を有効にできない
（`autofitType` に書けるのは `NONE` だけ）。しかも枠からあふれた文字は枠の外に
描かれ、下の要素やページの端に重なる。そこで slide-forge はリクエストを送る
**前に**テキストを枠に合わせる。まず文字の揃えと反対側の内側余白を詰め、それでも
入らなければ 0.5pt 刻みで元のサイズの 70%（8pt 未満にはしない）まで縮める。
収まっているテキストは指定どおりに描く。

| 調整なし（`"textFit": "none"`） | 調整あり（既定） |
|---|---|
| ![タイトルと本文が枠からあふれた例](references/images/text-fit/slot-none.png) | ![同じページを枠に合わせた例](references/images/text-fit/slot-shrink.png) |

![図形のテキストの 3 つのモード: none / shrink / grow](references/images/text-fit/shapes.png)

- タイトル・サブタイトル・本文の枠と、図のすべての図形が対象。表のセルは対象外
  （行が自動で伸びる）。
- `textFit`（`shrink` / `grow` / `none`）と `minFontSize` はスライド単位か
  `defaults` に書く。`"density": "print"` のデッキは 8pt まで縮めてよい
  （紙なら 8〜10pt も読める）。
- `--dry-run` と生成時に、調整した箇所を `fit:` として表示する。下限まで縮めても
  入らないテキストは指摘になり、`--strict` なら失敗する。

詳細は [`references/api-notes.ja.md`](references/api-notes.ja.md) §14b と
[`references/validation.ja.md`](references/validation.ja.md)。

## 出典のある数字

人が判断に使うデッキ（提案・価格・取締役会の判断）は、すべての数字を出どころに
結びつけ、話の筋を検査にかけられる。どれも spec で指定したときだけ働く。

- **データポイント。** `{{dp:ID}}` は、出典・原文の引用・出典内の位置と一緒に
  記録した数字を表示する。計算した数字は式を持つ。`"source": "auto"` の
  `source_note` がそれらを出典として書き、出典のない数字は推測ではなく「?」と
  「データ未確定」のシールになる。
- **ストーリーと反論チェック。** 統括メッセージ、全スライドがどれかに属する
  3〜5 章、アクションタイトル、推奨への反論チェック（最も強い代案・崩れる閾値・
  ベースとストレス・判断ゲート）。数字や話がずれたデッキは `--dry-run --strict`
  で失敗する。
- **出典ワークブック**（`build_sources.py`）: ページごとのシート、生きた Excel
  数式の計算、推計の感度シート。`verify_sources.py` は Web の出典を開き直して
  引用を探し直す。

手引き: [`references/evidence.md`](references/evidence.ja.md) · 実例:
`examples/evidence-demo.json`。

## スライドパターンカタログ

どんな形のページが作れるか?
[`references/slide-pattern-catalog.md`](references/slide-pattern-catalog.ja.md)
を参照 — 52 パターンを 9 分類で、それぞれレンダリング済み画像・使いどころ・
仕様に書く `figures` の type 名つきで並べてある。背後のレイアウトルールは
[`references/slide-patterns.md`](references/slide-patterns.ja.md) にある。

| 分類 | パターン数 | 選びどころ |
|---|---|---|
| 骨格 6 種 | 6 | ページそのものの組み方 |
| 構成ページ | 4 | デッキの足場 — サマリー、アジェンダ、ストーリーライン、ゴースト |
| 定量ページ | 7 | 数字で論じる |
| 比較・評価ページ | 6 | 選択肢を並べて比べる |
| 構造・論理ページ | 7 | 関係を見えるようにする |
| 計画・体制ページ | 5 | 時間と体制 |
| カレンダーページ | 9 | 日付で見せる — 月・日・週・スプリント・年・期限・日次の量・当番 |
| 定性・技術ページ | 5 | 数字でないものすべて |
| 締め・付録ページ | 3 | 決定とその後 |

これらのページパターンに加えて、`slide-templates/` には 15 のパック
（marketing-analysis、b2b-sales、scalar-ae、planning、calendar、analysis、read-alone、
business-plan、nexus、hearing、case-studies、proposal、marketing、partner、pricing）で
116 の既製 1 枚ものテンプレートが登録されている。それぞれレンダリング済み画像、
答える問い、ガードレールつきで
[`references/slide-template-catalog.md`](references/slide-template-catalog.ja.md)
にカタログ化されている。read-alone と business-plan パックのテンプレートは `$density`
バリアントを持ち、同じテンプレートが高密度の配布資料（`print`）と低密度の
登壇スライド（`presentation`）のどちらでも描画できる。密度はインテイクの
「用途」の回答か `render_slide_template.py --density` で選ぶ。

## サンプル

`examples/` 配下の仕様はすべて **`templates/scalar-2026.json`** に対して
書かれており、それに対してはクリーンに検証を通る。
`templates/blank-16x9.json` には移植できない — そのテンプレートには TITLE
プレースホルダーがなく、`CLOSING` ロールも宣言していないため、同じ仕様が
数十件の指摘を報告する。`corporate` と `aixdevops` は一部を受け付け、
`scalar-2026` はすべてを受け付ける。

```bash
.venv/bin/python scripts/build_deck.py \
    --template templates/scalar-2026.json --spec examples/<name>.json --dry-run --strict
```

| サンプル | 枚数 | 見せるもの |
|---|---|---|
| `charts-demo.json` | 5 | 表とグラフ — `charts.py` のカタログ |
| `patterns-demo.json` | 7 | `patterns.py` のレイアウトパターン |
| `illustration-gallery.json` | 13 | `illustrations.py` のコンセプト図 |
| `icon-gallery.json` | 10 | ピクトグラムライブラリ（`icons.py`） |
| `code-blocks-demo.json` | 2 | シンタックスハイライトつきコードブロック |
| `event-announcement.json` | 4 | セミナー / カンファレンス告知の部品 |
| `read-alone-guide.json` | 30 | 配布・読み切り資料向けの密度パターン |
| `design-catalog.json` | 49 | デザインパターンのフルカタログ †|
| `slide-pattern-index.json` | 71 | 1 パターン 1 ページの索引 — 52 枚がパターン、残りは表紙・章扉・区切り †|
| `cloud-architecture.json` | 6 | クラウドアーキテクチャ図 †|
| `b2b-account-review.json` | 13 | `b2b-sales` の 8 テンプレートすべてで組んだアカウントレビューの実例 — 表紙、エグゼクティブサマリー、2 軸/MEDDPICC 形式と構造形式の両マップ、それらを支えるページ |
| `evidence-demo.json` | 6 | 出典のある数字・ストーリー・反論チェック（架空データ）。`build_sources.py` で出典ワークブックになる |
| `evidence-research-demo.json` | 13 | 同じ仕組みで、hire-your-mck の作例のように調べて作った実例。架空の会社と日本の公開データ（白書・商工会議所の調査・プレスリリース）。Web の引用はすべて再確認済み |
| `evidence-manufacturing-demo.json` | 14 | 調べて作った実例その 2。製造業の人手不足と技能継承。2026年版ものづくり白書（図ごとの Excel を行単位で引用）と架空の部品メーカー |
| `estimate-sample.json` | 2 シート | `spreadsheets` スキル用の明細見積もり ‡|

† `cloud_icon*` / `cloud_zone` の図を描くため、先にベンダーアイコンが必要 —
AWS、Google Cloud、Azure が再配布を許可していないためリポジトリには
含まれない。ない状態で `--dry-run` を実行すると
`Cloud icons have not been fetched yet` と報告される。
`.venv/bin/python scripts/fetch_cloud_icons.py` を一度実行すること
（[`assets/cloud-icons/README.md`](assets/cloud-icons/README.md) 参照）。
上記の他のサンプルはすべて素のクローンで検証を通る。

‡ デッキではなくスプレッドシート — 代わりに `build_sheet.py` に通す:
`.venv/bin/python scripts/build_sheet.py --dry-run examples/estimate-sample.json`

コードファーストのデッキは仕様ではなく Python モジュールで、`scalar-2026`
に対して直接生成する:

| サンプル | 見せるもの |
|---|---|
| `examples/scalardb-architecture.py` | ScalarDB アーキテクチャ — クラウドアイコン、ピクトグラム、ブランドロゴ、コネクタを 1 枚に † |
| `examples/scalardl-architecture.py` | ScalarDL アーキテクチャ、同じ組み合わせ † |
| `examples/pattern-gallery/deck.py` | `deckkit.py` のコードファーストパス |
| [`examples/scalardb-scalardl/`](examples/scalardb-scalardl/README.ja.md) | 55 枚の製品機能ウォークスルー（1 機能 1 ページ）。最大の実例 |

## ライセンス

MIT。クラウドベンダーアイコンは各ベンダーの資産のままであり、それぞれの
利用条件の下でローカルに取得される（`references/cloud-icons.ja.md` 参照）。
