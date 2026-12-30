#!/usr/bin/env python3
"""Rewrite the machine list of docs/index.html from docs/machines.json. usage: build_portal.py
Machine cards and the part cards of machines that have their own pack are generated here; the older
part cards already in the page are kept. Edit machines.json, then run this. Never edit the cards by hand."""
import html, json, re
from pathlib import Path
docs = Path(__file__).resolve().parents[2]/"docs"; page = docs/"index.html"
data = json.loads((docs/"machines.json").read_text(encoding="utf-8")); machines = data["machines"]; weapons = data["weapons"]; models = data["models"]
STATES = dict(done="実装済み", ready="未実装", work="制作中"); KINDS = dict(player="プレイヤー機体", boss="ボス機体", npc="NPC・標的")
SLOTS = dict(head="頭部", torso="胴部", arms="腕部", legs="脚部", booster="ブースター")
RACKS = dict(head="頭部", torso="胴体", arms="腕部", legs="脚部", booster="ブースター")
esc = lambda s: html.escape(str(s), quote=True); VIEWER = "previews/modeling/machine-viewer/r01/index.html?m="
HANDS = dict(weapon_r="右手", weapon_l="左手 盾"); THINGS = dict(player="機体", boss="ボス", weapon_r="武装 剣", weapon_l="武装 盾", stage="ステージ 舞台 背景", effect="エフェクト 効果")
assert len({m["id"] for m in machines+weapons+models}) == len(machines+weapons+models)
def card(cls, state, search, href, label, image, code, name, badge):
    assert (docs/image).is_file(), image
    tag, link = ("a", f' href="{esc(href)}"') if href else ("div", "")
    mark = f'<span class="state" data-state="{state}">{STATES[state]}</span>' if badge else ""
    tail = '<svg aria-hidden="true"><use href="#open"/></svg>' if href else "<em>画像のみ</em>"
    return (f'<{tag} class="{cls}" data-state="{state}" data-search="{esc(search)}"{link} aria-label="{esc(label)}"><span class="pic">{mark}'
        f'<img alt="" loading="lazy" decoding="async" src="{esc(image)}"></span><span class="meta"><span>{esc(code)}</span>{tail}</span><b>{esc(name)}</b></{tag}>')
# Parts the user had removed from the game, the portal and Motion Studio: bird legs and heavy legs D (2026-12-24),
# the R24-M2 torso, the F1 arms, the BST-S01 booster and the IRIS / GRAVE heads (2026-12-27),
# all of セラワン / S01, whose place was taken by ラピス / LPS (2026-12-28), and all of アリア / ARIA (2026-12-30).
GONE = {"L03", "L04", "T03", "A03", "B03", "H02", "H05", "H14", "T12", "A12", "L13", "B10", "H07", "T05", "A05", "L06", "B04"}
racks = {}
order = lambda m: list(STATES).index(m["state"])
for kind, title in KINDS.items():
    mine = sorted((m for m in machines if m["kind"] == kind), key=order); cards = []
    for m in mine:
        href = VIEWER+m["id"] if m.get("pack") else m.get("href")
        if href and not m.get("pack"): assert (docs/href).is_file(), href
        words = " ".join([m["id"], m["name"], m.get("game_name", ""), m.get("search", ""), *m.get("parts", {}).values(), title, STATES[m["state"]]])
        cards.append(card("card unit", m["state"], words, href, f'{m["name"]} {title} {STATES[m["state"]]}', f'machines/{m["id"]}.webp', m["id"], m["name"], True))
    racks[kind] = (title, cards)
# Weapons and shields: one rack for both hands, in ledger order.
cards = []
for m in weapons:
    assert m["kind"] in HANDS and m.get("pack"), m["id"]
    words = " ".join([m["id"], m["name"], "武装 武器", HANDS[m["kind"]], m.get("search", ""), STATES[m["state"]]])
    cards.append(card("card", m["state"], words, VIEWER+m["id"], f'{m["name"]} 武装 {m["id"]} {STATES[m["state"]]}', f'machines/{m["id"]}.webp', m["id"], m["name"], m["state"] != "done"))
racks["weapon"] = ("武装", cards)
# Models made for one test battle (200 thousand and 1 million triangles a scene): shown together, in the order of machines.json.
# A machine whose entry has "budget" is listed in its own rack and here as well; the second card shows only while this tab is open.
cards = []
for m in sorted([m for m in machines if m.get("budget")]+models, key=lambda m: (m["budget"], list(THINGS).index(m["kind"]))):
    assert m.get("pack"), m["id"]
    words = " ".join([m["id"], m["name"], THINGS[m["kind"]], m["budget"], m.get("search", ""), STATES[m["state"]]])
    one = card("card unit", m["state"], words, VIEWER+m["id"], f'{m["name"]} {m["budget"]} {STATES[m["state"]]}', f'machines/{m["id"]}.webp', m["triangles"]+" 三角形", m["name"], True)
    cards.append(one.replace("<a ", "<a data-twin ", 1) if m in machines else one)
