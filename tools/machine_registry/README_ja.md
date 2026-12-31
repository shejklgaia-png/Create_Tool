# 機体と武装の登録（ポータルサイト）

`docs/machines.json` が全機体（プレイヤー・ボス・NPC）の台帳。一覧ページの機体欄と、共通ビューワーの「登録情報」はここから作る。カードを手で書き換えない。

## 状態
| 値 | 表示 | 意味 |
| --- | --- | --- |
| `done` | 実装済み | 配信しているゲームで遊べる |
| `ready` | 未実装 | モデルはできているが、ゲーム本編にまだ入っていない |
| `work` | 制作中 | 形や動きを作っている、または直している |

## 自動歩行とハイモデル（本編 v967）

- 歩行を収録する時は Godot 4.7.2 に `--headless --fixed-fps 60` を指定する。装備一式の速度を本編から取得し、実際に床の上を移動させる。左右の腕の判定には別々のフレームを使う。ビューワーでは、機体を中央に置いたまま、`machine.json` の `travel` に記録した距離だけ床を動かす。モーションスタジオ側も同じ記録を使う。
- セラホワイト、破損セラホワイト、カイトは「表示」から通常モデルとハイモデルを切り替えられる。従来の URL は通常モデルを開く。ハイモデルへの直通は `?m=WHT&detail=high` のように指定する。型式と部位は通常版と共通。
- `WHT` と `D02` のハイモデルは `bake_player.gd` の代わりに `record_hi.gd` を使い、別の出力先へ記録する。通常版と同じ ID のまま、パックと記録のファイル名だけを `WHT_HI.pck`・`WHT_HI.json` などにする。`refresh_tuned.py` は両方を作り直す。
- カイトのハイモデルは `bake_boss.gd` に `KITE_HI` を渡す。カイトの動作はどちらも本編の動作集から取り、翼と脚を失った後の動作では部品の表示も変える。ダウンバーストは本編の塗りを使い、巨大送風機の羽根を含む関節ごとに面を分けて動かす。
- この3機の台帳では `high.pack` がハイモデルの配信記録。更新時には `build_site.py` に通常版とハイモデルの両方のファイル名（拡張子を除く）を渡す。

