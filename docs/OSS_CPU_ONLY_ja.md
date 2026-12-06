# GPUなし制作 V8（2026-12-07ユーザー指示）
GPU環境を要求しない。外部GPU契約、self-hosted GPU登録、ユーザーPC接続、GPU依存モデルの自動取得・起動は行わない。既存GPU用CLIは履歴/明示的な将来方針変更用で、現行制作の候補にしない。
## 利用経路
- モデリング: モデスタ/Blender CPU、libigl、CurioMesh/Instant Meshes参考候補、既存原本quad。単画像参考に限り新TripoSR CPU経路（実測状態を照合）。TRELLIS.2、Hunyuan3Dは保留し、CPU offloadをCPUのみ動作と混同しない。
- UV: 作者パーツIDを使用したxatlas、UV Toolkit補正、V4手動承認。PartUVのCUDA PAMOと非商用PartFieldは未導入。
- 材質: テクスタCPUマスク・Open Painter CPUレイヤー・Mat-Baker平面材質・SERA tools/texture_studio/cpu_pbr_bake.py（実ジオメトリAO、既存UVroughness/metallic/ORM）。Material MakerのCLI crash issue #1373は終了時の既知事例だが過去runでは有効PNG未確認。ノードグラフ互換や全GUI代替ではない。Material Painter 0.1.8はMesa lavapipeを明示した隔離CPU環境でローカル出力（実測を照合）。Godot 4 presetのHeightだけ16bitを許容、Albedo/ORM/Normalは8bit。異常形式を拒否。
- モーション: モースタCPU FK/IK、SciPy、IKPy、既存作者データMotion Matching、FreeMoCap点群、MediaPipe。MDMのutils/dist_util.pyにはCPU fallbackがあるがHumanML3D/SMPL等の依存データ・重み・配布条件を審査していない。HY-MotionのGPU依存・ライセンスも保留。文章からの拡散AI動作生成の同等代替とは扱わない。
## TripoSR CPU
公式コード107cefdc244c39106fa830359024f6a2f1c78871、公式MIT model.ckpt sha256 429e2c6b22a0923967459de24d67f05962b235f79cde6b032aa7ed2ffcd970ee (HF c1cf7716aed5aa6c1c5e174657791ef0e1327bde)、DINO configのみ f567a076ac86157a72e04dba41b4d70a82c24d00。実PyTorch CPUモデルを使用、weights_only=True、64/96/128 grid、scikit-image CPU isosurface adapter、前処理RGB作者画像、背景除去とネット検索を無効化。torchmcubesの標準C++出力とは別方式。GPUモデル重みを再配布しない。候補GLBは四角面原本ではない。公式モデル取得は公開例での明示制作専用ジョブに限る。プライベート画像は別レビュー済みオフライン環境のみ。完全なネットワーク隔離は環境側で実施。依存環境は固定直接版とpip freeze、ANTLR 4.9.3だけ公式sdistのSHA照合。出力を原本へ自動採用しない。
```sh
python tools/oss_v8/triposr_cpu.py /reviewed/TripoSR /reviewed/weights /reviewed/dino.json /private/prepared-rgb.png /private/new-reference --config-sha256 REVIEWED_CONFIG_SHA --dino-sha256 REVIEWED_DINO_SHA --resolution 64 --threads 4
```
## 参照
https://huggingface.co/stabilityai/TripoSR
https://github.com/RodZill4/material-maker/issues/1373
https://github.com/GuyTevet/motion-diffusion-model/blob/main/utils/dist_util.py
https://github.com/microsoft/TRELLIS.2
https://github.com/Tencent-Hunyuan/Hunyuan3D-2.1
https://github.com/Tencent-Hunyuan/HY-Motion-1.0
https://github.com/EricWang12/PartUV
既存ゲームCI、四角面原本、承認済みUV、関節制約、実Godot描画・目視、画像生成禁止を変更しない。CPUでの実行可能性と作品品質承認を区別。
