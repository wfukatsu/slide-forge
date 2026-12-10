*[English](template-schema.md)*

# スキーマ定義

`template.json`（テンプレート登録ファイル）と デッキ仕様 JSON の構造。

---

## 1. template.json

`scripts/inspect_template.py` が生成する。手で編集してよいのは `name` / `displayName` /
`roles` / `pageNumber` と、各所の `__*_note` コメントフィールド。それ以外はテンプレートの
実測値なので、テンプレートを更新したら**再解析して上書きする**。

```jsonc
{
  "name": "scalar-2026",                    // テンプレート ID（ファイル名と一致させる）
  "displayName": "Scalar Slide Master 2026",// 人間向け表示名（既定はプレゼンのタイトル）
  "sourceUrl": "https://docs.google.com/presentation/d/…",
  "presentationId": "1shiZp7…",             // 複製元。これが生成の起点
  "generationMode": "copy",

  "pageSize": {
    "widthInches": 10.0,
    "heightInches": 5.625,
    "aspectRatio": "1.778:1"
  },

  // 複製直後に削除するテンプレート同梱スライド。テンプレートを編集したら再解析すること
  "existingSlideIds": ["g3b4087f65e2_0_0", "…"],

  // マスターの colorScheme。dark1/light1/dark2/light2/accent1..6/hyperlink/
  // followed_hyperlink/text1/text2/background1/background2 が入る
  "colors": { "dark1": "#0F172A", "accent5": "#2673BB", "…": "…" },

  // マスターの一覧。マスターが複数あるプレゼンテーションもある（他ファイルから
  // スライドを貼り付けると増える）。既定は 1 つ目（トップレベルの colors /
  // masterDecorations は masters[0] 由来）だが、レイアウトごとにどのマスターに
  // 属するかを layouts.*.masterObjectId がここの objectId で参照する
  "masters": [
    { "objectId": "g1b3a74d17bb_0_0", "displayName": "Scalar Master Slide",
      "colors": { "…": "…" }, "decorations": [{ "…": "…" }] }
  ],

  // ページ番号の描画スタイル。Slides API は SLIDE_NUMBER を生成できないため自前描画する
  "pageNumber": {
    "font": "Arial",
    "fontSize": 7,
    "color": "#666666",
    "align": "END",       // START | CENTER | END
    "startAt": 1,
    // 番号の文字列。{n} と {total} が置き換わる。既定は "{n}"。
    // consulting-16x9 は "{n} / {total}"
    "format": "{n} / {total}"
  },

  // マスターが全ページに敷く要素の記録。複製方式では自動継承されるので描画指示ではない
  "masterDecorations": [
    { "type": "image", "objectId": "…", "x": 0.118, "y": 5.197, "w": 1.181, "h": 0.342 }
  ],

  // セマンティックロール → レイアウトキー。推測値なので人間が確認して確定させる
  "roles": {
    "COVER": "TITLE_SLIDE",
    "SECTION": "SLIDE_SUB_SECTION",
    "CONTENT": "DEFAULT_PROPOSAL",
    "TITLE_ONLY": "TITLE_ONLY_PROPOSAL",
    "BLANK": "WHITE",
    "CLOSING": "CLOSE_PAGE"
  },
  // 推測時に見つかった候補一覧。ロール確定後の再確認用に残す
  "roleCandidates": { "CONTENT": ["DEFAULT_PROPOSAL", "DEFAULT_PRESENTATION"] },

  "layouts": {
    "DEFAULT_PROPOSAL": {
      "layoutId": "g1b3a74d17bb_0_19",      // createSlide に渡す ID
      "displayName": "Default - Proposal",
      "placeholders": ["TITLE", "SLIDE_NUMBER", "BODY"],
      // 2カラム/3カラムのレイアウトは BODY を複数持つ: ["TITLE","BODY","BODY#1","BODY#2"]
      // index 0 が "BODY"、以降が "BODY#1"。座標も elements.body / body#1 / body#2 に入る
      "hasPageNumber": true,
      "elements": {                          // 座標はすべてインチ
        "title":       { "x": 0.5, "y": 0.126, "w": 9.0, "h": 0.351 },
        "body":        { "x": 0.5, "y": 0.96,  "w": 9.0, "h": 4.068 },
        "slideNumber": { "x": 9.611, "y": 5.378, "w": 0.222, "h": 0.219 }
      },
      "textStyles": {                        // プレースホルダの既定スタイル（第1階層）
        "title": { "fontFamily": "Noto Sans JP", "fontSize": 20, "color": "theme:DARK1" }
      },
      "decorations": [                       // このレイアウト固有の非プレースホルダ要素
        { "type": "shape", "shapeType": "RECTANGLE", "fill": "theme:ACCENT6",
          "x": 0.367, "y": 0.059, "w": 0.054, "h": 0.398 }
      ],

      // 「ここに画像を置く」とテンプレートが決めている枠。無ければキー自体が出ない。
      // 面積の大きい順。デッキ仕様ではここに画像を置く（後述）
      "imageSlots": [
        { "x": 0.5, "y": 2.42, "w": 3.15, "h": 2.78,
          "source": "layout",        // placeholder | layout | sample
          "placeholder": "PICTURE",  // source が placeholder のときだけ
          "declared": { "x": 0.5, "y": 3.442, "w": 3.15, "h": 1.772 },
          "sizedBy": "sample",       // 空枠より実例の大きさを優先した印
          "samples": 6,              // 同梱スライドで実際に使われていた回数
          "aspect": 1.133 }
      ]
    }
  }
}
```