## 機体を足す・直す
1. `docs/machines.json` に項目を足す。`id` は変えない。`name`（一覧の名前）と `game_name`（ゲーム内の名前）は同じにする。名前の正本は本編の `docs/MACHINE_NAMES_ja.md`（2026-12-27 ユーザー決定。前の名前との対応表あり）。前の名前は `search` に残し、検索で見つかるようにする。
2. 本編の複製（読み込み済みのもの）の中で3Dデータを書き出す。プレイヤー機体と武装は、複製の `assets/sera_part_tuning_data.gd` を先にモーションスタジオの最新（`parts_src/src/assets/`）に替える。
   - プレイヤー機体：`godot --headless --path 複製 -s res://machine_registry/bake_player.gd -- 出力先 ID`（部位と動きは本編のリグに装備させて記録）。拳兎機（`RBD`）の「格闘腕」は武器と盾を持たず、斬撃の代わりに拳撃1〜3を記録する。双剣機（`TWN`）の「ツインブレード腕」も同じで、名前は双剣1〜3（`bake_player.gd` の `BLADES`）。同じ種類の腕を足した時は `tuning_stamp.py` の `FISTS` に書く。ボイラー（`KAM`）・ウインチ（`MAK`）・サーベル（`BLD`）の特殊武器腕は、腕ごとの専用の3段（大槌・吊り鉤・長刃の1〜3）を、着地まで記録する。サーベルは「腕の長刃」で記録し、持ち替えた武器の動きは載せない。サクラバニー（`RAI`）・タルトバニー（`TAR`）・フジバニー（`FUJ`）も同じで、名前は結晶拳・砲拳・花籠手の1〜3。この3機の拳を包む光（本編の `sera_energy_fist.gd`）は、大きさ・回り方・明るさも動きと一緒に記録する（重い一撃ではじける輪は、斬撃の光と同じく記録しない）。同じ種類の腕を足した時は、`bake_player.gd` の `OWN`（段の名前がコンボの名前と違う時は `STAGE` にも）と `tuning_stamp.py` の `ARM_COMBOS` に書く
   - ボス・NPC・本編に未登録のモデル：`models.json` に出典・正面の向き・動きの日本語名を書き、`bake_boss.gd -- models.json 出力先 ID [手元モデルのフォルダ]`
     - `models.json` は絶対パスで渡す（Godotは `--path` の場所を基準に読むため、相対パスでは止まる）。ボスの動きは毎秒60コマで記録する。
     - ビットタランの脚の伸縮（本編v713から）は、本編が戦闘中に付けるので、本編のGLBには入っていない。複製の中で `record_bittaran_telescope.gd -- 記録.json` を動かし、`bittaran_telescope_glb.py 本編のbittaran_r6.glb 記録.json 手元/bittaran_r6_telescope.glb` で表示用のGLBを作ってから、`手元` を「手元モデルのフォルダ」に渡す。モーションスタジオは今の `model.glb` を元に、最後に `_v2` を付けて足す（元の動作を残す）。伸びは相手との距離で変わるので、約9m先に立つ相手への動きを代表にしてある。
     - **ビットタラン 白色工廠（`BITTARAN_WORKS`、本編 v811 から）**は、骨組みと動きがビットタランのまま、形と材質だけが本編の `works_gate` の物。上の `bittaran_r6_telescope.glb` を作った後、複製の中で `dump_works_boss.gd -- 形.json`、続けて `works_boss_glb.py bittaran_r6_telescope.glb 形.json 手元/bittaran_works.glb`。`bake_boss.gd` は `models.json` の `dress` を見て、形と材質（目の絞り、映り込み）を本編の物に替える。本編は軽くするために部品をまとめていて、輪郭線用の形はボス1体で1枚（v813から）、見た目の形も塗りごとに1枚（v816から）。`works_book.gd` が関節ごとの形へ切り分けて戻す。塗りは「目と砲口」と「ほか」の2本。モーションスタジオの `model.glb` は、同じ `bittaran_works.glb` から `make_studio_glb.py game` で作る（スタジオの材質は決まった式なので、絞りと映り込みは出ず、目は3段の塗りになる）。ビットタランの動作を直したら、2つとも作り直す。
     - **ビットタラン 100万版（`BITTARAN_MILLION`、本編 v820 から）**は、骨組みと動きが白色工廠と同じ。`models.json` の `dress` だけが違い、`手元/bittaran_works.glb` をそのまま使う。**100万最適化版（`BITTARAN_SLIM`、本編 v826 から）**も同じ。溝とねじを1枚の絵（`trim_sheet.res`）で描く塗りは、`works_book.gd` の `paint` が、形に絵の座標（UV）があるかを見て選ぶ。
     - **スティングレイ（`STINGRAY`、本編 v815 から）**の目は、本編が戦闘で付ける計算式のライト。`models.json` の `eyes` に本編の道具（`stingray_gate/stingray_eyes.gd`）を書くと、`bake_boss.gd` が同じ目を付ける。モーションスタジオは材質が決まった式なので、`make_studio_glb.py game` の後、目のガラス（`EyeGlass_L`・`EyeGlass_R`）の材質をこはく色の `Lamp` に替える（元の材質のままだと緑に光る）。
     - **トラッキー（`TUSKER`、本編 v840 から）**は、形も輪郭線も1枚にまとめてある。`models.json` の `weld` に本編の `tusker_look.gd` を書くと、`bake_boss.gd` が関節ごとの形に切り分けて戻す。モーションスタジオは `unweld_glb.py 本編のTUSKER.glb 分けた.glb`、続けて `make_studio_glb.py game 分けた.glb model.glb`（塗りは頂点の色、灯りと窓は光る材質になる）。
     - **超巨大重機（`MEGA`）とガーディアン（`MEGA_GUARDIAN`、本編 `mega/`）**は、GLBの動作が無く、本編のスクリプトが部品を毎コマ計算して置く。`bake_mega.gd` が、本編の部品を動かして部品ごとの置き場所を毎秒30コマで写す（絵を描かないと動かないので `xvfb-run … --rendering-driver opengl3`）。重機の、戦いで映らない反対側は本編で面が抜いてあるので、映る側の形で埋める（`_far_side`。2026-12-31）。モーションスタジオには載せない（直しても本編の計算へ戻せないため）。
     - 動作に付く移動は、GLBの各動作の `extras.travel`（`[[秒, 左, 上, 前, 左回り(度)], …]`）から自動で入る。カイトは `bank`（動作データの場所）から読む。どちらにもない時だけ `travel` に表を、1周で進む量は `round` に `[左, 上, 前, 左回り]` を書く。
     - ビューワーでは機体が画面の中央に残り、床が後ろへ流れる。左下の停止とつまみで、どのコマでも見られる。
