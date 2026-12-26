# 機体と武装の登録（ポータルサイト）

`docs/machines.json` が全機体（プレイヤー・ボス・NPC）の台帳。一覧ページの機体欄と、共通ビューワーの「登録情報」はここから作る。カードを手で書き換えない。

## 状態
| 値 | 表示 | 意味 |
| --- | --- | --- |
| `done` | 実装済み | 配信しているゲームで遊べる |
| `ready` | 未実装 | モデルはできているが、ゲーム本編にまだ入っていない |
| `work` | 制作中 | 形や動きを作っている、または直している |

## 機体を足す・直す
1. `docs/machines.json` に項目を足す。`id` は変えない。`name` は制作チャットの名前、`game_name` はゲーム内の名前。
2. 本編の複製（読み込み済みのもの）の中で3Dデータを書き出す。
   - プレイヤー機体：`godot --headless --path 複製 -s res://machine_registry/bake_player.gd -- 出力先 ID`（部位と動きは本編のリグに装備させて記録）
   - ボス・NPC・本編に未登録のモデル：`models.json` に出典・正面の向き・動きの日本語名を書き、`bake_boss.gd -- models.json 出力先 ID [手元モデルのフォルダ]`
     - `models.json` は絶対パスで渡す（Godotは `--path` の場所を基準に読むため、相対パスでは止まる）。ボスの動きは毎秒60コマで記録する。
     - 動作に付く移動は、GLBの各動作の `extras.travel`（`[[秒, 左, 上, 前, 左回り(度)], …]`）から自動で入る。カイトは `bank`（動作データの場所）から読む。どちらにもない時だけ `travel` に表を、1周で進む量は `round` に `[左, 上, 前, 左回り]` を書く。
     - ビューワーでは機体が画面の中央に残り、床が後ろへ流れる。左下の停止とつまみで、どのコマでも見られる。
3. `build_pack.py 複製 出力先/ID 作業場所 godot パック置き場/ID.pck`。結果の1行は `パック置き場/ID.json` に保存する。
4. 画像を `docs/machines/ID.webp`、部位は `ID-head.webp` などに置く。`build_pack.py` の作業場所を `godot --path 作業場所 --rendering-driver opengl3 -- 出力%d.png 960 1200 0@0@30 part_head@30` で起動すると、同じ描画で撮れる（番号は3から）。
5. `build_site.py パック置き場 [ID ...]`、続けて `build_portal.py`。公開済みのパックは上書きせず `ID-r2.pck` になる。
6. モーションスタジオに出す `model.glb` を作り、`sera-motion/machines/<id>/` に置く。設定と顔写真は同リポジトリの `CLAUDE.md`。
   - 本編に元のGLBがあるもの：`make_studio_glb.py game 元.glb model.glb [動作名,...]`（関節でない部品の名前だけを消す。形と動きは同じ）
   - プレイヤー機体：複製の中で `studio_player.gd -- 出力先 ID`、続けて `make_studio_glb.py data 出力先/ID model.glb Waist`（ひじ・膝・腹の中間関節を親にして、1か所ずつ動かせる形に直す）
   - クアッド：配信版の `quad_gate/QUAD.glb` から、上と同じ `make_studio_glb.py game`
   - 訓練用ターゲット：`studio_model.gd -- 出力先 TARGET`、続けて同じく `data`
   - 設定の `kind`（`player`・`boss`・`npc`）で一覧のタブが決まる。`travel` は、ゲームがその動作に付けている移動。動作の中身はその場の動きなので、これがないとスタジオで進まない。本編v642からのボスは、GLBの `extras.travel` に同じ値が入っているので、それを設定へ写す（スタジオの `tools/boss_kit`）。GLBに入っていない機体だけ、複製の中で `record_travel.gd -- 出力先`（本編の技表を動かして記録）、続けてスタジオのフォルダで `travel_config.py 出力先/travel_raw.json` を使い、両方の表に足す。本編に移動の数値がない動作には書かない。
   - 機体を足したら、スタジオの `app/make_web.py` を実行する（タブ分けの表が画面の中に入っているため）。
   - 台帳の `studio` に `{"machine": "<id>"}` を書く。「パーツ組み換え」だけの登録（`{"parts": true}`）は登録済みに数えない。
7. `check_registry.py 本編 モーションスタジオ` で3か所の登録漏れを調べる。ユーザーの指示で外した機体（2026-12-24：旧R07 Fit、流線型）は戻さない。旧R07 Fitは本編v621で重装ホワイト（同じ `R07`）に替わり、新しい形を登録した。ゲームに残したまま外す機体は `check_registry.py` の `TAKEN_OFF` に書く。

## 武装を足す・直す
1. 本編の main に登録し、Android向けに配信する。
2. `docs/machines.json` の `weapons` に項目を足す。`id` は型式（`WR08` など）、`kind` は右手が `weapon_r`、左手が `weapon_l`、`release` は配信した更新番号。
3. 本編の複製の中で `godot --headless --path 複製 -s res://machine_registry/bake_weapon.gd -- 出力先 WR08`。標準機のセラホワイトに持たせ、単体・装備・攻撃（盾はガードと盾殴り、両手のクローは攻撃とガードと体当たり）を本編のリグから記録する。単体の向きが逆さや斜めになる時は `LEAN` に角度を足す。
4. `build_pack.py`、`build_site.py`、`build_portal.py` は機体と同じ。画像は本編の装備アイコンを余白だけ切り、`docs/machines/WR08.webp` に置く。
5. モーションスタジオは `parts_src/icons.py`、`parts_src/build.sh`、`parts/parts.json` の `v`（同リポジトリの `CLAUDE.md`「武装の登録の義務」）。
6. `check_registry.py 本編 モーションスタジオ` で漏れがないことを確かめ、公開ページで開く。

## 本編から消した装備
本編の `sera_prototype_catalog.gd` の `RETIRED_BLUEPRINTS` に入った型式は、ポータルとモーションスタジオにも残さない。2026-12-24のユーザー指示で、標準ブレード（WR01）、重装ブレード（WR02）、標準シールド（WL01）、強化シールド（WL02）、鳥脚（L03）、重装D脚部（L04）を外した。頼まれない限り戻さない。台帳・3Dデータ・画像を消し、`build_portal.py` と旧「組み換え」画面の `GONE` に型式を書く。残りは `check_registry.py` が見つける。

公開ページなので、原画・設計図・編集原本・個人情報は置かない。