### デザインシステムとフォーマット: `designSystem`、`format`

`"designSystem": "<名前>"` は `design-systems/<名前>/design.tokens.json` を、
`"format": "<名前>"` は `formats/<名前>.json` を指す。テンプレートを読み込むと、
`design_system.compile_template()` がこれらを下の `style`・`chrome`・`pageNumber`
（create 方式では `colors`・`textStyles` も）に書き込む。テンプレート自身に書いたキーは
フォーマットより優先される。規則と役割の一覧は `references/design-system.ja.md`。

### コンサルティング形式のキー: `style` と `chrome`

読むための分析資料向けのテンプレートは、見た目をここで設定する。spec で書かなくてよい。
どちらのブロックも任意で、無いテンプレートはこれまでどおりに描画される。
ルールの詳細は `references/consulting-format.ja.md` にある。

| キー | 設定内容 |
|---|---|
| `style.palette` | `"sequential"`: 系列を、パレットの代わりに `style.scale`（濃色から淡色）に沿って並べる |
| `style.scale` | そのための順序つきの色 |
| `style.highlight` | ページが言及する 1 項目のためのアクセント色 |
| `style.waterfall` | `waterfall` の `good` の既定値: `"mono"`（合計は濃色、増減は中間の青、緑・赤なし）か `"up"`。未設定なら `"up"` |
| `style.fonts` | `{en, ja, default}` の書体。ラベルの言語で選ぶ |
| `style.density` | spec で指定しないときの密度（consulting-16x9 では `"print"`） |
| `chrome.roles` | 装飾（タイトル下の罫線）を付けるロール |
| `chrome.tracker` / `chrome.sticker` / `chrome.rule` | トラッカー、ステッカー、罫線の位置とサイズ |

### フィールドの読み方

| フィールド | 使いどころ |
|-----------|-----------|
| `placeholders` | デッキ仕様で `title` / `subtitle` / `body` を指定してよいかの判定に使う。ここに無いものを指定するとエラー（`generationMode: create` のテンプレートは代わりに `drawText` で枠を宣言する） |
| `subtitleSlot` | 任意。SUBTITLE を持たないレイアウトで、spec の `subtitle` を入れる BODY 枠（例: `"BODY#2"`）。サブタイトル行が本文枠の表紙でも `subtitle` が使える。同じ枠を `bodies` でも埋めるとエラー |
| `elements.body` | 追加の図形を描くときの上端・左右マージンの基準 |
| `elements.slideNumber` | ページ番号の描画位置。幅が狭いレイアウトが多いので、ビルダーは右端を保ったまま最小 0.5in に広げる |
| `textStyles` | テンプレートが想定する文字サイズ。ここより大幅に大きい文字を入れると溢れる |
| `decorations` | 全面サイズの矩形があれば、マスターのフッターを覆っている可能性を疑う |
| `imageSlots` | **画像を置くならここ。** 空なら自分で座標を決めてよい |
| `colors` の `theme:XXX` | 色が `theme:ACCENT6` のように出るのはテーマ色参照。実際の hex は `colors.accent6` を引く |
| `drawText` | `generationMode: create` のテンプレートだけが持つ。プレースホルダの代わりに座標指定のテキストボックスとして描く枠 |

### `generationMode: create` のテンプレート