3. `build_pack.py 複製 出力先/ID 作業場所 godot パック置き場/ID.pck`。結果の1行は `パック置き場/ID.json` に保存する。
4. 画像を `docs/machines/ID.webp`、部位は `ID-head.webp` などに置く。`build_pack.py` の作業場所を `godot --path 作業場所 --rendering-driver opengl3 -- 出力%d.png 960 1200 0@0@30 part_head@30` で起動すると、同じ描画で撮れる（番号は3から）。背景は透けないので、背景を黒と白に替えて2回撮り、差から透明度を出す。これは `card_image.py 作業場所 godot docs/machines/ID.webp 0@0@30` が1回で行う（背景ごと残す舞台は、最後に `keep`）。
5. `build_site.py パック置き場 [ID ...]`、続けて `build_portal.py`。公開済みのパックは上書きせず `ID-r2.pck` になり、置き換わった古いパックは自動でサイトから外れる（gitの履歴には残る）。最後にサイト全体の大きさが出る。上限は1GB。ビューワーのエンジンは `sera-weapons/r3-native` の1本を使う（`tools/shared_engine.py`）。`index.wasm` を足さない。
6. モーションスタジオに出す `model.glb` を作り、`sera-motion/machines/<id>/` に置く。設定と顔写真は同リポジトリの `CLAUDE.md`。
   - 本編に元のGLBがあるもの：`make_studio_glb.py game 元.glb model.glb [動作名,...]`（関節でない部品の名前だけを消す。形と動きは同じ）
   - プレイヤー機体：複製の中で `studio_player.gd -- 出力先 ID`、続けて `make_studio_glb.py data 出力先/ID model.glb Waist`（ひじ・膝・腹の中間関節を親にして、1か所ずつ動かせる形に直す）
   - プレイヤー機体の形だけが変わった時（動作や関節は同じ）：変更前と変更後の本編の複製で `studio_player.gd` をそれぞれ動かし、`reshape_studio.py 前/ID 後/ID 今のmodel.glb 新しいmodel.glb`。たまっている動作はそのまま残り、部品の形と、頭・首・背部・剣の位置だけが変わる（本編v755のセラホワイト、ミリタリー、アリア、D02で使った）
   - プレイヤー機体の部品の分け方（メッシュの数や、分割した装甲の数）まで変わった時：新しい本編の複製で `studio_player.gd` を動かし、`make_studio_glb.py data 出力先/ID 新.glb Waist`、続けて `renew_studio.py 新.glb 今のmodel.glb 出力.glb`。形とゲームの10動作は新しい物になり、ユーザーが作った動作は、持っている武器ごと、そのまま移る。攻撃は入っていないので、置き換えた後に `studio_attacks.gd` で全部の組を録り直して `studio_attacks.py add` で入れる（並び順も前に戻る）。関節の名前か並びが変わった時は止まる（本編v796のセラホワイト、v799の破損シタホワイト外装で使った）
   - **剣（`AMB`）か盾（`AMB`）の形が変わった時**：ほとんどの機体が同じ物を持つので、モーションスタジオの `model.glb` の中の剣と盾も替える。新しい形の本編の複製で `studio_player.gd -- raw WHT AMB,AMB` を動かし、`swap_held.py raw/WHT モーションスタジオ`。替えるのは形だけで、動作、関節、ほかの部品は変えない。`refresh_tuned.py` と `studio_attacks.py` は動きしか入れ直さないので、録り直しても盾は古いまま残る。`--check` を付けると、まだ古い機体を並べる。約37機を書き換える（1機12MB前後）ので、ほかの録り直しがある時は、同じコミットにまとめる。機体と武装のパックは、録り直せば新しい形になる
   - **1つか2つの部位の形だけが変わった時**（動作と関節は同じ）：新しい本編の複製で `studio_player.gd` → `make_studio_glb.py data` で作ったGLBから、`swap_joint.py 新.glb 今のmodel.glb 新しいmodel.glb Head` で、その関節に付く部品だけを移す。部品の数や材質が増えても取り違えない（本編v776の百舌機の頭で使った）
   - クアッド：本編の `quad_gate/QUAD.glb`（灰色）と `QUAD_TYPE2.glb`（タイプ2、緑）から、上と同じ `make_studio_glb.py game`
   - 訓練用ターゲット：`studio_model.gd -- 出力先 TARGET`、続けて同じく `data`
   - 設定の `kind`（`player`・`boss`・`npc`）で一覧のタブが決まる。`travel` は、ゲームがその動作に付けている移動。動作の中身はその場の動きなので、これがないとスタジオで進まない。本編v642からのボスは、GLBの `extras.travel` に同じ値が入っているので、それを設定へ写す（スタジオの `tools/boss_kit`）。GLBに入っていない機体だけ、複製の中で `record_travel.gd -- 出力先`（本編の技表を動かして記録）、続けてスタジオのフォルダで `travel_config.py 出力先/travel_raw.json` を使い、両方の表に足す。本編に移動の数値がない動作には書かない。
   - 機体を足したら、スタジオの `app/make_web.py` を実行する（タブ分けの表が画面の中に入っているため）。
   - 台帳の `studio` に `{"machine": "<id>"}` を書く。「パーツ組み換え」だけの登録（`{"parts": true}`）は登録済みに数えない。
