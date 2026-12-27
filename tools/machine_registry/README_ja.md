# 機体と武装の登録（ポータルサイト）

`docs/machines.json` が全機体（プレイヤー・ボス・NPC）の台帳。一覧ページの機体欄と、共通ビューワーの「登録情報」はここから作る。カードを手で書き換えない。

## 状態
| 値 | 表示 | 意味 |
| --- | --- | --- |
| `done` | 実装済み | 配信しているゲームで遊べる |
| `ready` | 未実装 | モデルはできているが、ゲーム本編にまだ入っていない |
| `work` | 制作中 | 形や動きを作っている、または直している |

## 機体を足す・直す
1. `docs/machines.json` に項目を足す。`id` は変えない。`name`（一覧の名前）と `game_name`（ゲーム内の名前）は同じにする。名前の正本は本編の `docs/MACHINE_NAMES_ja.md`（2026-12-27 ユーザー決定。前の名前との対応表あり）。前の名前は `search` に残し、検索で見つかるようにする。
2. 本編の複製（読み込み済みのもの）の中で3Dデータを書き出す。プレイヤー機体と武装は、複製の `assets/sera_part_tuning_data.gd` を先にモーションスタジオの最新（`parts_src/src/assets/`）に替える。
   - プレイヤー機体：`godot --headless --path 複製 -s res://machine_registry/bake_player.gd -- 出力先 ID`（部位と動きは本編のリグに装備させて記録）。拳兎機（`RBD`）の「格闘腕」は武器と盾を持たず、斬撃の代わりに拳撃1〜3を記録する。双剣機（`TWN`）の「ツインブレード腕」も同じで、名前は双剣1〜3（`bake_player.gd` の `BLADES`）。同じ種類の腕を足した時は `tuning_stamp.py` の `FISTS` に書く。ボイラー（`KAM`）・ウインチ（`MAK`）・サーベル（`BLD`）の特殊武器腕は、腕ごとの専用の3段（大槌・吊り鉤・長刃の1〜3）を、着地まで記録する。サーベルは「腕の長刃」で記録し、持ち替えた武器の動きは載せない。同じ種類の腕を足した時は、`bake_player.gd` の `OWN` と `tuning_stamp.py` の `ARM_COMBOS` に書く
   - ボス・NPC・本編に未登録のモデル：`models.json` に出典・正面の向き・動きの日本語名を書き、`bake_boss.gd -- models.json 出力先 ID [手元モデルのフォルダ]`
     - `models.json` は絶対パスで渡す（Godotは `--path` の場所を基準に読むため、相対パスでは止まる）。ボスの動きは毎秒60コマで記録する。
     - 動作に付く移動は、GLBの各動作の `extras.travel`（`[[秒, 左, 上, 前, 左回り(度)], …]`）から自動で入る。カイトは `bank`（動作データの場所）から読む。どちらにもない時だけ `travel` に表を、1周で進む量は `round` に `[左, 上, 前, 左回り]` を書く。
     - ビューワーでは機体が画面の中央に残り、床が後ろへ流れる。左下の停止とつまみで、どのコマでも見られる。