複製元のマスターを持たないテンプレート（リポジトリでは `blank-16x9`）は
`presentationId` も実レイアウトも持たない。`build_deck.py` は複製ではなく空の
プレゼンテーションを新規作成し、各ページをレイアウトの `predefinedLayout` から
作り、TITLE / SUBTITLE / BODY を `drawText` の座標にテキストボックスとして描く
（`placeholders` は空のまま）。`drawText` で宣言した枠はプレースホルダと同じく
デッキ仕様の `title` / `subtitle` / `body` で指定でき、実際に文字が入る枠だけが
描画される。

| フィールド | 意味 |
|---|---|
| `predefinedLayout` | `createSlide` に渡す既定レイアウト（`blank-16x9` は全レイアウト `BLANK`。ページは組版ではなく描画する） |
| `drawText.<枠>` | インチ単位の `x` / `y` / `w` / `h` と `size` / `bold` / `color` / `align` / `valign` / `lineSpacing`。フォントファミリは `textStyles.<枠>.fontFamily` から取る |

スライドごとの `titleFontSize` / `bodyFontSize` / `bodyLineSpacing` は
`drawText` の値より優先される。

どのサイズから始めても、枠からはみ出すテキストはその後で枠に合わせる（`textFit`、
後述のデッキ仕様を参照）。使うのは枠の `elements` / `drawText` の寸法と既知の
フォントサイズで、サイズがマスターからの継承だけ（`fontSize` が記録されていない）
の枠はそのままにする。

### `imageSlots` はどこから拾っているか

| `source` | 根拠 | 確からしさ |
|---|---|---|
| `placeholder` | PICTURE 系のプレースホルダ | 最も確か。座標をそのまま使う |
| `layout` | レイアウトに置かれた**中身の無い image 要素**（描画されない空枠） | 確か。ただし大きさは目安のことがあり、実例があればそちらに合わせる |
| `sample` | 同梱スライドが同じ場所に **2 回以上**置いている画像 | 事実上の枠。レイアウトに枠が無いときの手がかり |

`declared` は空枠が宣言していた座標、`sizedBy: "sample"` は「実例の大きさを採った」印。
テンプレートの空枠が「だいたいこの辺」しか示していないことがあるため、実際に
使われている大きさを優先している。1 枚しか実例が無いものは（たまたま貼られた
スクリーンショットのことが多いので）枠として採用しない。

---

## 2. デッキ仕様 JSON