7. `check_registry.py 本編 モーションスタジオ` で3か所の登録漏れを調べる。ユーザーの指示で外した機体（2026-12-24：旧R07 Fit、流線型。2026-12-27：TYPE-S、SERA-GF-01。2026-12-30：ボスのサテライト `BOSSH`、ツインエッジ `BOSSB`、ツインキャノン `BOSSG`、ブロワー `BOSSI`）は戻さない。「教皇シルベスタイン」のカードは、完成版の「パラディン」（`PALADIN`）にまとめた。その「パラディン」の名前を、2026-12-27に「教皇シルベスタイン」へ変えた。旧R07 Fitは本編v621で重装ホワイト（同じ `R07`）に替わり、新しい形を登録した。ゲームに残したまま外す機体は `check_registry.py` の `TAKEN_OFF` に書く。

## 武装を足す・直す
1. 本編の main に登録し、Android向けに配信する。
2. `docs/machines.json` の `weapons` に項目を足す。`id` は型式（`WR08` など）、`kind` は右手が `weapon_r`、左手が `weapon_l`、`release` は配信した更新番号。
3. 本編の複製の中で `godot --headless --path 複製 -s res://machine_registry/bake_weapon.gd -- 出力先 WR08`。標準機のセラホワイトに持たせ、単体・装備・攻撃（盾はガードと盾殴り、両手のクローは攻撃とガードと体当たり）を本編のリグから記録する。単体の向きが逆さや斜めになる時は `LEAN` に角度を足す。ツインブレード・ナックル・ポール（WR45〜WR59）は、選べるコンボセットの技を全部記録する（`bake_weapon.gd` と `tuning_stamp.py` の `COMBOS`。同じ種類の武器を足す時は、型式を足すだけ。新しいコンボの時は両方に技を足す）。パイルバンカー（WR75〜WR80）はコンボ「ブリーチ」の1段で、体の動きは武器ごとに違う（`BREACH_1`・`SPIKE_1`・`TRIPLE_1`）。杭や装甲の動きも記録に入る。型式を足す時は、`tuning_stamp.py` の `PILES` に体の動きを書く。長剣（WR61〜WR68）は「ロイヤル」の3段を記録する（ガードと体当たりは無い。「ノーマル」は両手剣と同じ動きなので載せない）。両手剣・両手斧（WR05・WR15・WR41〜WR43）と長剣は、コンボセット「フロウ」（本編v754、動きはv756で作り直し）の5つの技も記録する。どの技も袈裟斬りから続くので、袈裟斬りから通しで1つの動きにする（`bake_weapon.gd` と `tuning_stamp.py` の `FLOWS`）。フロウの動きを作り直したら、この13件を記録し直す。刀（`HandRules.KATANAS`）は鞘と抜いた刀身の両方を記録する。型式を足した時は `tuning_stamp.py` の `KATANAS` にも書く。 槍（WR28、WR71〜WR74）を足した時は、`bake_weapon.gd` と `tuning_stamp.py` の `LANCES` に書く。 刀（`K`・`KTA`・`KTB`）は、斬撃に続く納刀が終わるまでを、1つの動きとして記録する（本編v725から）。
4. `build_pack.py`、`build_site.py`、`build_portal.py` は機体と同じ。画像は本編の装備アイコンを余白だけ切り、`docs/machines/WR08.webp` に置く。
5. モーションスタジオは `parts_src/icons.py`、`parts_src/build.sh`、`parts/parts.json` の `v`（同リポジトリの `CLAUDE.md`「武装の登録の義務」）。
6. `check_registry.py 本編 モーションスタジオ` で漏れがないことを確かめ、公開ページで開く。

