# GPUローカル実行経路（V7）
公開CPU ActionsからユーザーPCへ接続しない。ローカル専用仮想環境を作者が用意し、公式配布元とコード・重み・依存・ライセンスを別審査してから実行する。外部GPU契約、自動ダウンロード、ネットワーク公開は行わない。
TripoSRのみ個別CLI接続（推論未検証）。公式 run.py の local pretrained path、--no-remove-bg、GLB、CUDAを利用。入力は作者の既存RGB設定画（灰色背景、適切な余白）、画像生成は行わない。
```sh
python tools/oss_v7/triposr_local.py /absolute/venv/bin/python
python tools/oss_v7/triposr_local.py /absolute/venv/bin/python --run --checkout /reviewed/TripoSR --weights /reviewed/weights --weight-sha256 ACTUAL_REVIEWED_SHA256 --config-sha256 ACTUAL_REVIEWED_SHA256 --image /private/source.png --output /private/new-candidate --acknowledge-reviewed-license-and-dependencies
```
Windowsは対象venvのScripts/python.exe。必要空きVRAM6GiBを事前確認、CPUへ暗黙にフォールバックしない。重みのハッシュは信頼済み配布物から別途審査済みの実値を指定する。任意コードを含む第三者依存やpickle等は信頼・隔離が必要。環境フラグはネットワーク隔離そのものではない。ローカルで通信を遮断した環境を使う。推論候補は四角面原本ではないため正規モデスタへ直接上書きしない。TRELLIS.2、Hunyuan3D、HY-Motion、MDMは個別環境・ライセンス・依存審査と実機実行未完了。
公式: https://github.com/VAST-AI-Research/TripoSR/blob/107cefdc244c39106fa830359024f6a2f1c78871/run.py
