# 3DOM mesh-optimizer / MCP for Blender の限定制作接続
3DOM GPL-3.0固定a1e76f43b9257be5288ad18c52b640c6a3f4829a。公式全工程はPartUV/CUDA等を要求するため実行せず、c++/cgal/remesh.cppだけをCGAL6.1の公式tar SHA照合で独立ビルド。上流の高速化用fast-math/stack-protector無効化は使わず、C++17 clang++ -O1、Eigen3。apt依存の版は実行環境に従い、完全再現ビルドではない。作者の静的三角OBJのみ。設定はbbox対角線比。原本と別OBJのハッシュ、位相指標、双方向サンプル表面距離を記録。三角面中間参考候補であり四角面原本にはできない。シャープエッジ保存、UV/材質/rig、全パイプラインは未検証。
```sh
python tools/oss_v7/cgal_reference.py /reviewed/remesh triangulated.obj new-output --exe-sha256 REVIEWED_HASH
```
MCP for Blender GPL-3.0-or-later固定69efd711b98d028424098e6deeb77f0327e2dcd6。addon.pyの固定git blob c4463a82f72b2c91b29a226206e64dd339ce2f4fを照合し、get_scene_info/get_object_info/_get_aabbのみを抽出してBlender4.5.3で直接実行する。上流トップレベル・addon登録・サーバー・任意コード実行API・ネット通信・外部生成・テレメトリは起動しない。これは実MCP通信接続ではなく固定上流検査関数の利用。作者の別コピーBLENDを--disable-autoexecで開く。読み出し対象のオブジェクト名を指定、元ファイルSHA保持、JSON候補出力。scene一覧は上流の先頭10件制限。ネイティブGodot描画承認を代替しない。
```sh
blender --background --disable-autoexec /private/reviewed.blend --python-exit-code 1 --python tools/oss_v7/blender_mcp_inspect.py -- --addon /reviewed/mcp-for-blender/addon.py --output /private/new-inspection.json --object ObjectName
```
MCPサーバーそのものは任意コード実行などの能力を持つため未導入。インストーラー・外部公開・利用者PC接続なし。全OSSを導入完了と表現しない。ゲームCIなし・既存承認原本変更なし。
