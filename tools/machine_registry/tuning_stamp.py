"""Which tuning from Motion Studio a recorded clip was made with.
The user tunes the moves part by part in Motion Studio (sera_part_tuning_data.gd). The machine lists of Motion Studio and
of the portal play recordings, so a recording goes stale when the values change. Each recording keeps a short stamp of the
values that shaped it; the same rules as total() in the game's sera_part_tuning.gd decide which values those are.
A clip without any value has the stamp "" and never needs a new recording."""
import hashlib, json, re
from pathlib import Path
DATA = "parts_src/src/assets/sera_part_tuning_data.gd"      # in the Motion Studio repository
CODE = "parts_src/src/scripts/sera_part_tuning.gd"
PATCH = "parts_src/patch.py"      # corrections to the game's own scripts that Motion Studio carries
HAMMERS = ("HMA",); TWO_HANDS = ("GS", "AXH", "GSA", "GSB", "GSC", *HAMMERS); LANCES = ("LNC", "LNA", "LNB", "LND", "LNE"); CARRY = ("idle", "run", "boost")
# Values sent for the first lance (LNC) hold for every lance, as in the game
KATANAS = ("K", "KTA", "KTB"); NO_SHIELD = (*TWO_HANDS, *KATANAS); NO_LEFT_HAND = ("D02", "VSP")      # a shield stays chosen here, but is not carried
ARM_COMBOS = {"KAM": ("KMB", "KILN", "大槌"), "MAK": ("MKB", "WINCH", "吊り鉤"), "BLD": ("BDB", "SCYTHE", "長刃"),
    "RAI": ("RAF", "BUD", "結晶拳"), "TAR": ("TAF", "CASK", "砲拳"), "FUJ": ("FUF", "PETAL", "花籠手")}      # arms with a weapon and three strikes of their own: arms -> (weapon, first word of its strikes in the game, name of the strikes). No arm values, no shield
FISTS = {"RBD": "RBF", "TWN": "TWB"}      # arms with a built-in "weapon" (fists, twin blades): nothing is carried, the clips are those of the claws
TWO_HAND_KEYS = {"hold", "grip_x", "grip_y", "grip_z", "blade_pitch", "blade_yaw", "blade_roll", "L_out", "R_out"}
CLAW_KEYS = {a+b for a in ("L_", "R_") for b in ("claw_up", "claw_out", "claw_roll")}
# clip -> the moves seen in it. A strike or a guard ends back in the idle stand.
MOVES = {"wait": ["idle"], "run_front": ["run"], "run_back": ["run"], "run_left": ["run"], "run_right": ["run"], "boost": ["boost"]}
def own(body): return [f"Claw_0_{ARM_COMBOS[body][1]}_{k}" for k in (1, 2, 3)]
def player(body): return [*MOVES, *(own(body) if body in ARM_COMBOS else ("Claw_01", "Claw_02", "Claw_03") if body in FISTS else ("melee1", "Melee2", "Melee3"))]
STUDIO = {"待機-loop": "wait", "前進-loop": "run_front", "後退-loop": "run_back", "左移動-loop": "run_left", "右移動-loop": "run_right", "ブースト-loop": "boost",
    **{f"{word}{k+1}": clip for word in ("斬撃", "突き") for k, clip in enumerate(("melee1", "Melee2", "Melee3"))},
    **{f"{word}{k+1}": clip for word in ("拳撃", "双剣") for k, clip in enumerate(("Claw_01", "Claw_02", "Claw_03"))},
    **{f"{name[2]}{k+1}": clip for body, name in ARM_COMBOS.items() for k, clip in enumerate(own(body))}}

def calc(code, patch):
    """How the values become a pose. The stamps only see the values, so docs/machines.json keeps this next to them ("tuning_calc")."""
    return hashlib.sha256(bytes(code)+b"\0"+bytes(patch)).hexdigest()[:12]
def calc_now(studio): return calc((Path(studio)/CODE).read_bytes(), (Path(studio)/PATCH).read_bytes())
def entries(path): return [json.loads(line) for line in re.findall(r"^\s*(\{.*\}),?\s*$", Path(path).read_text(encoding="utf-8"), re.M)]
def version(path): return int(re.search(r"const VERSION := (\d+)", Path(path).read_text(encoding="utf-8"))[1])
def strike(move): return move in ("melee1", "Melee2", "Melee3") or move.startswith(("Melee_katana", "Heavy_0", "Hammer_0", "Claw_0", "Vespa"))
def claw(item): return bool(re.fullmatch(r"CL[A-J]", item))
# twin blades, knuckles, poles (WR45-WR59) and long swords (WR61-WR68, recorded with their royal set): both arms come from the combo set as they are, without arm values. The clips are those of bake_weapon.gd
COMBOS = {"TB": ["RUSH_1", "RUSH_2", *(f"QUICK_{k}" for k in range(1, 6))], "NK": ["JAB_R", "STRAIGHT_R", "HOOK_R", "UPPER_R"],
    "PL": [*(f"SENBU_{k}" for k in range(1, 4)), *(f"THRUST_{k}" for k in range(1, 5))], "LS": [f"ROYAL_{k}" for k in range(1, 4)]}
