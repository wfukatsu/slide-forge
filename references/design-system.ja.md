*[English](design-system.md)*

# デザインシステム

デザインシステムは、ブランドの色と書体を 1 つのファイルで持つ。テンプレート、
デッキのエンジン、template-forge、スプレッドシートのグラフ、draw.io の図がこのファイルを
読むので、どれも同じ見た目になる。スキルは `skills/design-system`、コードは
`scripts/design_system.py`。

## 3 つの層

| 層 | 中身 | 置き場所 |
|---|---|---|
| デザインシステム（ブランド） | 色の役割、グラフの系列、言語ごとの書体、文字サイズ | `design-systems/<名前>/design.tokens.json` |
| フォーマット（資料の型） | 章名と罫線の位置、密度、ウォーターフォールの塗り方、系列の塗り方、ページ番号の書式 | `formats/<名前>.json` |
| テンプレート（マスターと座標） | レイアウト、プレースホルダー、要素の位置 | `templates/<id>.json` |

テンプレートはデザインシステムとフォーマットを 1 つずつ指す:

```jsonc
"designSystem": "consulting-navy",
"format": "consulting"
```

`compile_template()` はテンプレートを読み込むたびに動く（`build_deck.load_template`、
`TemplateDeck`、`DryRunDeck`、`Canvas`、`apply_spec_defaults`）。3 つの層を、エンジンが
以前から読んでいるキー `colors`、`style`、`chrome`、`pageNumber`、`textStyles`、
`drawText` に展開する。どちらも指さないテンプレートは何も変えずに返すので、そのデッキの
見た目は以前と同じ。`tests/test_render_snapshot.py` が、13 組の仕様とテンプレートについて
API へ送るリクエストをそのままハッシュにして、これを確かめる。

テンプレート自身に書いたキーはフォーマットより優先される。新しいフォーマットを作らずに
罫線の位置だけ変えられる。

## どちらが正か

| テンプレート | 正 | 流れ |
|---|---|---|
| copy 方式（社内マスター: Scalar、corporate、aixdevops） | マスター | マスター → `create --from-template` → デザインシステム。結び付けても、エンジンが描く部分（図、描画テキスト、共通部品）だけが変わる。マスターのテーマ色とタイトルの書体には書き込まない |
| create 方式（blank、consulting） | デザインシステム | デザインシステム → テーマ色、タイトルと本文の書体、タイトルの色、ページ番号の大きさ |

`drift` は、テンプレートとデザインシステムが食い違う箇所を報告する。抽出後にマスターが
変わった場合や、create 方式のテンプレートを手で直した場合に出る。

## ファイル形式

DTCG Design Tokens Format Module 2025.10（W3C Community Group の報告書、
<https://www.designtokens.org/tr/2025.10/format/>）。使う部分:

- `$value`、`$type`（グループから継承する）、`$description`
- 色の値は `{"colorSpace": "srgb", "components": [r, g, b], "hex": "#RRGGBB"}`。
  手書きのファイル用に、`"#RRGGBB"` の文字列も読める
- 参照: トークン全体は `"{color.role.primary}"`、一部は
  `{"$ref": "#/color/role/primary/$value"}`（JSON Pointer）
- slide-forge だけが使う値は `$extensions["dev.slide-forge"]` に置く。DTCG の寸法は
  px と rem しか使えないので、pt の文字サイズはここに置く

テーマとモードを扱う Resolver Module は使わない。

## 役割

| 役割 | 用途 | デザインシステムがないとき |
|---|---|---|
| `primary` | 主色: 見出し、棒、罫線 | `accent5` |
| `primaryDark` | 濃い帯、強調 | `primary` を 35% 暗くした色 |
| `secondary` | マスターの 2 つ目のブランド色（`accent6`） | `primary` |
| `title` | スライドのタイトル（create 方式） | `text` |
| `text` | 本文 | `dark1` |
| `muted` | 注記、出典、軸のラベル | `dark2` |
| `page` | スライドの背景、白いカード、セルの区切り | `light1` |
| `surface` | 内容の背後の薄い色のパネル | `primary` を 92% 明るくした色 |
| `surfaceAlt` | 交互の背景 | `light2` |
| `border` | 枠線 | `primary` を 65% 明るくした色 |
| `highlight` | グラフのアクセント 1 色 | `style.highlight`、なければ `accent4` |
| `label` | タイトル上の章名 | `accent1` |
| `positive` / `negative` / `info` / `warning` | 状態の色 | `accent1` / `accent2` / `accent3` / `accent4` |
| `onDark` / `onDarkMuted` | 塗った帯の上の文字と、その下の薄い 2 行目 | `#FFFFFF` / `#E8F1FA` |
| `panel` / `rowAlt` / `mutedFill` | ほぼ白のパネル、表の交互の行、控えめなチップ | `#FBFCFE` / `#F7F9FC` / `#F4F6F9` |

