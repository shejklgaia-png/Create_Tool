# NEXUS ポーズエディター

本編の `NEXUS_pose` を再生した展示リグで、標準A・セラホワイト・ARIAのポーズを編集します。元の姿勢と装備別の展示補正を初期値にし、編集値はローカル回転の差分として保存します。`SERA_NEXUS_POSE_V1` のJSONには装備、原本コミット、関節UUID、角度および腰高を保持します。

公開版は `docs/previews/nexus/pose-r1/` にあります。Godot Web 4.7.2の本編照明・モデル材質・共通可視ID輪郭を使用します。機体を確認しやすい無地背景と編集用カメラを使います。WebGLのインスタンス変数上限に合わせ、選択中の装備だけに本編の材質処理を適用します。

## ビルド

`source.json` のリビジョンと同じSERA本編チェックアウトを使用します。

```sh
python3 tools/nexus_pose/build.py --game /path/to/sera --stage /tmp/nexus-build --out /tmp/nexus-export
godot --headless --path /tmp/nexus-build --editor --import --quit
godot --headless --path /tmp/nexus-build --export-pack "NEXUS Web" /tmp/nexus-export/index.pck
gzip -nc /tmp/nexus-export/index.pck > /tmp/nexus-export/index.pck.gz
```

ポータル内の既存 `previews/modeling/sera-weapons/r3-native/index` をGodot 4.7.2 Webランタイムとして共有します。静的配信では既存の `index.html`・`editor.css`・`editor.js` と生成した `source.json`・`index.pck.gz` を同じディレクトリに置きます。保存先は開いたサイトのブラウザ内です。書き出したJSONは別ブラウザで読み戻せます。ポーズを本編へ反映する場合はJSONを入力として別途レビューします。
