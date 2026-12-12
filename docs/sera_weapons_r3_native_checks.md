# 統合6LODビューの実Chrome確認

`check_native_viewer.py` は、正規Godot Webの実出力に対して、原本・stage・receiptの照合と実Chrome操作を行います。ビューのコードや元GLBを変更せず、新しい結果ディレクトリに証拠を保存します。

```bash
python check_native_viewer.py \
  --site /absolute/path/to/exported-site \
  --stage /absolute/path/to/export-stage \
  --models /absolute/path/to/models.json \
  --sera /absolute/path/to/pinned-SERA-checkout \
  --out /absolute/path/to/fresh-browser-check \
  --scope '実際の対象と段階を記載'
```

`models.json` はbuilderと同じ6キーのGLBパスマップです。絶対パスを推奨します。相対パスの場合は、builderと同じ作業ディレクトリから実行してください。Chromeが複数ある場合は `--chrome /absolute/path/to/chrome` で指定できます。PillowとPython Playwright、実行できるChromeが必要です。sandboxは有効にしたまま、SwiftShader用引数を指定します。

## 1モデル・1profileごとの選択実行

`--model KEY` と `--profile NAME` は、それぞれ1件を指定できる任意引数です。未指定の場合は従来どおり6モデル×2profileの全12caseを実行します。指定によって変わるのは実ブラウザで操作するcaseの範囲だけです。**preflightは毎回、全6件の実GLB、stage、catalog、canonical rendererとsourceのSHAを照合します。** `--models` に渡すJSONも全6キーを含める必要があります。

| 引数 | 実ブラウザの実行範囲 |
|---|---|
| 指定なし | 6モデル×2profile＝12case |
| `--model Sword_5000` | 指定した1モデル×2profile＝2case |
| `--profile desktop` | 6モデル×指定した1profile＝6case |
| `--model Sword_5000 --profile desktop` | 指定した1モデル×1profile＝1case |

modelの値は `Sword_5000`、`Sword_2500`、`Sword_1000`、`Shield_5000`、`Shield_2500`、`Shield_1000` です。profileの値は `desktop` と `mobile_touch_emulation` です。名前は大文字・小文字を区別します。

1caseを実行する例です。

```bash
python check_native_viewer.py \
  --site /absolute/path/to/exported-site \
  --stage /absolute/path/to/export-stage \
  --models /absolute/path/to/models.json \
  --sera /absolute/path/to/pinned-SERA-checkout \
  --out /absolute/path/to/fresh-Sword_5000-desktop-check \
  --model Sword_5000 --profile desktop \
  --scope '最終6モデル統合viewerのSword_5000・desktop case'
```

CIのmatrixでは同じexportを全12caseへ渡し、caseごとに新しい結果ディレクトリを使用します。各case内の全視点・toggle・zoom・gesture・エラー・画面保存の検査は省略しません。初期表示が`Sword_5000`であることも、選択modelにかかわらず従来どおり実ブラウザで照合します。

fresh contextへの分割で連続したモデル切替の確認が失われないよう、`selected_models == ["Sword_5000"]` のときだけ、各profileの通常caseを始める前に補助の連続切替を行います。既存UIをクリック／tapし、`Sword_5000 → Sword_2500 → Sword_1000 → Shield_5000 → Shield_2500 → Shield_1000` の順で、各実stateのSHA・resource path・三角形数・mesh数・選択UI・zoom=1・pan=[0,0]を確認します。その後、通常の`Sword_5000`全操作検査が再選択とリセットを行います。補助切替の追加PNGは取得しません。

この記録は各`profiles[]`内の`selection_sequence`に、要求順序と`steps[].key/observed/identity_errors/selection_ui/framing_reset/passed`、全体の`passed`として保存します。`full_case_coverage=false`、`additional_screenshots=false`を明記し、他5モデルの全操作caseを実行したとは数えません。matrixでは各profileの`Sword_5000`case、計2件だけがこの補助記録を持ちます。既定の全6モデル実行には従来の連続`ViewCheck`ループがあるため、補助sequenceを重複追加しません。

## 先に拒否する不一致

- 原本GLB、stageの6asset、catalog、site receiptのSHA不一致。
- GLBの実scene instance三角形数とcatalog/予算の不一致。
- canonical preview・本編rendererファイル・追加コントロール/武器拡張・Web配布ファイルのSHA不一致。
- 元の`Sword_5000`とcanonicalの初期`model.glb`の不一致。