## 1つの戦いだけで使う試作を足す・直す（20万・100万版。2026-12-30 ユーザー指示）
装備のカタログにない機体・武器と、舞台・エフェクトは、`docs/machines.json` の `models` に書く。一覧では「20万・100万版」の棚に並ぶ。

- 項目：`kind` は `player`・`weapon_r`・`weapon_l`・`stage`・`effect`。`budget`（20万版、100万版、100万最適化版）、`triangles`（表示する三角形数）、`release`、`source`（記録の元にした本編のファイルと、そのSHA-256）。ボスは `machines` に書き、`budget` と `triangles` を付けると、この棚にも並ぶ（「すべて」では二重に出ない）。
- 書き出し。どれも本編の複製（読み込み済み）の中で動かす。その後の `build_pack.py`、`card_image.py`、`build_site.py`、`build_portal.py` は機体と同じ。
  - 自機：`bake_works_player.gd -- 出力先 WHT_WORKS`（100万版は `WHT_MILLION`、100万最適化版は `WHT_SLIM`。ほかの部品も、最適化版は末尾が `_SLIM`）。セラホワイトのリグの部品を `works_gate/models/` の形に着せ替え（`works_dress.gd`）、ふだんのプレイヤー機体と同じ動作を記録する。腿に押されて跳ねる腰板も動く。
  - 剣と盾：`bake_works_weapon.gd -- 出力先 SWORD_WORKS`（`SWORD_MILLION`・`SHIELD_WORKS`・`SHIELD_MILLION`）。1つずつ動かす。
  - 舞台とエフェクト：`bake_works_scene.gd -- 出力先 STAGE_WORKS,FX_WORKS`（`STAGE_MILLION,FX_MILLION`）。絵を描かないと動かないので、`xvfb-run … --rendering-driver opengl3 --fixed-fps 60` で動かす。舞台は「見る場所」を切り替える（中から見回す、設備の近く、床、全体）。舞台の中の動く台車と腕は、ゲームと同じ塗りの計算で動く。エフェクトは、本編の台本を動かして、出た部品の置き場所と塗りの値を毎秒60コマで写し取る。回してから1方向だけ長くした物（光線）は、位置・回転・大きさに分けると向きが壊れるので、置き場所のまま記録する。`FX_SLIM` だけは、透ける刃の斬撃も入る（毎コマ作り直す細かい粒は載せない）。
