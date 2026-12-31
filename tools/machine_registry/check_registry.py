#!/usr/bin/env python3
"""Find machines and weapons that are missing from the game, the portal or Motion Studio.
usage: check_registry.py GAME_ROOT STUDIO_ROOT
Every machine must be playable in the game, viewable in the portal and editable in Motion Studio
(user rule, 2026-12-24). The recordings in both machine lists must also carry the latest tuning sent from Motion Studio
(user rule, 2026-12-26). Exit 1 means something is missing or out of date. Reads only."""
import hashlib, json, re, sys
from pathlib import Path
import refresh_tuned, tuning_stamp
game, studio = map(Path, sys.argv[1:3]); docs = Path(__file__).resolve().parents[2]/"docs"
sha = lambda p: hashlib.sha256(p.read_bytes()).hexdigest()
data = json.loads((docs/"machines.json").read_text(encoding="utf-8")); machines = data["machines"]; by = {m["id"]: m for m in machines}
page = (docs/"index.html").read_text(encoding="utf-8"); bad = []
COMPUTED = {"MEGA", "MEGA_GUARDIAN"}   # the game places every part by a calculation each frame: no clips to edit in Motion Studio (portal only, told as a note)
TAKEN_OFF = set()   # rig sets kept in the game but taken off the portal and Motion Studio at the user's request (R07: replaced by 重装ホワイト in v621)
# Game -> portal
armor = (game/"scripts/sera_modular_armor.gd").read_text(encoding="utf-8"); neon = (game/"scripts/sera_neon_profile.gd").read_text(encoding="utf-8")
names = dict(re.findall(r'^const (\w+) := "(\w+)"', armor, re.M)); names["NeonArmor.SET"] = re.search(r'const SET :?= "(\w+)"', neon)[1]
table = re.search(r"const REQUIRED := \{(.*?)\n\}", armor, re.S)[1]
for key, slots in re.findall(r'^\s*([\w.]+|"\w+"): \[(.*?)\]', table, re.M):
    one = key.strip('"') if key[0] == '"' else names.get(key, key); need = set(re.findall(r"\w+", slots))
    if one in TAKEN_OFF:
        if one in by: bad.append(f"外す指示のあった {one} がポータルにある")
    elif one not in by: bad.append(f"ゲームのプレイヤー機体 {one} がポータルにない")
    elif not need <= set(by[one].get("parts", {})): bad.append(f"{one} の部位の型式が足りない")
gates = re.search(r"const BOSS_ENTRIES = \[(.*?)\n\]", (game/"scripts/command_nexus.gd").read_text(encoding="utf-8"), re.S)[1]
for name in re.findall(r'"name": "(.+?)  /', gates):
    if not any(m["kind"] == "boss" and (m.get("game_name", "").startswith(name) or (m.get("high") and name == m.get("game_name", "") + " ハイ版")) for m in machines): bad.append(f"ゲームのボス {name} がポータルにない")
# Portal and Motion Studio
folders = {p.name for p in (studio/"machines").iterdir() if p.is_dir()}; used = set()
for m in machines:
    pack = m.get("pack"); where = m.get("studio") or {}
    if pack:
        f = docs/"previews/modeling/machine-viewer/r01/packs"/pack["file"]
        if not f.is_file() or sha(f) != pack["sha256"]: bad.append(f'{m["id"]} の3Dデータが台帳と違う')
    if "high" in m:
        high = m["high"].get("pack", {})
        f = docs / "previews/modeling/machine-viewer/r01/packs" / high.get("file", "")
        if not f.is_file() or sha(f) != high.get("sha256"):
            bad.append(f'{m["id"]} のハイモデルの3Dデータがないか、台帳と違う')
    if not (docs/f'machines/{m["id"]}.webp').is_file(): bad.append(f'{m["id"]} の画像がない')
    if f'machines/{m["id"]}.webp"' not in page: bad.append(f'{m["id"]} が一覧ページにない(build_portal.py を実行)')
    if "machine" in where:
        used.add(where["machine"])
        if where["machine"] not in folders: bad.append(f'{m["id"]} のスタジオ登録先 {where["machine"]} がない')
    if m["state"] == "done" and not (pack or m.get("href")): bad.append(f'{m["id"]} は実装済みなのに3Dで見られない')
    # The parts screen alone does not count: the user looks for every machine in the studio's own list.
    if m["id"] in COMPUTED and "machine" not in where: print(f'参考: {m["name"]} は、動きを本編のプログラムが毎コマ計算するので、ポータルだけに載せている')
    elif m["state"] == "done" and "machine" not in where: bad.append(f'{m["id"]} {m["name"]} がモーションスタジオのキャラ一覧にない')