3. `build_pack.py 複製 出力先/ID 作業場所 godot パック置き場/ID.pck`。結果の1行は `パック置き場/ID.json` に保存する。
4. 画像を `docs/machines/ID.webp`、部位は `ID-head.webp` などに置く。`build_pack.py` の作業場所を `godot --path 作業場所 --rendering-driver opengl3 -- 出力%d.png 960 1200 0@0@30 part_head@30` で起動すると、同じ描画で撮れる（番号は3から）。背景は透けないので、作業場所の写しの `sera_part_preview_lighting.gd` で背景を黒と白に替えて2回撮り、差から透明度を出す。
5. `build_site.py パック置き場 [ID ...]`、続けて `build_portal.py`。公開済みのパックは上書きせず `ID-r2.pck` になり、置き換わった古いパックは自動でサイトから外れる（gitの履歴には残る）。最後にサイト全体の大きさが出る。上限は1GB。ビューワーのエンジンは `sera-weapons/r3-native` の1本を使う（`tools/shared_engine.py`）。`index.wasm` を足さない。
6. モーションスタジオに出す `model.glb` を作り、`sera-motion/machines/<id>/` に置く。設定と顔写真は同リポジトリの `CLAUDE.md`。
   - 本編に元のGLBがあるもの：`make_studio_glb.py game 元.glb model.glb [動作名,...]`（関節でない部品の名前だけを消す。形と動きは同じ）
   - プレイヤー機体：複製の中で `studio_player.gd -- 出力先 ID`、続けて `make_studio_glb.py data 出力先/ID model.glb Waist`（ひじ・膝・腹の中間関節を親にして、1か所ずつ動かせる形に直す）
   - クアッド：本編の `quad_gate/QUAD.glb`（灰色）と `QUAD_TYPE2.glb`（タイプ2、緑）から、上と同じ `make_studio_glb.py game`
   - 訓練用ターゲット：`studio_model.gd -- 出力先 TARGET`、続けて同じく `data`
   - 設定の `kind`（`player`・`boss`・`npc`）で一覧のタブが決まる。`travel` は、ゲームがその動作に付けている移動。動作の中身はその場の動きなので、これがないとスタジオで進まない。本編v642からのボスは、GLBの `extras.travel` に同じ値が入っているので、それを設定へ写す（スタジオの `tools/boss_kit`）。GLBに入っていない機体だけ、複製の中で `record_travel.gd -- 出力先`（本編の技表を動かして記録）、続けてスタジオのフォルダで `travel_config.py 出力先/travel_raw.json` を使い、両方の表に足す。本編に移動の数値がない動作には書かない。
   - 機体を足したら、スタジオの `app/make_web.py` を実行する（タブ分けの表が画面の中に入っているため）。
   - 台帳の `studio` に `{"machine": "<id>"}` を書く。「パーツ組み換え」だけの登録（`{"parts": true}`）は登録済みに数えない。
7. `check_registry.py 本編 モーションスタジオ` で3か所の登録漏れを調べる。ユーザーの指示で外した機体（2026-12-24：旧R07 Fit、流線型。2026-12-27：TYPE-S、SERA-GF-01）は戻さない。「教皇シルベスタイン」のカードは、完成版の「パラディン」（`PALADIN`）にまとめた。その「パラディン」の名前を、2026-12-27に「教皇シルベスタイン」へ変えた。旧R07 Fitは本編v621で重装ホワイト（同じ `R07`）に替わり、新しい形を登録した。ゲームに残したまま外す機体は `check_registry.py` の `TAKEN_OFF` に書く。

## 武装を足す・直す
1. 本編の main に登録し、Android向けに配信する。
2. `docs/machines.json` の `weapons` に項目を足す。`id` は型式（`WR08` など）、`kind` は右手が `weapon_r`、左手が `weapon_l`、`release` は配信した更新番号。
3. 本編の複製の中で `godot --headless --path 複製 -s res://machine_registry/bake_weapon.gd -- 出力先 WR08`。標準機のセラホワイトに持たせ、単体・装備・攻撃（盾はガードと盾殴り、両手のクローは攻撃とガードと体当たり）を本編のリグから記録する。単体の向きが逆さや斜めになる時は `LEAN` に角度を足す。ツインブレード・ナックル・ポール（WR45〜WR59）は、選べるコンボセットの技を全部記録する（`bake_weapon.gd` と `tuning_stamp.py` の `COMBOS`。同じ種類の武器を足す時は、型式を足すだけ。新しいコンボの時は両方に技を足す）。長剣（WR61〜WR68）は「ロイヤル」の3段を記録する（ガードと体当たりは無い。「ノーマル」は両手剣と同じ動きなので載せない）。刀（`HandRules.KATANAS`）は鞘と抜いた刀身の両方を記録する。型式を足した時は `tuning_stamp.py` の `KATANAS` にも書く。
4. `build_pack.py`、`build_site.py`、`build_portal.py` は機体と同じ。画像は本編の装備アイコンを余白だけ切り、`docs/machines/WR08.webp` に置く。
5. モーションスタジオは `parts_src/icons.py`、`parts_src/build.sh`、`parts/parts.json` の `v`（同リポジトリの `CLAUDE.md`「武装の登録の義務」）。
6. `check_registry.py 本編 モーションスタジオ` で漏れがないことを確かめ、公開ページで開く。

