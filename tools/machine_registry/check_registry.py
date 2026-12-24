#!/usr/bin/env python3
"""Find machines that are missing from the game, the portal or Motion Studio.
usage: check_registry.py GAME_ROOT STUDIO_ROOT
Every machine must be playable in the game, viewable in the portal and editable in Motion Studio
(user rule, 2026-12-24). Exit 1 means something is missing. Reads only."""
import hashlib, json, re, sys
from pathlib import Path
game, studio = map(Path, sys.argv[1:3]); docs = Path(__file__).resolve().parents[2]/"docs"
sha = lambda p: hashlib.sha256(p.read_bytes()).hexdigest()
machines = json.loads((docs/"machines.json").read_text(encoding="utf-8"))["machines"]; by = {m["id"]: m for m in machines}
page = (docs/"index.html").read_text(encoding="utf-8"); bad, late = [], []
# Registered before the rule existed. Remove an ID here once it is in Motion Studio; never add one.
BEFORE_RULE = {"TIN", "PAK", "ORG", "BITTARAN", "GHELI", "TUSKER", "ORBLANCE", "QUAD", "TARGET"}
STUDIO_ONLY = {"sera-lowpoly"}   # an early study of the body, not a machine of the game
# Game -> portal
armor = (game/"scripts/sera_modular_armor.gd").read_text(encoding="utf-8"); neon = (game/"scripts/sera_neon_profile.gd").read_text(encoding="utf-8")
names = dict(re.findall(r'^const (\w+) := "(\w+)"', armor, re.M)); names["NeonArmor.SET"] = re.search(r'const SET :?= "(\w+)"', neon)[1]
table = re.search(r"const REQUIRED := \{(.*?)\n\}", armor, re.S)[1]
for key, slots in re.findall(r'^\s*([\w.]+|"\w+"): \[(.*?)\]', table, re.M):
    one = key.strip('"') if key[0] == '"' else names.get(key, key); need = set(re.findall(r"\w+", slots))
    if one not in by: bad.append(f"ゲームのプレイヤー機体 {one} がポータルにない")
    elif not need <= set(by[one].get("parts", {})): bad.append(f"{one} の部位の型式が足りない")
gates = re.search(r"const BOSS_ENTRIES = \[(.*?)\n\]", (game/"scripts/command_nexus.gd").read_text(encoding="utf-8"), re.S)[1]
for name in re.findall(r'"name": "(.+?)  /', gates):
    if not any(m["kind"] == "boss" and m.get("game_name", "").startswith(name) for m in machines): bad.append(f"ゲームのボス {name} がポータルにない")
# Portal and Motion Studio
folders = {p.name for p in (studio/"machines").iterdir() if p.is_dir()}; used = set()
for m in machines:
    pack = m.get("pack"); where = m.get("studio") or {}
    if pack:
        f = docs/"previews/modeling/machine-viewer/r01/packs"/pack["file"]
        if not f.is_file() or sha(f) != pack["sha256"]: bad.append(f'{m["id"]} の3Dデータが台帳と違う')
    if not (docs/f'machines/{m["id"]}.webp').is_file(): bad.append(f'{m["id"]} の画像がない')
    if f'machines/{m["id"]}.webp"' not in page: bad.append(f'{m["id"]} が一覧ページにない(build_portal.py を実行)')
    if "machine" in where:
        used.add(where["machine"])
        if where["machine"] not in folders: bad.append(f'{m["id"]} のスタジオ登録先 {where["machine"]} がない')
    if m["state"] == "done" and not (pack or m.get("href")): bad.append(f'{m["id"]} は実装済みなのに3Dで見られない')
    if m["state"] == "done" and not where: (late if m["id"] in BEFORE_RULE else bad).append(f'{m["id"]} {m["name"]} がモーションスタジオにない')
bad += [f"スタジオの {x} がポータルにない" for x in sorted(folders-used-STUDIO_ONLY)]
print(len(machines), "機体を確認"); [print("規約より前の未登録:", x) for x in late]; [print("要対応:", x) for x in bad]
sys.exit(bool(bad))