- 本編の `works_gate` を直すと、`check_registry.py` が「記録した時と違う」と知らせる。書き出しからやり直し、`source` を新しいSHA-256にする。
- `refresh_tuned.py` は `models` を見ない。動きは、書き出した時のもの。

## モーションスタジオの調整が届いた時（必須。2026-12-26 ユーザー指示）
アプリの「調整を送る」で届いた値は、モーションスタジオの機体一覧（`model.glb`）と、このポータルの共通ビューワーの両方へ反映する。どちらも本編のリグの記録なので、記録し直すまで古い動きのまま残る。
1. `python3 refresh_tuned.py --check モーションスタジオ` で、古い記録を調べる（読むだけ）。
2. `python3 refresh_tuned.py 本編 モーションスタジオ godot 作業場所 [ID ...]`（12機体で約2分半）。本編の複製に最新の調整を入れて記録し、古い動作だけを差し替える。
   - モーションスタジオ：`model.glb` の古い動作と、`config.json` の `travel`（1周で進む距離）。形・関節・ほかの動作・ユーザーが作ったモーションは変えない。持つ武器は `config.json` の `parts` に合わせる（アストラ機は槍と丸盾）。
   - ポータル：その機体と、両手武器の握りなどが変わった武装のパックを次の番号で作り、`machines.json`・`previews.json`・一覧ページを直す。
   - 関節が変わっていて差し替えられない時は止まる。上の「機体を足す・直す」の手順でモデルごと作り直す。
3. 前後の動きを画像で見る（モーションスタジオの `tools/preview.js`、公開ページ）。`check_registry.py` の「要対応」が0件になったら、両方のリポジトリの main に push する。

**攻撃（モーションスタジオのプレイヤー機体）**：全機体に、ゲームの全部の攻撃を `studio_attacks.py` で入れてある（2026-12-27 ユーザー指示）。`refresh_tuned.py` はここを録り直さないので、`--check` に「攻撃の記録が古い」と出たら次を行う。機体を足した時、モデルを作り直した時、ゲームに攻撃が増えた時も同じ。
1. 本編の複製に、`refresh_tuned.py` の `prepare` と同じ形で、モーションスタジオの値と `patch.py` とこのフォルダの `*.gd` を入れて import する。
2. `python3 studio_attacks.py ask モーションスタジオ 作業場所`。
3. `KITS=GREAT godot --headless --path 複製 -s res://machine_registry/studio_attacks.gd -- 作業場所 ID`。`KITS` は武器の組で、省くと全部。1機を4つに分けて同時に動かすと約1分。ログにエラーがなく、`clips.json` の `stray`（記録から漏れた、見えている部品）が空なことを確かめる。
4. `python3 studio_attacks.py add モーションスタジオ 作業場所 [ID ...]`。前に入れた攻撃と武器だけを外して入れ直す。ほかの動作は変わらない。
   - **一部の動きだけが変わった時**は `python3 studio_attacks.py swap モーションスタジオ 作業場所 言葉 [ID ...]`。ゲームの名前がその言葉（正規表現）に合う動きだけを替え、ほかの動作は1つも触らない。記録は `KITS=BODY,GREAT CLIPS=GHEAVY` のように絞る（`BODY` は必ず要る）。全機でも、全部の録り直しの数分の一で済む（本編v772の両手剣ヘヴィで使った）。
   - 両手剣ヘヴィの「溜め」は、最後の段まで溜めた姿で止める（戻る動きは入れない）。腕のない大剣は、浮かせたまま記録する。
   - **被弾**（`HURT`：吹っ飛び、ノックダウン、ノックダウン 3回目。本編v775）も、攻撃と同じ形で入れる。ゲームは後ろへ運びながら足を地面に止めるので、記録でも同じだけ運び、その距離を `config.json` の `travel`（ポータルは `machine.json`）に書く。`swap` だけが `travel` を書く。盾で防げない機体（D02、VSP、BLD）は吹っ飛びだけ。
