# Instant Meshes / 共通形状比較（V7）
上流 wjakob/instant-meshes revision 7b3160864a2e1025af498c84cfed91cbfb613698 (2019-11-03)。再帰サブモジュールは固定コミットで取得。LICENSE.txtはBSD 3条項に相当する文面に追加条項があるため原文で審査する。上流と依存ライセンスは別。既存ゲームにバイナリを同梱しない。
## 候補作成
レビュー済み実行ファイルのSHA256を指定。作者の静的形状OBJのみ。UV・材質・頂点カラー・関節・アタッチポイントは引き継がない。入力から位置と三角/四角面のみを抽出した独立OBJを作り、元ファイルと候補用入力をハッシュで照合。
```sh
python tools/oss_v7/instant_meshes_candidate.py run "/reviewed/Instant Meshes" source.obj new-output --target 96 --exe-sha256 REVIEWED_SHA256
python tools/oss_v7/instant_meshes_candidate.py compare source.obj candidate.obj
```
Python 3.12環境、numpy 1.26.4、scipy 1.15.3、trimesh 4.7.4、rtree 1.4.0。新規ディレクトリにgeometry_input.obj, candidate.obj, solver.log, receipt.json。既存制作への自動採用なし。
## 共通比較
同一入力座標系・同一元メッシュに対し、別のリトポロジーソフトのOBJ出力も compare で測定できる。面数、全四角面、連結成分、Euler数、境界成分、境界辺、非多様体辺を記録。元bbox対角線で正規化し、両方向の頂点・面重心・辺中点から対象三角面への最近傍距離をRMS/P95/最大で報告。四角面は固定対角線で三角分割して測定。自己交差、非多様体頂点、厳密Hausdorff距離、局所機構/UV維持は別の検査。
暫定1%最大サンプル距離は候補の選別用であり正式SERA承認基準ではない。異なる入力のCurioMesh/Meshify過去測定値とは直接比較しない。正式モデル制作はモデスタ＋Blender、実描画審査、四角面正本維持。
## 専用実行
.github/workflows/oss_v7_instant_meshes.yml で固定上流ソースからビルドし、192三角面の溶接済み立方体に24/96面目標を設定。実際の出力面数は要求値と異なる場合がある。コード実装・ビルド・実行・候補採否・目視承認を分けて扱う。
