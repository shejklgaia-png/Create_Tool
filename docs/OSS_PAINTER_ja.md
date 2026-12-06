# Open Painter / Material Painter制作接続
Open Painter GPL-3.0-or-later 固定6786378c93e4eed4dbfcebb3020813f0801f7b32。Blender 5.2以上のUI全体は未導入。純NumPy blend_modes/metrics/channel_pack のみをレビュー済み独立checkoutから使用。アシスタント、Codex、オンラインライブラリ、GPU、汚れ生成は不使用。SERAの既存UVを維持する。
```sh
python tools/oss_v7/open_painter_layers.py /reviewed/open_painter plan.json new-output
```
plan format=SERA_OPEN_PAINTER_LAYERS_V1、albedo/ormはRGB1024px、allowed_maskはL二値1024px、layersは1〜32個（name, mask=L1024px, mode, opacity, channels）。channelsはalbedo（sRGB 0..1の3値）/occlusion/roughness/metallic（0..1）。maskは作者が指定、許可外への塗装は禁止。色は線形RGB合成、データマップは通常合成。出力5PNGとreceipt。元UV・原本は変更しない。
Material Painter GPL-3.0-or-later 0.1.8 固定f176e6c7d86779d0f944482c11346d772a2291b3。実アプリはGPU/描画環境を必要とするためローカルのみ。公式MCPは127.0.0.1、port39831〜39840、標準で無効。ネットワーク公開・トンネル・認証回避なし。作者がレビュー済みコピーを開き、MCPを明示的に有効化。自動更新/オンライン機能を無効化し、終了後はMCPを無効化。別プロセスや他のローカル利用者からのアクセスにも注意。
```sh
python tools/oss_v7/material_painter_local.py
python tools/oss_v7/material_painter_local.py --export --expected-state-sha256 REVIEWED_STATE_HASH --output NEW_DIRECTORY
```
get_state/list_presets/export_textures のみ。Godot 4 (ORM)、1024px、PNG8bit、dilate:8。出力先は新規。作業データのload/save/paint/deleteは禁止。state hashは完全なデータハッシュではないので別コピーを使用し、同時編集しない。実機起動・書出は未検証。両方とも候補のみ、既存テクスタの制作正本と実描画承認を維持。ゲームCIなし。