`quad_evidence.json`と`quad_geometry.json`が原本と同じフォルダにある場合は、実GLBのSHA、geometryのSHA、原本Quad数も照合します。片方だけ存在する場合や、いずれかのSHAが結び付かない場合は明示的に拒否します。両方ない公開GLB-only payloadは、原本Quad証明なしと記録して処理を続けます。単なる`triangles/2`は全Quad原本の証明とは扱いません。同じ校正用GLBを6キーで使う場合は、実GLB hashの種類数と重複グループを報告し、実武器6個の形状確認とは区別します。

## 実ブラウザの確認範囲

既定ではデスクトップ1280×900と、タッチを有効にした375×812のモバイル表示を別contextで確認します。`--profile`指定時はそのcontextだけを実行します。後者はデスクトップChromeのタッチemulationで、実Android端末ではありません。

- 各選択profileで選択モデルを切り替え、catalog SHA、実ロードresource path、実mesh数・三角形数、選択UIを照合。未指定時は各profileで全6モデルを確認。
- UIにある全視点を操作し、yaw/pitchと画面を保存。
- 枠線と陰影を個別に切り替え、stateに加えてcanvasの実画素差分を確認。
- 拡大/縮小ボタン、デスクトップのドラッグとホイール、モバイルの1本指回転・ピンチ・2本指移動を確認。
- それぞれの実state、画面全体とcanvas PNG、SHA、console、page error、request failure、HTTP errorを記録。
- レイアウト、操作部の画面内収まり、モデル表示領域と操作部の重なりを確認。

操作はUIから行い、`window.seraState`を外から書き換えません。タッチemulationだけはPlaywrightの同一Chrome contextの入力APIを使用します。原本や実行時モデルを差し替えて検査結果を作る処理はありません。

## 同一フレームの画面保存

通常の各captureでは全画面PNGを実ブラウザから1回だけ取得し、取得直前の実canvas領域に対応する画素をPillowで切り出してcanvas PNGを保存します。canvasのために2回目のGPUキャプチャは行いません。切り出しは**リサイズ・補間・描画・生成を行わない、同一フレームの画素抽出**です。前後の`canvas_difference`は、従来どおり実画素を比較します。

次の条件を全て満たさない場合は、曖昧な切り出しへ進めず失敗させます。

- DPRが1で、ページがスクロールされていないこと。
- 取得前後で実canvas bbox・viewport・DPR・scrollが変わらないこと。
- canvasの境界が整数画素に一致し、幅・高さとの関係が正しく、全領域が実viewport内にあること。
- canvasが縦横200px以上で、実全画面PNG寸法がviewportと一致すること。

トップreportと各captureに`capture_mode=actual_page_screenshot_with_exact_canvas_crop`を記録します。各captureは、従来の`page_sha256`と`canvas_sha256`に加えて、実`canvas_bbox`、`crop_box_pixels`、`source_page_sha256`、`capture_geometry`と取得前後の一致を保存します。PNG圧縮データは別ですが、canvasの画素は同じ元全画面PNGからそのまま取得します。

## 結果の意味

`browser_check.json` の `browser_executed` と `functional_checks_passed` を分けて確認してください。**`functional_checks_passed=true`は、その実行の`selected_models × selected_profiles`だけの機能確認成功を意味します。1caseの成功を全12caseの成功とは扱いません。** 各profileと各モデルの既存結果構造も保存します。失敗時は可能な範囲で実state・誤モデルの差・画面を残し、成功へ変換しません。

| reportフィールド | 記録する内容 |
|---|---|
| `selected_models` / `selected_profiles` | この呼出しで実行対象として指定された文字列配列です。省略した側は全件になります。 |
| `test_scope.mode` | 全6×2指定は`full_matrix`、それ以外は`selected_cases`です。 |
| `test_scope.preflight_models` | 選択にかかわらず全6キーです。実照合の成功は`preflight.passed`で確認します。 |
| `test_scope.requested_cases` / `requested_case_count` | 選択範囲の`{model, profile}`一覧とcase数です。 |
| `test_scope.observed_cases` / `observed_case_count` / `passed_case_count` | 実際に返ったモデル検査記録の一覧・件数・その成功数です。要求しただけのcaseを実施済みへ数えません。profile全体のconsole等のエラー判定は別途残るため、件数だけで全体成功を判断しません。 |
| `test_scope.full_matrix_case_count` | 現在の全範囲である12です。 |
| `test_scope.full_matrix_requested` | この1回の実行が全6×2を要求したかを示します。 |
| `test_scope.full_matrix_functional_checks_passed` | 全6×2をこの1回で要求し、実ブラウザ機能確認が成功した場合だけtrueです。1case実行では成功時もfalseです。 |