5. モーションスタジオの `tools/preview.js` の `film` で見る。

攻撃の一覧（名前、組、どの技から続くか）は `studio_attack_table.gd`。ゲームに攻撃が増えたら、ここに足す。

**動きの計算を直した時**：モーションスタジオの `sera_part_tuning.gd`（補正層）か `patch.py`（ゲーム側の動きの直し）が変わると、値が同じでも動きが変わる。`machines.json` の `tuning_calc` に、記録した時の計算の印を残してあり、違っていれば `--check` と `check_registry.py` が知らせる。`refresh_tuned.py` を ID なしで実行すると、直す前の計算をモーションスタジオの履歴から取り出し、全プレイヤー機体と、調整の入った武装の動きを両方の計算で再生して比べ、変わった動作だけを録り直す（約5分）。計算の直しは、先にモーションスタジオへコミットしなくてよい。

**本編の動きのスクリプトを直した時**（`sera_rig.gd`・`sera_split_joints.gd` など）：補正の計算の印には出ないので、`--check` では分からない。`python3 refresh_tuned.py --since 直す前の本編のコミット 本編 モーションスタジオ godot 作業場所` で、直す前の本編そのものと、全プレイヤー機体と全武装の動きを比べ、変わった動作だけを録り直す（約15分）。本編の変更は先にコミットしておく。

記録には、使った調整の印が付く（モーションスタジオは動作の `extras.tuning`、ポータルは `machines.json` の `pack.tuning`）。印は、その機体のその動きに効く値だけから作る（`tuning_stamp.py`。本編の `sera_part_tuning.gd` の `total()` と同じ決まりなので、本編の決まりを変えたら一緒に直す）。腕の値には左手の盾（`shield`）に付いたものもあり、その盾を構えて記録した動きにだけ数える。印は手で書かない。発進・停止・旋回・ガードなど、一覧に無い動きの調整は、記録し直しの対象にならない。

## 本編から消した装備
本編の `sera_prototype_catalog.gd` の `RETIRED_BLUEPRINTS` に入った型式は、ポータルとモーションスタジオにも残さない。2026-12-24のユーザー指示で、標準ブレード（WR01）、重装ブレード（WR02）、標準シールド（WL01）、強化シールド（WL02）、鳥脚（L03）、重装D脚部（L04）を外した。2026-12-27のユーザー指示で、R24-M2の胴（T03）、F1の腕（A03）、BST-S01のブースター（B03）、アイリスの頭（H02）、グレイブの頭（H05）も外した。2026-12-28のユーザー指示で、セラワン（S01。H14／T12／A12／L13／B10）を全身ごと外し、役をラピス（LPS）に替えた。2026-12-30のユーザー指示で、アリア（ARIA。H07／T05／A05／L06／B04）を全身ごと外した。頼まれない限り戻さない。台帳・3Dデータ・画像を消し、`build_portal.py` と旧「組み換え」画面の `GONE` に型式を書く。残りは `check_registry.py` が見つける。

公開ページなので、原画・設計図・編集原本・個人情報は置かない。
