# OSS制作ブリッジ V1（2026-12-06）
全32候補を tools/oss_bridge.py に登録。これは制作専用の任意実行基盤で、ゲームの実行時依存ではない。登録・発見・実行・品質承認は別状態。現段階でインストール済み・実証済みとは扱わない。上流URL、ライセンス、依存版、モデル重み、商用利用条件は導入時に再確認する（特に生成AI・小規模プロジェクト）。第三者コード・モデルの自動ダウンロードや任意コードのネットワーク公開はしない。

## ChatGPTの利用方法
- 制作着手時に catalog を参照し、対象に合う処理と実行可能性を判断する。既存モデスタ、テクスタ、モーラボ、パーファクの正本経路を置き換えない。
- Python CLIは制作ワークステーションの仮想環境内で利用する。下記はインストール候補名であり、承認済みの互換バージョンに固定してからインストールする。NumPy、libigl、xatlas、Pillow、opencv-python-headless、SciPy、ikpy。MediaPipeは別環境で扱う。
- GPUモデルは個別環境に分離。既存の画像生成禁止、商用ライセンス審査、VRAM要件、重みライセンスを確認。未承認の生成結果はゲームに投入しない。
- GitHub接続だけのChatGPTではCLIの起動を装わない。実行環境を利用できる場合にのみ実行し、ログ・成果物・ハッシュを保存。
- Blender連携は原則ローカルのheadless実行。Blender MCPは任意コード実行の権限があるため、隔離された明示許可環境に限定する。
- 外部起動には手元でレビューしたlauncher JSONが必要。実行ファイル・固定した版・ライセンス・入出力契約を確認し、ネットワーク/権限を隔離する。外部アプリにCLIがない場合は専用ラッパーの実装が必要。catalogに載るだけで対応完了ではない。

## CLI
```sh
python tools/oss_bridge.py catalog
python tools/oss_bridge.py normals triangulated.npz output/normals.npz
python tools/oss_bridge.py uv triangulated.npz output/atlas.npz --resolution 1024 --padding 4
python tools/oss_bridge.py paint base.png output/paint.png --mask armor.png --color '#ffffff'
python tools/oss_bridge.py edges base.png output/edges.png
python tools/oss_bridge.py resample rotations.json output/rotations.json --fps 60
python tools/oss_bridge.py ik leg.urdf output/ik.json --target 0.1 0.2 0.3
python tools/oss_bridge.py external model.glb output/model.glb --engine gltf-transform --config /private/launchers.json
```
NPZは vertices=Nx3、faces=Mx3（出力専用三角形）。UV出力のvertex_mappingを使って法線・材質・骨ウェイト等の属性を別途転写する。四角面原本は不変。回転JSONは times（秒、昇順）と quaternions_xyzw（単一関節のキー列）。URDFはローカル軸・リンク長・関節範囲・対象末端の確認が必要。IK出力は候補でありSERAの膝ヒンジや腿ツイストの自動合格を意味しない。

外部launcherの例（実行前に実版・パス・ライセンスを確認し、プレースホルダーを置換）:
```json
{
  "gltf-transform": {
    "revision": "REPLACE_WITH_REVIEWED_VERSION",
    "license_review": "REPLACE_WITH_REVIEW_DECISION",
    "argv": ["/absolute/path/to/gltf-transform", "copy", "{input}", "{output}"]
  },
  "blender": {
    "revision": "REPLACE_WITH_REVIEWED_VERSION",
    "license_review": "REPLACE_WITH_REVIEW_DECISION",
    "argv": ["/absolute/path/to/blender", "--background", "--factory-startup", "--python", "/absolute/path/to/reviewed_adapter.py", "--", "{input}", "{output}"]
  }
}
```
承認後のみ license_review を approved_for_this_use に設定。全候補で同じ起動契約を利用できるが、上流ごとの専用ラッパー・GUI連携・WASM・GPU環境は個別実装・確認が必要。外部実行はサンドボックスそのものではない。原本を読み取り専用にして隔離する。

## 必須品質ゲート
- モデスタ: 四角面原本維持、部位・稜線・法線・アタッチポイント・シルエット保護、描画頂点数と三角形数を分ける。ゲーム同一描画と多方向目視。
- テクスタ: 1024px、UV重複・歪み・密度・余白・ミップ、色替えマスクと発光保護、UV変更時は再投影と色境界確認。
- モーラボ: 膝の軸外回転と腿の追加ツイスト禁止、固定リンク長・接地・足滑り・補間・8方向・始停・旋回の検査。単純な人体生成を鳥脚に直接適用しない。
- 生成モデル・GLBの採用: ライセンス確認、正本保持、部位分割、四角面化、UVと骨属性の転写、既存のポータル公開ゲート・承認手順を通す。
- CLIは候補とSHA256を出力する。品質合格、ゲーム採用、実行環境への導入を自動宣言しない。現行ゲームCI・画像生成ルールを維持。

関連知見: SERA_knowledge の 2026-12-06-21-modeling、2026-12-06-12-texture、2026-12-06-09-motion。
