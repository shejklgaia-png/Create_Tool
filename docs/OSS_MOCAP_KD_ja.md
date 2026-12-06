# FreeMoCap・Godot Motion Matching制作補助
FreeMoCap AGPL-3.0 固定18901a2f4a1007aee25184de8ba37e7c535356b3 (2026-11-11, v2 alpha26)。独立制作環境でOne Euro Filter3DとRealtimePointGateだけを使用。カメラ、動画、トラッカー、人体推論、ネットワーク、テレメトリは実行しない。作者の明示した有限mm座標NPY [frame,landmark,xyz] と manifest format=SERA_MOCAP_REFERENCE_V1, unit=mm, coordinate_system, fps, landmark_names を使用する。欠測は拒否。速度gateで保持したサンプルとstaleness後再取得フラグを別配列に出す。
```sh
python tools/oss_v7/freemocap_reference.py /reviewed/freemocap reference.npy manifest.json new-output
```
出力filtered.npy, held.npy, reacquired.npy, receipt.json。人体点群参考でありSERA関節の回転データではない。標準/鳥脚へのリターゲット、接地、剛体リンク、膝ヒンジ、腿長軸ねじり、遷移、実描画の既存承認は別。速度gateの一定拒否後の無条件再取得も記録して審査する。
Godot Motion Matching MIT 固定96805e30d89df4e4556fc296508b93d486b43671 (2026-11-10)。Godot4.4 GDExtension全体は導入しない。上流src/algo/kd_tree.cpp/.hの最近傍検索を独立C++でコンパイルする。最小PackedInt32Array shimはGodot ABIではなくオフライン専用。入力は1行目 n_frames n_dimensions n_queries、次の行に非負weights、次にn_frames行の同一正規化済み特徴量、その後n_queries行のquery。最大1億要素比較。検索コストを総当たりと照合し、木のシリアル化・復元後も照合。同一コストの別フレームは許容。上流kNN未実装。実ゲームに組み込まず候補検索のみ。
```sh
g++ -O2 -std=c++17 -I tools/oss_v7/mm_offline_shim -I /reviewed/godot-motion-matching/src/algo tools/oss_v7/godot_mm_query.cpp /reviewed/godot-motion-matching/src/algo/kd_tree.cpp -o mm_query
./mm_query < features.txt > result.json
```
実機のGodot拡張、root motion、AnimationTree、Androidパフォーマンスは別途確認。既存SERAのモーション原本・ゲームCI・承認を変更しない。上流コードのライセンス条件を保持、ゲームに同梱しない。