racks["scene"] = ("20万・100万版", cards)
text = page.read_text(encoding="utf-8")
a = text.index('<div id="racks">'); b = text.index('<div id="empty"'); body = text[a:b]
old = {k: re.findall(r'<a class="card".*?</a>', s, re.S) for k, s in re.findall(r'<section class="rack" data-kind="(\w+)">(.*?)</section>', body, re.S)}
for slot, title in RACKS.items():
    made, codes = [], set()
    for m in sorted(machines, key=order):
        if slot not in m.get("parts", {}) or not m.get("pack") or not (docs/f'machines/{m["id"]}-{slot}.webp').is_file(): continue
        code = m["parts"][slot]; codes.add(code); name = f'{m["name"]} {SLOTS[slot]}'
        words = " ".join([code, m["id"], name, m.get("game_name", ""), m.get("search", ""), slot, STATES[m["state"]]])
        made.append(card("card part", m["state"], words, f'{VIEWER}{m["id"]}&part={slot}', f'{name} {code} {STATES[m["state"]]}', f'machines/{m["id"]}-{slot}.webp', code, name, m["state"] != "done"))
    for one in old.get(slot, []):
        code = re.search(r'data-search="(\S+)', one)[1]
        if code in codes or code in GONE: continue
        if "data-state=" not in one: one = one.replace('class="card"', 'class="card" data-state="done"')
        m = next((m for m in machines if m.get("parts", {}).get(slot) == code and m.get("pack")), None)
        if m:   # An older card of a listed machine: keep the picture, take the name from machines.json and open the common viewer.
            name = f'{m["name"]} {SLOTS[slot]}'; words = " ".join([code, m["id"], name, m.get("game_name", ""), m.get("search", ""), slot, STATES[m["state"]]])
            for key, value in (("data-search", words), ("href", f'{VIEWER}{m["id"]}&part={slot}'), ("aria-label", f'{name} {code} {STATES[m["state"]]}')):
                one, n = re.subn(rf' {key}="[^"]*"', lambda _: f' {key}="{esc(value)}"', one, count=1); assert n == 1, (code, key)
            one, n = re.subn(r"<b>[^<]*</b>", lambda _: f"<b>{esc(name)}</b>", one); assert n == 1, code
        made.append(one)
    racks[slot] = (title, made)
old_state = [k for k, (_, c) in racks.items() if not c]; assert not old_state, old_state
new = '<div id="racks">'+"\n".join(f'<section class="rack" data-kind="{k}"><h3 class="mhead">{t}<span>{len(c)}</span></h3><div class="cards">{"".join(c)}</div></section>' for k, (t, c) in racks.items())+"\n</div>\n"
text = text[:a]+new+text[b:]
parts = sum(len(c) for k, (_, c) in racks.items() if k in RACKS)
def swap(pattern, value):
    global text
    text, n = re.subn(pattern, lambda _: value, text, count=1, flags=re.S); assert n == 1, pattern
swap(r"<h2>[^<]*一覧</h2><p>.*?</p>", f"<h2>機体・武装・パーツ一覧</h2><p>全{len(machines)}機体・武装{len(weapons)}点・パーツ{parts}点と、20万・100万版の試作{len(models)}点。タップすると3Dで開きます。</p>")
tab = lambda k, t: f'<button data-kind="{k}" aria-pressed="{"true" if k == "all" else "false"}">{t}</button>'
swap(r'<div id="tabs".*?</div>', '<div id="tabs" aria-label="分類">'+tab("all", "すべて")+"".join(tab(k, t) for k, (t, _) in racks.items())+"</div>")
count = {s: sum(m["state"] == s for m in machines+weapons+models) for s in STATES}
chips = f'<div id="states" role="group" aria-label="状態"><button data-state="all" aria-pressed="true">全状態</button>'+"".join(f'<button data-state="{s}" aria-pressed="false"><i></i>{t} {count[s]}</button>' for s, t in STATES.items())+"</div>"
legend = '<p id="legend">'+"<br>".join(esc(data["states"][s]) for s in STATES)+"</p>"
if '<div id="states"' in text: swap(r'<div id="states".*?</div>\n<p id="legend">.*?</p>', chips+"\n"+legend)
else: swap(r'<p id="status"', chips+"\n"+legend+'\n<p id="status"')
page.write_text(text, encoding="utf-8")
print(len(machines), "machines", len(weapons), "weapons", len(models), "scene models", count, parts, "parts", len(text), "bytes")
