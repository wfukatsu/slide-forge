*[English](diagrams.md)*
# 図解を描く（diagrams.py と Canvas ファミリー）

`scripts/diagrams.py` の `Canvas` と、そこに混ざる各ファミリー（charts / illustrations /
patterns / icons / cloud_icons / images / code_block）の使い方・作図規約・自己点検。
テンプレートの `colors` から配色を組み立てるため、テーマから外れない。座標はインチ、
複合部品の戻り値は描画領域の下端 y。

```python
from diagrams import Canvas, lighten
ref = deck.add_slide("TITLE_ONLY", title="…")   # BODY を持たないレイアウトが図に向く
d = Canvas(deck, ref["slideId"], template)

d.flow(0.6, 1.0, 8.8, 0.8, ["Inner Loop", "Middle Loop", "Outer Loop"])   # 工程フロー
d.cards(0.5, 2.0, 9.0, 1.5, [("見出し", "本文"), ...])                      # 横並びカード
d.cards(0.5, 2.0, 9.0, 2.0, items, icons=["lock", "gear", "bulb"])        # 見出しの上にピクトグラム（こちらを優先）
d.hbars(0.5, 3.6, 7.4, [("従来", 1220, "1,220h"), ("AI駆動", 56, "56h")])   # 横棒グラフ
d.metric(8.0, 3.6, 1.4, 1.0, "22x", "工数削減", color=d.P.success)          # 大きな数値
d.box(...) / d.solid(...) / d.label(...) / d.band(...) / d.arrow(...)       # 基本部品
d.label(x, y, w, h, "\n".join(items), bullets=0)  # ネイティブの箇条書き。折り返しが本文の頭にそろう
```

折り返す日本語は、語の途中ではなく文節の切れ目で改行し（「基準を｜定める」）、
行の長さをそろえて最後の行に 1 語だけ残らないようにする。改行で増える行の
高さが箱にないときや、1 つの文節が列より広いときは Slides の折り返しに任せる。
箇条書きには手を入れない。`Canvas.PHRASE_WRAP = False` で止められる。

9 つの手段（構造図・表グラフ・イメージ図・フレームワーク図・イベント案内・アイコン・
クラウドアイコン・画像・コードブロック）はすべて同じ `Canvas` のメソッドなので、
1 枚のスライドに混ぜて使える。
ファミリー別の詳細は [references/charts.md](charts.ja.md) / [references/patterns.md](patterns.ja.md) /
[references/events.md](events.ja.md) / [references/images.md](images.ja.md) / [references/icons.md](icons.ja.md) /
[references/cloud-icons.md](cloud-icons.ja.md) / [references/code-blocks.md](code-blocks.ja.md)、実例は
`examples/charts-demo.json` / `examples/patterns-demo.json` /
`examples/event-announcement.json` / `examples/illustration-gallery.json` /
`examples/icon-gallery.json` / `examples/cloud-architecture.json`。

## イメージ図・アイコン・画像

```python
d.icon_flow(0.5, 1.3, 9.0, [("person", "利用者"), ("server", "API"),
                            ("database", "台帳")], size=0.92)
d.asset_icon_flow(0.5, 2.6, 9.0, [("job-seeker", "求職者"), ("interview", "面接"),
                                  ("job-offer", "内定")])
d.pyramid(1.6, 2.4, 6.8, 2.4, ["経営指標", "業務指標", "システム指標"])
d.iceberg(0.5, 1.0, 9.0, 3.6, above=["画面の使い勝手"], below=["データモデル"])
d.image(0.6, 1.1, 4.2, 2.6, "assets/shot.png", fit="contain", caption="管理画面")
d.ai_image(5.2, 1.1, 4.2, 2.6, "夜間に自動でビルドが回っている様子")
```

ピクトグラムは 32 種（`person` `server` `database` `cloud` `lock` `shield` `bot` …）。
比喩図は `pyramid` / `funnel` / `venn` / `iceberg` / `balance` / `steps` / `layers` /
`hub` / `matrix` / `before_after` / `comparison` / `journey` / `timeline`。
アカウントグラフ（`influence_graph` / `outcome_tree`）は
[account-graphs.md](account-graphs.ja.md) を参照。