`color.series.categorical`（1..n）は見分ける必要がある系列の順序、
`color.series.sequential`（1..n）は 1 色相の濃から淡。グラフがどちらを使うかは
フォーマットが決める（`style.palette: "sequential"`）。

create 方式では、テーマ色の枠は役割から決まる: `dark1`=text、`dark2`=muted、
`light1`=page、`light2`=surfaceAlt、`accent1`=positive、`accent2`=negative、
`accent3`=info、`accent4`=warning、`accent5`=primary、`accent6`=secondary（デザインシステムにない場合は primary）。

## 書体

`font.heading` と `font.body` は、ラベルの言語（`ja`、`en`、`default`）をキーにした
グループか、`$value` 1 つ。`font.mono` はコードブロックの書体。図の文字は、デッキの
ラベル言語に対応する `font.body` を使う。欧文の書体には日本語の字形がないので、
`font.body.ja` には日本語の書体を指定する。指定しないと Slides が別の書体で代用する。
Slides のフォントメニューで確認した書体はすべて `slidesFontMenu` に書く。それ以外は
`validate` が警告する。

## 検証

`validate` が報告するもの:

- **エラー:** 必須の役割（`primary`、`text`、`muted`、`page`）の抜け。`page` 上の
  `text` または `title` のコントラストが 4.5:1 未満
- **警告:** `muted` が 4.5:1 未満。`label`、`primary`、`highlight` が 3:1 未満（塗りには
  使えるが、白地の文字には使えない）。隣り合う categorical の系列が、P 型・D 型の色覚の
  模擬で ΔE 10 未満（Viénot, Brettel & Mollon 1999、CIE76 ΔE）。`slidesFontMenu` にない書体。
  本文に欧文の書体しかなく日本語の書体がない

## デザインシステムに従うもの

| 使う側 | 方法 |
|---|---|
| デッキのエンジン（spec 方式と code-first） | テンプレートの `designSystem` |
| template-forge のマスター | デザイン仕様の `"designSystem"` が `brand.colors` と `brand.fonts` を埋める。登録されたテンプレートにも名前が残る |
| スプレッドシートのグラフ（`build_model.py`） | モデル仕様の `"designSystem"` が系列色とグラフの書体を決める |
| draw.io の図 | `design_system.py drawio <名前>` がスタイル文字列を出力する |
| アカウントグラフ（`build_account_graph.py`） | `--design-system <名前>` |
| Figma などのツール | `design_system.py export` が参照を解決した DTCG を書き出す |

## 同梱のデザインシステム

| 名前 | 出どころ | 結び付け先 |
|---|---|---|
| `neutral` | `templates/blank-16x9.json` | `blank-16x9`（フォーマット `presentation`） |
| `consulting-navy` | consulting 形式の配色 | `consulting-16x9`（フォーマット `consulting`） |
| `scalar-2026`、`corporate`、`aixdevops` | 登録済みの各マスターから抽出。表・罫線・文字サイズ・PPTX の設定は `templates/themes/*.json` から引き継いだ（テーマファイルの色はマスターより古かった） | なし |
| `scalar-fy27` | `templates/scalar-fy27.json` から抽出 | `scalar-fy27`（フォーマットなし）。図の文字はマスターと同じ M PLUS 1p。結び付ける前は Noto Sans JP だった |
| `navy-consulting`、`tech-dark`、`warm-minimal` | template-forge のプリセット（プリセットがこれらを名前で指す） | template-forge が使う |

`consulting-navy`（#1F3A5F）と `navy-consulting`（#1E3A5F）は近いが別物。前者は読む資料の
consulting の見た目、後者は投影用のデッキ向けの template-forge のプリセット。

## コードに残した色

次の色は意図して残した:

- コードブロックの構文の色（`diagrams.py` の `_CODE_STYLES`）。ブランドではなくコードの配色
- ピクトグラム内部の白い塗り（`illustrations.py`）。絵の一部
- 色つきの図形の上の白（`diagrams.py`、`charts.py` の `table` の既定の `bg`、
  `patterns.py` のカードの塗り）。登録済みのどのテンプレートでも `page` と同じ値
- カレンダーの灰色（`calendars.py`）
- アカウントグラフの既定の配色（`build_account_graph.py`）。draw.io の淡い色を既定のまま残し、
  `--design-system <名前>` を付けると役割から塗り直す