## モーションスタジオの調整が届いた時（必須。2026-12-26 ユーザー指示）
アプリの「調整を送る」で届いた値は、モーションスタジオの機体一覧（`model.glb`）と、このポータルの共通ビューワーの両方へ反映する。どちらも本編のリグの記録なので、記録し直すまで古い動きのまま残る。
1. `python3 refresh_tuned.py --check モーションスタジオ` で、古い記録を調べる（読むだけ）。
2. `python3 refresh_tuned.py 本編 モーションスタジオ godot 作業場所 [ID ...]`（12機体で約2分半）。本編の複製に最新の調整を入れて記録し、古い動作だけを差し替える。
   - モーションスタジオ：`model.glb` の古い動作と、`config.json` の `travel`（1周で進む距離）。形・関節・ほかの動作・ユーザーが作ったモーションは変えない。持つ武器は `config.json` の `parts` に合わせる（アストラ機は槍と丸盾）。
   - ポータル：その機体と、両手武器の握りなどが変わった武装のパックを次の番号で作り、`machines.json`・`previews.json`・一覧ページを直す。
   - 関節が変わっていて差し替えられない時は止まる。上の「機体を足す・直す」の手順でモデルごと作り直す。
3. 前後の動きを画像で見る（モーションスタジオの `tools/preview.js`、公開ページ）。`check_registry.py` の「要対応」が0件になったら、両方のリポジトリの main に push する。

**動きの計算を直した時**：モーションスタジオの `sera_part_tuning.gd`（補正層）か `patch.py`（ゲーム側の動きの直し）が変わると、値が同じでも動きが変わる。`machines.json` の `tuning_calc` に、記録した時の計算の印を残してあり、違っていれば `--check` と `check_registry.py` が知らせる。`refresh_tuned.py` を ID なしで実行すると、直す前の計算をモーションスタジオの履歴から取り出し、全プレイヤー機体と、調整の入った武装の動きを両方の計算で再生して比べ、変わった動作だけを録り直す（約5分）。計算の直しは、先にモーションスタジオへコミットしなくてよい。

**本編の動きのスクリプトを直した時**（`sera_rig.gd`・`sera_split_joints.gd` など）：補正の計算の印には出ないので、`--check` では分からない。`python3 refresh_tuned.py --since 直す前の本編のコミット 本編 モーションスタジオ godot 作業場所` で、直す前の本編そのものと比べ、変わった動作だけを録り直す（約6分）。本編の変更は先にコミットしておく。

記録には、使った調整の印が付く（モーションスタジオは動作の `extras.tuning`、ポータルは `machines.json` の `pack.tuning`）。印は、その機体のその動きに効く値だけから作る（`tuning_stamp.py`。本編の `sera_part_tuning.gd` の `total()` と同じ決まりなので、本編の決まりを変えたら一緒に直す）。腕の値には左手の盾（`shield`）に付いたものもあり、その盾を構えて記録した動きにだけ数える。印は手で書かない。発進・停止・旋回・ガードなど、一覧に無い動きの調整は、記録し直しの対象にならない。

## 本編から消した装備
本編の `sera_prototype_catalog.gd` の `RETIRED_BLUEPRINTS` に入った型式は、ポータルとモーションスタジオにも残さない。2026-12-24のユーザー指示で、標準ブレード（WR01）、重装ブレード（WR02）、標準シールド（WL01）、強化シールド（WL02）、鳥脚（L03）、重装D脚部（L04）を外した。頼まれない限り戻さない。台帳・3Dデータ・画像を消し、`build_portal.py` と旧「組み換え」画面の `GONE` に型式を書く。残りは `check_registry.py` が見つける。

公開ページなので、原画・設計図・編集原本・個人情報は置かない。