```jsonc
{
  "title": "生成するプレゼンテーションのタイトル",   // --title で上書き可
  // 任意。{{sheet:名前}} と sheetsChart が参照するスプレッドシート（URL または ID）。
  // 以下のどの文字列にも {{sheet:名前}}（名前付き範囲か A1 参照）を書け、
  // セルの表示値に置き換わる（references/sheets-link.ja.md）
  "spreadsheet": "https://docs.google.com/spreadsheets/d/<ID>/edit",
  // 任意。デッキの用途。"print"（配布資料・紙で読む提案書）か "presentation"
  // （投影）。"print" ならテキストの適合で 8pt まで縮めてよい（紙なら 8/9/10pt も
  // 読める）。それ以外は元のサイズの 70% で止める。minFontSize を明示すれば
  // そちらが優先。assemble_spec.py --density でも設定できる。
  // 省略時はテンプレートの style.density。consulting-16x9 は "print"
  "density": "print",
  // 任意。ビルダーが書くラベル（"Source"、"Actual"、"Forecast" など）の言語。
  // 省略時は spec の文言から検出: 漢字かな等の CJK 文字が 5% 未満なら "en"、
  // 30% を超えれば "ja"。--dry-run は検出結果を表示する
  "lang": "en",
  // 任意。デッキの読み手の水準。"standard"（既定）か "eli5"（はじめての人向け）。
  // "eli5" なら --dry-run でやさしい言葉になっているかを検査する（略語は最初に
  // 出たところで説明、短いタイトルと文、本文の項目は 3 つまで。references/eli5.ja.md）。
  // assemble_spec.py --reading-level でも設定できる
  "readingLevel": "eli5",
  // 任意（"eli5" のとき）。この聞き手がすでに知っている略語（検査しない）
  "plainTerms": ["AI"],
  // 任意。出典に結びついた数字と、筋の通るストーリー: "sources"、
  // "dataPoints"（{{dp:ID}} で表示）、"storyline"、"decisionAudit"、
  // "plainNumbers"。各スライドには参照用の "id" を付けられる。
  // --dry-run が検査する（references/evidence.md）
  "dataPoints": [],
  "slides": [
    {
      "layout": "CONTENT",        // 必須。ロール名またはレイアウトキー
      "title": "…",               // 任意。レイアウトが TITLE を持つ場合のみ
      "subtitle": "…",            // 任意。レイアウトが SUBTITLE を持つ場合のみ
      // 任意。文字列または配列（改行で連結）。行は文字列でも、
      // {"text": …, "role": …} でもよい（役割つきの行＝見出しなどを強調する）。
      // 行内の一部だけ強調したいときは **強調** と書く
      "body": [
        "ふつうの行",
        { "text": "見せていないから変えられるもの", "role": "heading" },
        "    データベースの種類・テーブル構造",
        "足すのは簡単で、消すのは難しい。この **非対称性** が基本的な制約です。"
      ],
      "notes": "スピーカーノート",
      // 任意。読むための資料向け（references/consulting-format.ja.md）。
      // "tracker": 左上の節名。"sticker": 右上の枠つきの注記。"rule": false で
      // タイトル下の罫線を外す。"chrome": false で装飾をすべて外す。
      // "summary": true で配布用の要約の上限を 1,800 文字にする（既定は 320 文字）
      "tracker": "需要のベースライン",
      "sticker": "試算",
      "summary": true,
      // 任意。この本文ページを文字だけにする理由（承認済みの例外。定義や文字の
      // 部品の見本など）。ないと、図のない本文ページは --strict で失敗する。
      // spec の "visualFirst": false は図中心の指摘をすべて助言に変える
      "textOnly": "デッキで使う 2 つの用語を定義する",  // 任意
      // 本文の見た目。slide 単位、または spec の "defaults" で一括指定できる。
      // spaceAbove / spaceBelow はプレースホルダ既定の段落間隔を上書きする。
      // 既定のままだと収容行数が見積もりから大きくずれるテンプレートが多い
      "bodyFontSize": 13,
      "bodyLineSpacing": 115,
      "bodySpaceAbove": 0,
      "bodySpaceBelow": 3,
      // 図の中で描くテキストの内側余白（インチ）。省略すると Slides 内蔵の
      // 余白のまま。情報量が多いページで詰めるための指定で、slide 単位・
      // spec の "defaults"・図ごと（下の figures 参照）に書ける
      "textMargin": 0.02,
      // 枠からはみ出すテキストの扱い。"shrink"（既定: 余白を詰め、次に文字を
      // 縮める）/ "grow"（図の枠を高くする。テンプレートの枠では shrink と同じ）/
      // "none"（何もせず検査で報告）。API では Slides の自動調整を有効にできない
      // ため自前で行う（api-notes §14b）。slide 単位か "defaults" に書く
      "textFit": "shrink",
      // 図が作った図形をグループ化するか（既定: false）。true にすると、1 つの
      // figures 項目が作った図形 — flow の箱と矢印、カードの枠と見出しと本文 —
      // が 1 オブジェクトにまとまり、編集時にまとめて動かせる。見た目は変わらない。
      // 表とプレースホルダーは API がグループ化を拒否するため、画像は枠合わせを
      // 生成後に適用する都合で、いずれも対象外。slide 単位・"defaults"・図ごとに
      // 書ける（図の "group": false でその図だけ外せる）
      "group": true,
      // 縮小の下限（pt）。省略時は元のサイズの 70%（8pt 未満にはしない）
      "minFontSize": 9
    },
    {
      "layout": "THREE_COLUMN",
      "title": "3つの観点",
      // 複数カラムのレイアウトは bodies で BODY index 0,1,2… に順に流し込む。
      // body と bodies は排他。body は bodies=[body] と等価。
      // null はその枠を空のまま飛ばす（表紙の日付など後ろの枠に届かせる）
      "bodies": [["観点A", "説明"], ["観点B", "説明"], ["観点C", "説明"]]
    },
    {
      "layout": "TITLE_ONLY_PROPOSAL",
      "title": "利用者から台帳まで",
      // 任意。プレースホルダの上に図・画像を重ねる。座標はすべてインチ
      "figures": [
        { "type": "icon_flow", "x": 0.5, "y": 1.3, "w": 9.0, "size": 0.92,
          "items": [["person", "利用者"], ["database", "台帳"]] },
        { "type": "image", "x": 0.5, "y": 3.2, "w": 4.0, "h": 1.6,
          "source": "assets/shot.png", "fit": "cover", "caption": "管理画面" },
        // textMargin はこの図だけに効く（スライドや defaults の値より優先）
        { "type": "table", "x": 0.5, "y": 1.2, "w": 9.0, "textMargin": 0.02,
          "headers": ["観点", "現行", "移行後"], "rows": [["…", "…", "…"]] }
      ]
    },
    {
      "layout": "SECTION",
      "title": "第1章 …",
      // レイアウトが imageSlots を持つなら、x/y/w/h は書かない。
      // build_deck.py が枠の座標を埋め、fit も既定で "cover" にする
      "figures": [
        { "type": "aiImage", "prompt": "…", "style": "isometric" }
      ]
    }
  ]
}
```