# "Flow" (great swords, the two-handed axe and long swords, SERA v754): no arm values either, the stance after it included. The ids of FLOWS in bake_weapon.gd
FLOWS = [f"Claw_0_FLOW_{k}" for k in ("1", "M", "U_K", "SR_K", "SL_K")]; GREAT = ("GS", "AXH", "GSA", "GSB", "GSC")
# pile bunkers (WR75-WR80): one thrust each. The clips are those of CLIP in the game's sera_pile_set.gd
PILES = {"PBA": "BREACH_1", "PBB": "SPIKE_1", "PBC": "SPIKE_1", "PBD": "SPIKE_1", "PBE": "TRIPLE_1", "PBF": "SPIKE_1"}
def combo(item): return item in PILES or bool(re.fullmatch(r"(TB|NK|PL)[A-E]|LS[A-H]", item)) or item in [name[0] for name in ARM_COMBOS.values()]

def total(rows, slot, body, weapon, move, shield="AMB"):
    if slot == "arms" and combo(weapon): return {}
    out = {}; arms = slot == "arms"; both = weapon in TWO_HANDS; fist = weapon in FISTS.values()
    carried = "" if weapon in NO_SHIELD or claw(weapon) or combo(weapon) or fist or body in NO_LEFT_HAND else shield
    for e in rows:
        scope, held = e.get("motion", "*"), e.get("weapon", "*")
        if e["slot"] != slot or e["part"] not in ("*", body) or e.get("torso", "*") not in ("*", body): continue
        if not (scope in (move, "*") or scope == "carry" and move in CARRY or scope == "strike" and strike(move)): continue
        if scope == "*" and arms and both and not (move in CARRY or move.startswith(("Heavy_", "Hammer_"))): continue
        if arms and weapon in LANCES and move not in ("guard", "Bash") and held == "*": continue
        if held not in ("" if arms and fist else "CLAW" if arms and claw(weapon) else "*", weapon, "LNC" if weapon in LANCES else weapon) or e.get("shield", "*") not in ("*", carried): continue
        for k, v in e["v"].items(): out[k] = out.get(k, 0)+v
    if arms: out = {k: v for k, v in out.items() if (k in CLAW_KEYS if claw(weapon) or fist else (k in TWO_HAND_KEYS) == both)}
    return {k: round(float(v), 4) for k, v in sorted(out.items()) if v}

def stamp(rows, body, clip, weapon="AMB", shield="AMB"):
    if clip in ("nexus", "solo"): return ""
    if body in FISTS: weapon = FISTS[body]
    if body in ARM_COMBOS and weapon == "AMB": weapon = ARM_COMBOS[body][0]
    seen = {f"{move} {slot}": t for move in MOVES.get(clip, [clip, "idle"]) for slot in ("head", "torso", "arms", "legs") if not (slot == "arms" and clip in FLOWS) and (t := total(rows, slot, body, weapon, move, shield))}
    return hashlib.sha256(json.dumps(seen, sort_keys=True).encode()).hexdigest()[:12] if seen else ""

def stamps(rows, body, clips, weapon="AMB", shield="AMB"):
    return {c: s for c in clips if (s := stamp(rows, body, c, weapon, shield))}

def weapon_clips(kind, item):
    if kind == "weapon_l": return ["wait", "guard", "Bash"]
    if item in PILES: return ["wait", "Claw_0_"+PILES[item], "guard", "Bash"]
    if combo(item): return ["wait", *("Claw_0_"+c for c in COMBOS[item[:2]]), *(FLOWS if item.startswith("LS") else ("guard", "Bash"))]
    if claw(item): return ["wait", "Claw_01", "Claw_02", "Claw_03", "guard", "Bash"]
    if item in HAMMERS: return ["wait", "Hammer_01", "Hammer_02", "Hammer_03"]
    if item in TWO_HANDS: return ["wait", "Heavy_01", "Heavy_02", "Heavy_03", *(FLOWS if item in GREAT else ())]
    return ["wait", "Melee_katana", "Melee_katana2"] if item in KATANAS else ["wait", "melee1", "Melee2", "Melee3"]