# Weapons: game catalog -> delivered -> portal rack -> Motion Studio parts screen (user rule, 2026-12-24)
catalog = (game/"scripts/sera_prototype_catalog.gd").read_text(encoding="utf-8"); weapons = {m["id"]: m for m in data["weapons"]}
icons = json.loads((studio/"parts/icons.json").read_text(encoding="utf-8")); parts = (studio/"parts/parts.pck").read_bytes()
retired = set(re.findall(r'"(\w+)"', re.search(r"^const RETIRED_BLUEPRINTS := \[(.*?)\]", catalog, re.M | re.S)[1]))
# A part retired in the game must not stay on the other two sites.
for x in sorted(retired):
    if x in weapons or f'data-search="{x} ' in page: bad.append(f"ゲームから消えた {x} がポータルに残っている")
    if x in icons: bad.append(f"ゲームから消えた {x} の絵がモーションスタジオに残っている(parts_src/icons.py を実行)")
for x in re.findall(r'"(W[RL]\w+)"', re.search(r"^const ORDER = \[(.*?)\]", catalog, re.M | re.S)[1]):
    if x in retired: continue
    if x not in weapons: bad.append(f"ゲームの武装 {x} がポータルにない")
    model = re.search(rf'"{x}": \{{"name": "[^"]*", "slot": "weapon_[rl]",\s*"rig_set": "\w+", "source_model": "([^"]*)"', catalog)
    if x not in icons: bad.append(f"武装 {x} の絵がモーションスタジオにない(parts_src/icons.py を実行)")
    if model and model[1].endswith(".glb") and (model[1]+".import").encode() not in parts: bad.append(f"武装 {x} がモーションスタジオの機体データにない(parts_src/build.sh を実行)")
for m in weapons.values():
    f = docs/"previews/modeling/machine-viewer/r01/packs"/m["pack"]["file"] if m.get("pack") else None
    if not f or not f.is_file() or sha(f) != m["pack"]["sha256"]: bad.append(f'武装 {m["id"]} の3Dデータがないか、台帳と違う')
    if f'machines/{m["id"]}.webp"' not in page: bad.append(f'武装 {m["id"]} が一覧ページにない(build_portal.py を実行)')
    if m["state"] == "done" and not m.get("release"): bad.append(f'武装 {m["id"]} は実装済みなのに配信の記録がない')
    if m["state"] == "done" and f'"{m["id"]}": {{' not in catalog: bad.append(f'武装 {m["id"]} は実装済みなのにゲームにない')
# Models that exist only inside one test battle (the 200-thousand and 1-million-triangle scenes): not in the parts catalog, so the entry
# itself names the game files its recording was made from. A file that has changed since then means: record the model again.
for m in data["models"]:
    f = docs/"previews/modeling/machine-viewer/r01/packs"/m["pack"]["file"] if m.get("pack") else None
    if not f or not f.is_file() or sha(f) != m["pack"]["sha256"]: bad.append(f'試作 {m["id"]} の3Dデータがないか、台帳と違う')
    if not (docs/f'machines/{m["id"]}.webp').is_file() or f'machines/{m["id"]}.webp"' not in page: bad.append(f'試作 {m["id"]} の画像かカードがない(build_portal.py を実行)')
    for x, was in m["source"].items():
        if not (game/x).is_file(): bad.append(f'試作 {m["id"]} の元の {x} が本編にない')
        elif sha(game/x) != was: bad.append(f'試作 {m["id"]} の元の {x} が、記録した時と違う(bake_works_*.gd で記録し直す)')
made = (studio/"web/motion.html").read_text(encoding="utf-8"); tabs = json.loads(re.search(r"window\.KIND=(\{.*?\})", made)[1])
for x in sorted(folders):
    kind = json.loads((studio/"machines"/x/"config.json").read_text(encoding="utf-8")).get("kind")
    if kind not in ("player", "boss", "npc"): bad.append(f"スタジオの {x} の config.json に kind がない")
    elif tabs.get(x) != kind: bad.append(f"スタジオの {x} が一覧のタブに反映されていない(app/make_web.py を実行)")
    for m in machines:
        if (m.get("studio") or {}).get("machine") == x and m["kind"] != kind: bad.append(f"スタジオの {x} の kind がポータルの {m['kind']} と違う")
bad += [f"スタジオの {x} がポータルにない" for x in sorted(folders-used)]
# Tuning sent from Motion Studio -> both machine lists (user rule, 2026-12-26)
in_studio, in_portal, _ = refresh_tuned.stale(studio)
for where, rows in (("モーションスタジオの機体一覧", in_studio), ("ポータルの機体一覧", in_portal), ("ポータルの武装", refresh_tuned.stale_weapons(studio, game))):
    for x, clips in rows.items(): bad.append(f"{x} の{where}に、送られた調整が入っていない: {' '.join(clips)}(refresh_tuned.py を実行)")
if refresh_tuned.calc_changed(studio): bad.append("動きの計算(sera_part_tuning.gd・patch.py)が、機体一覧を記録した時と違う(refresh_tuned.py を ID なしで実行)")
a, b = tuning_stamp.version(studio/tuning_stamp.DATA), tuning_stamp.version(game/"assets/sera_part_tuning_data.gd")
if a != b: print(f"参考: 調整の版はモーションスタジオ {a}、ゲーム本体 {b}。ゲーム本体へ入れるのは、ユーザーが許した時だけ")
print(len(machines), "機体と", len(weapons), "武装と", len(data["models"]), "点の試作を確認"); [print("要対応:", x) for x in bad]
sys.exit(bool(bad))