ブランドのアイコンは `assets/scalar/pictograms/` に 62 種（`evidence-chain` `data-bank`
`public-key` `interview` `consent` …）。**「情報銀行」「証拠チェーン」「内定」の
ような業務語彙は `illustrations` では描けないので、こちらを使う。** 名前は slug でも
日本語名でも引ける。素材は単色なので、既定でテンプレートの主色に染まる。

```bash
.venv/bin/python scripts/icons.py --list          # 62 種を一覧
.venv/bin/python scripts/icons.py --search 情報銀行 # 日本語名・英語名・タグで探す
```

クラウドサービスのアイコン（AWS / Google Cloud / Azure の公式 1,757 種）は
`cloud_icon` 系。**名前は推測せず必ず検索して確かめる**（ファイル名は
`Arch_Amazon-EC2_64.svg` のような形で、勘で書くと必ず外れる）。
**色の変更・回転・反転は各社の利用条件で禁止**なので、引数自体を持たせていない。

```bash
.venv/bin/python scripts/cloud_icons.py --search s3            # 別名でも引ける
.venv/bin/python scripts/cloud_icons.py --list --vendor aws --category groups
```

```python
d.cloud_zone(0.45, 1.05, 9.1, 2.5, vendor="aws", title="AWS  ap-northeast-1")
d.cloud_icon_row(1.0, 1.9, 8.0, [("aws:rds", "RDS"), ("aws:simple-storage-service", "S3")])
```

**迷ったら `illustrations`。** AI 生成は表現力が高い代わりに、課金済みの
`GEMINI_API_KEY` が要る（画像モデルは無料枠のクォータが 0）。図形で描くほうは
オフラインで動き、テンプレートの配色に必ず従い、何度作り直しても同じ絵になる。

**回転した図形に文字を入れてはいけない。** 台形などを 180 度回して使うとき、
`text=` を渡すと文字も一緒に逆さまになる。図形は `text` 無しで描き、`label()` を
重ねること（`shape()` は 0/90/270 度以外の回転に文字を入れると警告する）。

デッキ仕様（JSON）からは `figures` で使える。`--dry-run` は API を呼ばずに
図を座標へ展開して検査する（`--strict` を併用すると警告 1 件でもエラー終了）。

```json
{ "layout": "TITLE_ONLY_PROPOSAL", "title": "…",
  "figures": [
    { "type": "icon_flow", "x": 0.5, "y": 1.3, "w": 9.0,
      "items": [["person", "利用者"], ["database", "台帳"]] },
    { "type": "asset_icon_flow", "x": 0.5, "y": 3.1, "w": 9.0,
      "items": [["personal-info", "個人情報"], ["data-bank", "情報銀行"]] }
  ] }
```

## 表・グラフ・コードブロック

表と本格的なグラフは `charts`（同じ Canvas に生えている。[references/charts.md](charts.ja.md)）。
表はネイティブテーブルなので生成後にユーザーが編集できる。棒・折れ線は基線ゼロ・
系列色固定（色覚検証済みの並び）・数値の直接ラベルという規約込みで描かれる。

```python
d.table(0.5, 1.2, 9.0, ["項目", "従来", "提案"], [["構築期間", "6ヶ月", "2ヶ月"]])
d.vbars(0.5, 1.2, 6.0, 3.2, [("2023", 120), ("2024", 210), ("2025", 380)])
d.vbars_grouped(0.5, 1.2, 9.0, 3.4, ["Q1", "Q2"],
                [("従来", [40, 42]), ("提案", [18, 12])], unit="h")
d.linechart(0.5, 1.2, 9.0, 3.2, ["1月", "2月", "3月"],
            [("p95", [320, 180, 90])], unit="ms")
d.combochart(0.5, 1.2, 9.0, 3.2, ["1月", "2月", "3月"],
             ("受注件数", [100, 120, 160]), ("p95", [420, 510, 740]),
             line_unit="ms")   # 左軸が棒、右軸が折れ線。両軸とも 0 起点
d.pie(0.7, 1.3, 2.8, [("移行済み", 62), ("移行中", 23), ("未着手", 15)])
```

コードサンプルは `code_block`（[references/code-blocks.md](code-blocks.ja.md)）。等幅 + ハイライト付き、
角は直角。高さは実効行高（`行数 × size × ls × 1.45 / 72 + 0.14in`）で見積もる。

