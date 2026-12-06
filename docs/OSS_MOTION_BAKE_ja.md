# Motion Matching・Mat-Baker制作アダプター
## Motion Matching（MITコードのみ）
固定上流 57b7250e0d34a4e456a34d47e24c2f05fdcc711e。取得するのはcommon/vec/quat/array/character/database/springのヘッダーとライセンス。上流の非商用アニメーションデータ・学習済みデータは取得・使用しない。
```sh
g++ -O2 -std=c++17 -I /reviewed/Motion-Matching tools/oss_v7/motion_query.cpp -o motion_query
./motion_query < features.txt > candidate.json
```
入力は空白区切り: 1行目 n_frames n_features n_ranges current_frame transition_cost ignore_range_end ignore_surrounding。current_frame=-1は現在フレームなし。次のn_ranges行は連続した半開区間 start stop（全フレームを分割）。次のn_frames行は作者が同一正規化・重みで設計した特徴量、最後は同じ次元のquery。入力単位・クリップの対応は呼出元で保持。結果は選択フレーム、二乗距離+遷移コスト、総当たり照合、合成スプリング例。実リグ・接地・膝ヒンジ・腿ねじれ・方向切替の評価とは別。検索結果は既存モーションを自動書き換えない。
run47698955072: 合成130フレーム2特徴量、2クリップ。高速/総当たりとも90、cost0、spring 60サンプル後0.998994291。
## Mat-Baker（GPL-3.0-or-later、別プロセス）
固定上流 879d9d28ca8112b9455e1bb4ca313d9ac6655f03 のレビュー済みローカルソースを明示。Blender 4.5.3、Cycles CPU、作者の既存材質をコピーし、独立平面UVにベイク。実行は隔離制作環境で行う。上流アドオンをSERAゲームに同梱しない。
```sh
blender --background --disable-autoexec /private/source.blend --python-exit-code 1 --python tools/oss_v7/mat_baker_planar.py -- --addon /reviewed/Mat-Baker/mat_baker/__init__.py --material MaterialName --output /private/new-output --size 1024
```
出力 roughness.png, metallic.png, orm.png, receipt.json。ORMのAOは1固定、実AOではない。平面材質のみ、元のオブジェクトUV・アルベド・法線・ゲーム割当は変更しない。未検証材質は候補扱い。
run47698955072: 合成checkerのラフネス0.2〜0.8、metallic0.6、1024px 3PNG。実SERA素材、目視、ゲーム同一描画未確認。