`profiles[].profile`、`profiles[].models[]`、各modelの`operations`・`screenshots`・`passed`の構造と、profile別／model別JSONの保存先は維持しています。形式識別子も`SERA_WEAPONS_VIEWER_BROWSER_CHECK_V1`のままです。matrixの集約では、同じ全6catalog・canonical source・exportを検査した実結果であること、12通りが重複なくそろうこと、各caseの`browser_executed`と`functional_checks_passed`がtrueであることを照合してください。単体結果のフラグを全範囲の成功へ読み替えないでください。

`--preflight-only` は実ファイル照合だけを行います。成功しても `browser_executed=false`、`functional_checks_passed=false`、実観測case数0で、実ブラウザ確認を行った意味にはなりません。選択引数を併用しても、この扱いと全6件preflightの範囲は変わりません。

このスクリプトは機能確認であり、画面の美観、原画への造形一致、実Android、公開HTTPS、本編統合、完成承認は自動判定しません。保存された実画面はroot等の実レビューが必要です。元のsite receiptを承認済みへ書き換える処理はありません。

## 選択実行版の確認範囲

今回の選択実行追加ではPython AST、CLIの`--help`、変更箇所を確認しました。`preflight`、全視点・toggle・zoom・gesture、画像差分、実行時identity、layoutとエラー収集の検査内容は削減していません。captureの取得方法は上記の同一フレーム切り出しへ変更し、既存の実キャプチャを使った画素一致と不正なDPR／bbox／寸法の拒否をローカルで確認しました。補助selection sequenceも実UIからの読取・操作のみで、stateを外から書き換えません。この改訂版での実Chrome操作・切替・取得の安定性は後続の専用Actionsで確認します。ローカルの構文・CLI・画素処理確認を実ブラウザ合格とは記録していません。


## 実描画の縦横比と入力待ちの観測

統合版の実スクリーンショットで、Godotのwindow全体を使う描画bufferと、操作UIを除いたCSS canvasの寸法が異なり、スマホ幅で形が縦に圧縮されていました。修正版は公式policy 0を明示し、実CSS領域からbufferを設定します。checkerはreceipt・実export HTMLのpolicy 0、実builder SHAを確認します。各captureではDPR=1のCSS bboxと実canvas.width/heightの一致、実Godot viewportの縦横比の一致を確認します。正規projectはcanvas_items/expandを使用するため、Godotの論理解像度の絶対値はCSS pixelと異なっていても、比率が1px相当の丸め誤差内なら受理します。以前の歪んだ実画像は履歴として保持します。

各captureのgeometry_beforeを画像取得前にcapture_attemptsへ保存し、取得後にPNG hashとgeometry_afterを追記します。比率検査の失敗や画像取得timeoutでも、得られた実情報を残します。ソフトウェア描画の実試行では10秒timeout後に正しいstateへ切り替わったケースがあったため、全UI入力の機能確認待ちを通常のPlaywright既定と同じ30秒に揃えました。全UI入力の実経過秒・成功/失敗・10秒超の有無を記録し、input_wait_policyに性能合格ではないことを明記します。旧timeout記録は保持しています。これらのボタンはページ遷移をしないためmouse clickの不要なnavigation待ちを除き、その後に実Godot stateと画素を必ず照合します。tapは同APIでこの設定に効果がないため変更していません。実Chromeでの機能確認を性能保証やAndroid確認へ読み替えません。


並列試行の実CDP記録で、タッチ操作終了後にfinallyがもう一度touchEndを送って「Must send a TouchStart first」になっていたことを確認しました。修正版は有効なtouchの有無を追跡し、既に終了したtouchへ終了イベントを重複送信しません。操作・エラー確認を省略せず、cleanup時の実状態と追加送信の有無を記録します。