情報量の多いページでは `text_margin`（インチ）でテキストの内側余白を詰めると、
同じ枠により多く入る。この余白を設定するフィールドは Slides に無いので、
負のインデントで作っている（`references/api-notes.ja.md` §14）。呼び出しごとに
渡すか、`d.text_margin` でキャンバス全体に効かせる。

```python
d.text_margin = 0.02                       # このスライドの図形・セルすべて
d.table(0.5, 1.2, 9.0, headers, rows, text_margin=0.02)   # この表だけ
```

枠からはみ出すテキストは**自動で枠に合わせる**。API では Slides 自身の「はみ出す
場合は縮小」を有効にできず（`references/api-notes.ja.md` §14b）、Slides ははみ出しを
枠の外に描くため、キャンバス側で行う。まず余白を詰め、それでも入らなければ 0.5pt
刻みでフォントを縮める（元の 70%、8pt 未満にはしない）。収まっているテキストは
指定どおりに描く。調整した箇所は `d.fit_notes` に残り、ビルド時に `fit:` として
表示される。下限まで縮めても入らないものだけが `audit_text_fit()` に出る。

```python
d.text_fit = "shrink"         # 既定: 余白 → フォントの順に詰める
d.min_font_size = 9           # このキャンバスでの縮小の下限（pt）
d.box(0.5, 1.2, 2.6, 0.6, text=long_text, text_fit="grow")  # 揃えの基準辺を保って枠を高くする
d.label(0.5, 2.0, 3.0, 0.3, caption, text_fit="none")      # 何もしない（検査が報告する）
```

spec では `textFit` / `minFontSize` をスライド単位か `defaults` に書く。