### 本文の強調（役割つきの行）

本文が「見出し＋ぶら下がり項目」の構造になると、全部が同じ書体では読みにくい。
行に `role` を付けると、テンプレートが決めた見た目で強調される。

| `role` | 既定の見た目 | 使いどころ |
|---|---|---|
| `heading` | 太字 ＋ 段落前 6pt | 本文の中の小見出し |
| `strong` | 太字 | 1行まるごとの強調。`**…**` もこれを使う |
| `note` | 薄い文字色（`theme:DARK2`） | 補足・但し書き |

見た目はテンプレート側の `bodyRoles` で上書きできる（無ければ上の既定）。

```jsonc
"bodyRoles": {
  "heading": { "bold": true, "spaceAbove": 6, "color": "theme:DARK1" },
  "note":    { "color": "theme:DARK2" }
}
```

書けるキーは `bold` / `italic` / `underline` / `color`（hex か `theme:XXX`）/
`fontSize` / `spaceAbove` / `spaceBelow`。

> **`fontSize` を変えると行数の見積もりが変わる。** 既定の `heading` がサイズを
> いじらず太字と余白だけにしてあるのはこのため。サイズを変えるときは、収まる
> かどうかを `--dry-run` の本文検査で必ず確認すること。

**行内の記法は 2 つだけ** — `**強調**` と `[表示テキスト](リンク先)`。
Markdown 全体には対応しない（`#` や `-` まで効くと期待されると、かえって崩れるため）。

リンク先は次の 2 種類。

| 書き方 | 飛び先 |
|---|---|
| `[付録を見る](#12)` | 同じデッキの 12 枚目（1 始まり） |
| `[付録デッキ](https://docs.google.com/presentation/d/…)` | 別のデッキや外部ページ |

リンクは `bodyRoles.link`（既定は `theme:ACCENT5` ＋下線）の見た目になる。
API はリンクを付けても色を変えないため、これが無いとクリックできると気づけない。

### `figures` の書き方

`type` は `scripts/build_deck.py` の `FIGURES` にある名前。値は「位置引数として
渡すキーの並び」と対応していて、それ以外のキーは **camelCase → snake_case** に
直してキーワード引数として渡される（`labelSize` → `label_size`）。

| 系統 | `type` |
|---|---|
| ピクトグラム | `icon` `icon_row` `icon_flow` `icon_grid` |
| 比喩図 | `pyramid` `funnel` `venn` `iceberg` `balance` `steps` `layers` `hub` `matrix` `before_after` `comparison` `journey` `timeline` `influence_graph` `outcome_tree` |
| ブランドのアイコン | `asset_icon` `asset_icon_row` `asset_icon_flow` `asset_icon_grid` `asset_icon_cards` |
| クラウドアイコン | `cloud_icon` `cloud_icon_row` `cloud_icon_flow` `cloud_icon_grid` `cloud_zone` |
| 構造図 | `band` `cards` `flow` `hbars` `metric` |
| 表・グラフ | `table` `vbars` `vbars_grouped` `vbars_stacked` `linechart` `pie` `pareto` |
| フレームワーク図 | `posmap` `gantt` `orgchart` `lean_canvas` `nested_circles` `testimonial` `fishbone` `journey_map` |
| イベント案内 | `event_mode_badge` `event_overview` `event_timetable` `event_speakers` `event_access` |
| ページ部品 | `governing_message` `lead_in` `so_what` `source_note` `data_needed` `exhibit_frame` `list` |
| 分析図・設計図 | `mece_tree` `waterfall` `rating_matrix` `exec_summary` `storyline` `ghost` |
| コンサルティング形式 | `tracker` `sticker` `chart_header` `badge` `delta_arrow` `heatmap` `table_bars` `bubble_matrix` `box` `text` `rule` |
| コード | `code_block` |
| 画像 | `image` `aiImage` |
| スプレッドシートのリンクグラフ | `sheetsChart`（`chart` は build_model のグラフ ID、タイトル、または chartId。`references/sheets-link.ja.md` 参照） |