余白を詰めるのは文字の揃えと反対側だけなので、左揃えのラベルは隣と左端がそろった
まま（CENTER は両側を詰める）。印刷用のコードファーストのデッキでは
`d.min_font_size = 8` を指定する（spec の `"density": "print"` に相当）。
調整前後の画像は [`README.ja.md`](../README.ja.md#テキストの適合) を参照。

```python
d.code_block(0.5, 1.0, 6.1, 2.9, code, lang="java")  # java/graphql/json/bash
```

## 図形を結ぶ線

**図形どうしを結ぶ線は座標で書かない。** `createLine` は座標をそのまま受け取るだけで
図形との位置関係を検証しないため、端点がずれていても API はエラーにしない。
「矢印が図形から浮いている / 枠に食い込んでいる」は生成してサムネイルを見るまで気づけない。

**矢印の両端は「箱の辺」に置く。** ピクトグラム（`icon` / `cloud_icon` /
`asset_icon`）やラベルには矢印が着地できる辺がない。アイコンやその下の文字を
狙って座標を打つと、矢印が宙に浮くか文字の上で止まる。つなぎたいものは
`d.node()` で箱に入れ、箱どうしを下のヘルパーでつなぐ。

```python
a = d.shape(1.0, 1.0, 1.6, 0.6, text="A")    # shape() 系は objectId を返す
b = d.shape(4.0, 2.0, 1.6, 0.6, text="B")
db = d.node(1.0, 3.0, 1.2, 0.9, "DynamoDB", cloud_icon="aws:dynamodb",
            icon_size=0.4)                   # アイコン＋ラベルの箱。id を返す

d.vlink(a, db)                   # 垂直: 上の箱の下辺 → 下の箱の上辺
d.hlink(a, b)                    # 水平: 左の箱の右辺 → 右の箱の左辺
d.elbow(band, cosmos, sy=...)    # 直角に折れる線（側面から出て、相手の側面へ）
d.connect(a, b)                  # API のコネクタとして接続。図形を動かすと線が追従する
d.connect(a, b, category="BENT") # エルボー。1対多のファンアウトで経路が交差しにくい
d.link(a, b)                     # 中心を結ぶ線と辺の交点を端点にする（斜めでもぴたり）
d.edge_point(a, (tx, ty), gap=0.04)          # 辺の一点だけ欲しいとき
d.line(..., free=True)           # 軸・目盛り・引き出し線など、接しないのが正しい線
```

| 用途 | 使うもの |
|---|---|
| 縦に並んだ箱 A → B（層構成図） | `d.vlink(a, b)` |
| 横に並んだ箱 A → B（処理の流れ） | `d.hlink(a, b)` |
| 複数の箱 → 1 本の広い帯（アプリ群 → 基盤） | 各箱から `d.vlink(box, band)`。狭い方の箱の中心を通るので平行に並ぶ |
| 位置がずれた箱へ直角に回り込む | `d.elbow(a, b)` |
| 図形 A → B。動かしても追従してほしい | `d.connect(a, b)`（接続サイトは辺の中点のみ。広い帯へ複数つなぐと 1 点に集まる） |
| 図形 A → B。斜めに辺へぴたりと合わせたい | `d.link(a, b)` |
| ピクトグラム → ピクトグラム（`icon_flow` 等の合成部品の中） | 部品が隙間に置く矢印。つなぐ線ではない |
| 経路の折れ点・軸・引き出し線 | `d.line(..., free=True)` |

`vlink()` / `hlink()` は、箱どうしが縦（横）に重なっていないと例外を出す
（宙に浮いた矢印になるため）。その場合は `elbow()` か `link()` を使う。

`connect()` の接続サイトは位置関係から自動で決まる（0=上 1=左 2=下 3=右）。

`audit_connectors()` は 2 段階で判定する。

- **辺につなぐ線**（`link` / `vlink` / `hlink` / `elbow`、手書きで `_anchored=True`
  を付けた線）: 両端が図形の辺から `CONN_ANCHOR_TOL`（0.08in）以内にあること。
  テキストボックスは辺とみなさない。アイコンの下のラベルで止まった矢印はここで捕まる。
  片端だけを辺に付ける線は `_anchored=(True, False)` のように組で指定する
- **それ以外の線**: どの図形からも 0.22in 以上離れた端点と、図形の内部に
  0.06in 以上食い込んだ端点を返す。ゾーンのような大きな容器とテキストボックスは
  判定から外れる（矢印が容器の中を通るのは正常なため）

**生成前に必ず呼ぶこと。** 以前は `_anchored=True` の線が判定から外れていたため、
手で座標を打った矢印のずれが検査を素通りしていた。

## 自己点検（audit 4 種・生成前に必ず呼ぶ）

どれも座標だけで分かる不具合で、放っておくとサムネイルを見るまで気づけない。

```python
for msg in (d.audit_bounds() + d.audit_connectors()
            + d.audit_overlaps() + d.audit_text_fit()):
    print(msg)
```

| 検査 | 拾うもの |
|---|---|
| `audit_bounds()` | スライドの外へ出た図形・線の端点 |
| `audit_connectors()` | 端点がどの図形にも接していない／図形に埋まっている矢印 |
| `audit_overlaps()` | 後から描いた図形に隠れた文字、ラベルどうしの衝突、**文字の上を走る線**、**伸びた表に重なる文字**。表の高さは Slides が描く高さで見る（どの行も文字 1 行とセルの余白より低くならず、8pt で約 0.34in。折り返し 1 行ごとに 1 行分伸びる）ので、配置で高さを見込み損ねた長い表はここで止まる |
| `audit_text_fit()` | 枠からはみ出して切れる文字と、最終行に 1 文字だけ残る折り返し |

`audit_bounds()` は複合パーツで効く。`pyramid` や `funnel` のように与えられた枠から
自分で座標を計算する部品は、**枠が正しくても中身が外へ突き抜ける**ことがあり、
図形単位で見ないと拾えない。

`audit_overlaps()` は Slides の描画順（後の要素が上）を使う。バナーやゾーンを
直前のブロックに重ねてしまう典型的な事故がこれで落ちる。入れ子（ゾーンの中に
中身を置く）は正常なので報告しない。

**線と文字の重なりも見る。** 矢印・コネクタ・グリッド線が字の上を走っていないかを、
線分と「字が実際に載る矩形」の交差長で判定する（`LINE_CROSS_MIN` = 0.06in を
超えたら報告）。矢印の先が字の縁を掠るのは正常なので落ちない。

ここでも描画順を見ている。**線を引いてから上に塗り図形を被せる**描き方
（`hub()` は中心から各ノードの中心へ線を伸ばし、後からノードの箱を置く）では
線は塗りに隠れて見えないので、報告しない。線より後に描かれた不透明な図形が
その文字を覆っているかどうかで判断する。

抑制するのは、その塗り図形が**文字の矩形を完全に覆っている**ときだけ。部分的にしか
覆っていない場合は報告する。見落とすより、判断を人に戻すほうを選んでいる。

## 配色とレイアウトの規約

`d.P` はテンプレート由来のパレット（`primary` / `success` / `danger` / `info` / `muted` /
`surface` / `border` / `text`。ほかに `primaryDark` / `warning` / `surfaceAlt` / `white`
も持つ）。`readable_on()` で背景に応じた文字色を自動で選ぶ。

**キャンバスが自分で刷る語はコードではなくラベルリソースから引く。** `source_note` の
`出典:`、カレンダーの曜日見出し、`so_what` のラベルなど。`Canvas._label(key, override=None)`
は呼び出し側が値を渡していればそれを返し、無ければ `slide-templates/i18n/<lang>.json`
からキーを引く。言語は `canvas.lang` で、`deck.lang`（spec の `lang` が設定する）に由来し、
既定は `ja`。固定の語が要る部品を新しく書くときは、語を直接書かずに両方の言語ファイルへ
キーを足すこと — リソースと、テンプレートからそれを引く `{"$t": …}` マーカーについては
[template-schema.md](template-schema.ja.md) の §4 にある。

**縦位置は前のブロックの戻り値で決めること。** `cards` / `flow` / `hbars` / `metric` は
描画領域の下端 y を返すので、次のブロックはその値を起点に置く。手で `2.7` のような
値を書くと、内容が増えたときに下のブロックへ潜り込む。

```python
b = d.cards(0.5, 0.9, 9.0, 1.0, items)     # b は下端 y
b = d.hbars(0.5, b + 0.2, 9.0, rows)       # 前のブロックの下から置く
d.label(0.5, b + 0.2, 9.0, 0.3, "まとめ")
```

下端が本文領域（`scalar-2026` の `TITLE_ONLY` なら y = 5.02 まで）に収まるかは
最後に確認する。

**枠の中の文字は折り返しを見越して改行位置まで書く。** カード見出しが2行になると本文に食い込む。
目安は「幅[in] × 72 ÷ フォントサイズ」文字（全角1・半角0.5）。`audit_text_fit()` が
この計算で溢れを拾う。

**箱の高さに対して固定比率で中身を割り当てない。** 「見出しに 0.7in」「数値に 52%」の
ような配分は、箱が小さいと中身が潰れて文字が切れる。自作の部品は与えられた領域に
収まるよう自分で縮ませる（`metric` は枠高からフォントサイズを算出している）。

**直線のアクセントバーを重ねる矩形は角を丸めない。** 上端・左端にバー（細い
`RECTANGLE`）を敷くカードは、本体も `RECTANGLE` で描く。角丸の縁と直線バーの端が
噛み合わず、不揃いに見える（`cards()` はこの規約で直角になっている）。バーを持たない
単独のチップ・帯は角丸のままでよい。

**大きい箱は角丸にしない。** Slides の角丸半径は固定長ではなく短辺の 1/6 なので、
箱が大きくなるほど丸みも大きくなり、パネルがぼてっと見える。`Canvas.shape()` は
短辺が `MAX_ROUND_SIDE`（0.60in）を超える `ROUND_RECTANGLE` 系を自動で `RECTANGLE`
に落とす（半径が 0.10in を超えない範囲）。チップや細い帯は短辺が小さいので角丸の
まま残る。呼び出し側で `kind` を変える必要はない。

## レイアウトに収まらない内容を足す場合

プレースホルダだけで足りないときは、`build_deck.py` をライブラリとして使い、返ってきた `slideId` に対して図形を足す:

```python
import sys; sys.path.insert(0, "scripts")
from importlib.machinery import SourceFileLoader
bd = SourceFileLoader("bd", "scripts/build_deck.py").load_module()

template = bd.load_template("templates/<id>.json")
deck = bd.TemplateDeck.create(template, title="…", folder=None)
ref = deck.add_slide("CONTENT", title="…")
deck.requests.append({"createShape": {..., "elementProperties": {"pageObjectId": ref["slideId"], ...}}})
deck.add_page_numbers()
print(deck.commit())
```

座標は `template.json` の `layouts.<KEY>.elements` の `contentTop` 相当（`body` の y）と
フッター位置の間に収める。色は `colors` のキーを使い、テンプレートの配色から外れないようにする。