コンサルティング形式の型は `templates/consulting-16x9.json` で作る読むための資料で使う。
`tracker` と `sticker` は、テンプレートの `chrome`（またはスライド自身のキー）で配置される。
`chart_header` は単位を図の上に 1 回だけ書く。`badge` と `delta_arrow` は変化を示す注釈。
`heatmap`、`table_bars`、`bubble_matrix` は表形式の図。`box`、`text`、`rule` は注記用の基本部品。
それぞれの引数と、収まるページの文法は `references/consulting-format.ja.md` にある。

ページ部品と分析図・設計図（`scripts/pages.py`）の各型:

| `type` | 何を描くか |
|---|---|
| `governing_message` | アクションタイトルを左端の帯つきで描く。BLANK レイアウトで自前のタイトルを組むときに使う（TITLE プレースホルダが使えるならそちらを優先） |
| `lead_in` | タイトル直下の導入 1〜2 行。「この図を何のために見るか」を渡す。配布・提出資料向けで、登壇用では通常不要 |
| `so_what` | 図から読み取れる示唆のボックス。登壇用の資料では使いすぎない（全体の 2 割以下が目安）。読むための（`print`）資料では、グラフの横に主要な示唆のパネルを置く（`consulting-format.ja.md`）。タイトルの焼き直しと図に無い新情報は書かない |
| `source_note` | ページ下端の出典・注記行。数値を載せたスライドには必須（出典を書けない数字は載せない）。出典つきの spec では `"source": "auto"` でスライドのデータポイントから組み立てる（[evidence.md](evidence.ja.md)） |
| `data_needed` | まだ「?」を表示しているスライドに貼る「試算用・データ未確定」のシール（[evidence.md](evidence.ja.md)）。`x`・`y`。`w`・`h`・`text` は任意。読むための資料では、スライドのキー `sticker` が図を使わずに同じ役目を果たす（コンサルティング形式の `sticker` の項を参照） |
| `list` | Slides **ネイティブ**の箇条書き・番号付きリスト（`createParagraphBullets`）。文字として「・」を書くのではないので、Slides 上で編集しても PowerPoint に書き出しても記号が保たれる。`style` は `bullet`（既定）か `numbered`、`preset` で API のプリセット名を直接指定できる。項目は文字列、`{"text": …, "items": [...]}`（入れ子。3 階層まで）、`{"text": …, "level": n}` のいずれか。`size` / `lineSpacing` / `itemGapPt` / `indentIn` / `hangingIn` は任意。`indentIn` / `hangingIn` はプリセットのインデントを全階層で上書きするので、入れ子のときは指定しない。項目に `"bold": true`（太字の結論行）を付けられる。`groupGapPt`（既定 6）は入れ子リストの各トップレベル項目の上の間隔。この型はテキストの自動適合を行わない（縮小のインデントがリストのインデントと衝突するため）。枠は文字量に合わせて取り、残りははみ出し検査で拾う |
| `exhibit_frame` | 図表番号つきの枠。描画関数は中身用の内側領域を返すが JSON からは受け取れないため、中身は内側座標（`x`+0.2 / ヘッダー下 +0.45 目安）を手で合わせて別の図で描く |
| `mece_tree` | 左から右へ広がるロジックツリー（論点の分解）。縦の体制図は `orgchart` を使う。深さは 4 層まで |
| `waterfall` | 増減の橋渡し（ウォーターフォール）。`good` は `up`・`down`・`mono`（符号つきの色、または 1 色相）。未設定なら、テンプレートの `style.waterfall` に従う（consulting-16x9 では `mono`、それ以外は `up`）。`highlight`（インデックス・ラベル・リスト）で注目する棒を強調する。種類 `"reference"` の項目は、積み上げの外に 0 から伸びる棒になる。最後の合計が積算と合わないと `ValueError` |
| `rating_matrix` | 行 × 列の評価を塗り分けたドットの数で示す（ハーヴェイボールの代替）。白黒印刷でも判別できる |
| `exec_summary` | 任意の SCR の枠組み。状況 → 課題 → 答え の 3 段で結論を先に置く（ピラミッド原則の入口）。支える論点 `points` は 5 個まで。読むための資料の既定の要約ではない。そこでは太字の結論と下位項目の `list`（`"bold": true`、スライドに `"summary": true`。`consulting-format.ja.md`）を使う |
| `storyline` | アクションタイトルを左の縦罫で連ね、読むと論旨になることを確かめる図。目次・章扉・設計の検証に |
| `ghost` | 骨子だけのスライドを並べたゴーストデッキ。各カードに状態（`confirmed` / `wip` / `missing`）を付ける。清書前の設計の道具 |

各 `type` の引数は [references/images.md](images.ja.md) / [references/icons.md](icons.ja.md) /
[references/cloud-icons.md](cloud-icons.ja.md) / [references/charts.md](charts.ja.md)（表・グラフ）/
[references/patterns.md](patterns.ja.md)（フレームワーク図）/ [references/events.md](events.ja.md)（イベント案内）/
[references/slide-patterns.md](slide-patterns.ja.md)（ページ部品・分析図・設計図）/
[references/code-blocks.md](code-blocks.ja.md)（コード）、
動く実例は `examples/illustration-gallery.json` /
`examples/icon-gallery.json` / `examples/cloud-architecture.json` /
`examples/charts-demo.json` / `examples/patterns-demo.json` /
`examples/event-announcement.json` / `examples/slide-pattern-index.json` /
`examples/code-blocks-demo.json`。

**`cloud_zone` と `band` は中身より先に書くこと。** 後ろに書くと矩形が中身を覆う。

`band` は塗りだけの矩形で、図の下地に使う。青一色の表紙・章扉に白いカードを敷いて
その上にピクトグラムを置く、といった用途向け。既定は角丸なので、テンプレート同梱の
図版と揃えたいときは `"kind": "RECTANGLE"` を渡す。

```json
{ "type": "band", "x": 0.5, "y": 2.85, "w": 3.25, "h": 2.34,
  "fill": "#FFFFFF", "kind": "RECTANGLE" },
{ "type": "icon_grid", "x": 0.74, "y": 3.04, "w": 2.77, "cols": 2,
  "size": 0.8, "color": "#2673BB", "items": ["bot", "documents", "database", "lock"] }
```

### `build_deck.py --dry-run` が検証すること

スライドのプレースホルダについて:

- `layout` が `roles` または `layouts` のキーとして解決できるか
- 指定した `title` / `subtitle` に対応するプレースホルダをレイアウトが持つか
- `body` / `bodies` が排他で、`bodies` の要素数がレイアウトの BODY 枠数以下か

`figures` について（**API を一切呼ばずに**）:

- `type` が既知で、必要なキーが揃っているか
- 座標が数値で、宣言した枠がページに収まっているか
- 実際に座標へ展開したうえで、はみ出し・重なり・文字溢れが無いか
  （`audit_bounds` / `audit_connectors` / `audit_overlaps` / `audit_text_fit`）

**画像（`image` / `aiImage`）は実物を取りに行く必要があるため、この検査からは
外れる。** 座標の妥当性だけが見られる。ただし次の 2 つは座標だけで分かるので検査する。

- レイアウトに `imageSlots` があるのに、そこから外れた場所へ置いている（警告）
- `imageSlots` が無いレイアウトで x/y/w/h を省略している（エラー）

**本文の高さも検査する。** 行の折り返しと役割ごとの余白から必要な高さを見積もり、
BODY プレースホルダに収まらなければ警告する（`--strict` でエラー）。段落間隔を
テンプレート既定のままにしている場合は実際の余白が分からないため、**少なめに
見積もる**（見落とすことはあっても、誤検出はしない側に倒してある）。

ブランドのアイコン（`asset_icon*`）と
クラウドアイコン（`cloud_icon*`）は**同じ大きさの矩形に置き換えて**検査するので、
アイコン名の誤りも含めて検査が効く。

エラーは全件まとめて報告され、終了コード 1 を返す。図の検査結果は既定では警告
（終了コード 0）で、`--strict` を付けると 1 件でも失敗にする。

---

`sheetsChart` は同じ大きさの仮の矩形で検査し、`{{sheet:名前}}` は直前の本生成でキャッシュした値（無ければ同じ幅の仮の値）で文字量を測る。dry-run はオフラインのまま。

## 3. 新しいロールを足す

`roles` は単なる別名テーブルなので、標準6ロール以外を自由に追加できる。用途別に系統を持つ
テンプレートでは、系統名をサフィックスにすると仕様が読みやすくなる。

```json
"roles": {
  "CONTENT": "DEFAULT_PROPOSAL",
  "CONTENT_PRESENTATION": "DEFAULT_PRESENTATION",
  "TITLE_ONLY": "TITLE_ONLY_PROPOSAL",
  "TITLE_ONLY_PRESENTATION": "TITLE_ONLY_PRESENTATION"
}
```

ロールを介さず `"layout": "DEFAULT_PRESENTATION"` とレイアウトキーを直接書いてもよい。
ロールの利点は、テンプレートを差し替えても同じデッキ仕様が使い回せることにある。

---

## 4. スライドテンプレートの `template.json`（別のファイル）

§1 が説明しているのは**ブランドテンプレート** — デッキの複製元マスターである
`templates/<id>.json` のこと。**スライドテンプレート**は名前が同じだけの別ファイルで、
スキーマも別物である: `slide-templates/<パック>/<id>/template.json`。デッキ仕様が
`$template` で名指しできる、出来合いの 1 枚だ（README と
[slide-template-catalog.md](slide-template-catalog.ja.md) の冒頭を参照）。
構成は 2 つ:

| キー | 中身 |
|---|---|
| `slots` | そのページが取る入力 — `type` / `required` / `default` と制約。カタログの**入力**表はこれを出している |
| `slide` | §2 のデッキ仕様スライドそのもの。ただし呼び出し側が埋める値はマーカーのまま書く |

レンダリングまで決まらない値は、3 種類のマーカーで置いておく。`$slot` は `slide` の
中だけ、`$density` と `$t` はどちらの部にも書ける。

### `{"$slot": "<名前>"}` — 呼び出し側の入力

そのスロットの値に置き換わる。優先順は `data` で渡された値、次にスロット自身の
`default`。どちらも無ければエラー（`no value for slot: <名前>`）で、テンプレートが
宣言していないスロットを渡した場合も同様。`required` なスロットは `slide` のどこかから
参照されていなければならない — 必須なのにページが刷らない入力はテンプレート側の
バグなので、レンダリング時に弾く。

### `{"$density": {"print": …, "presentation": …}}` — 密度ごとの値

2 つのキーは両方必須で、`$density` と並ぶ兄弟キーは置けない。どこかでこのマーカーを
使うテンプレートは、有効な `defaultDensity` を宣言していなければならない。密度の解決は
入力検査より**先**に走るので、`$density` オブジェクトで書いた `maxLength` は比較の
時点では既にただの数値になっている。密度はスライド → spec → `defaultDensity` の順。

### `{"$t": "<キー>"}` — スライドが自分で刷る語

`slide-templates/i18n/<lang>.json` から引く。表の見出し、軸の両端、`出典:` のような
語のこと。`$t` と並ぶ兄弟キーは置けず、キーは文字列でなければならない。要求した言語に
無いキーは、空にするのではなく既定言語（`ja`）へフォールバックする。未訳が空欄ではなく
「日本語のまま出ている語」として見えるようにするためで、どちらの言語にも無いキーは
エラーになる。

言語はスライド → spec → `ja` の順。`data` に書いた内容は翻訳されない。訳されるのは
テンプレート自身が持っている語だけである。テンプレート外で描く図も
`Canvas._label()`（[diagrams.md](diagrams.ja.md)）から同じリソースを引くので、
1 枚の中で言語が食い違うことはない。

スロットの `default` 自体を `{"$t": …}` にしてもよい。入力の型検査より前に解決するので、
`"type": "string"` のスロットはちゃんと文字列を見る。

`decision-record` は 3 つとも使っている:

```jsonc
{
  "slots": {
    // 密度で変わる制約
    "title": { "type": "string", "required": true,
               "maxLength": { "$density": { "print": 38, "presentation": 30 } } }
  },
  "slide": {
    "layout": "BLANK",
    "figures": [
      { "type": "table", "x": 0.5, "y": 1.62, "w": 9.0,
        // テンプレート自身の語。言語ごとに訳される
        "headers": [{ "$t": "adr.option" }, { "$t": "adr.verdict" },
                    { "$t": "adr.rationale" }],
        // 呼び出し側のデータ。翻訳されない
        "rows": { "$slot": "options" },
        "size": { "$density": { "print": 9, "presentation": 10 } } }
    ]
  },
  "defaultDensity": "print"
}
```

展開は検証・生成・`--into` のいずれよりも前に走るため、`--dry-run --strict` を使えば
入力の不足や超過を、何かが作られる前に捕まえられる。
