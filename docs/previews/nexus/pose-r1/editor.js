"use strict";
const $ = id => document.getElementById(id);
const storageKey = "sera.nexus.pose.editor.v1";
const format = "SERA_NEXUS_POSE_V1";
const slotLabels = {
    head: "頭", torso: "胴体", arms: "腕", legs: "腰・脚", booster: "背面",
    weapon_r: "右手", weapon_l: "左手",
};
const groups = [
    ["体幹・頭", [["Waist", "腰"], ["Torso", "腹部"], ["Chest", "胸"], ["Neck", "首"], ["Head", "頭"]]],
    ["右腕", [["Shoulder_R", "右肩"], ["UpperArm_R", "右上腕"], ["Forearm_R", "右肘"], ["Hand_R", "右手首"]]],
    ["左腕", [["Shoulder_L", "左肩"], ["UpperArm_L", "左上腕"], ["Forearm_L", "左肘"], ["Hand_L", "左手首"]]],
    ["右脚", [["Thigh_R", "右股関節"], ["LowerLeg_R", "右膝"], ["Foot_R", "右足首"]]],
    ["左脚", [["Thigh_L", "左股関節"], ["LowerLeg_L", "左膝"], ["Foot_L", "左足首"]]],
];
const allowed = {
    head: ["A", "WHT", "ARIA"], torso: ["A", "WHT", "ARIA"],
    arms: ["A", "WHT", "ARIA"], legs: ["A", "WHT", "ARIA"],
    booster: ["A", "B", "ARIA"], weapon_r: ["A", "B", "AMB"], weapon_l: ["A", "B", "AMB"],
};
const presetNames = {WHT: "セラホワイト", ARIA: "ARIA", A: "標準A"};
const cameraStart = {yaw: 24, pitch: 8, zoom: 1, panX: 0, panY: 0};
const camera = {...cameraStart};
const pointers = new Map();
const history = [];
let state, defaults, options, jointIds, ref, clip;
let viewFrame = 0, poseFrame = 0;
let selected = "Waist";
let ready = false;
let comparing = false;
let bufferedEdit = null;
let projected = null;
let loadTimer;

function command(message) {
    if (ready && typeof window.seraPoseCommand === "function") {
        window.seraPoseCommand(JSON.stringify(message));
    }
}
function inRange(value, min, max) {
    return Math.max(min, Math.min(max, value));
}
function numbers(value) {
    return Array.isArray(value) && value.length === 3 && value.every(Number.isFinite);
}
function axesFor(name) {
    if (name.startsWith("LowerLeg_")) return [true, false, false];
    if (name.startsWith("Thigh_")) return [true, false, true];
    return [true, true, true];
}
function partName(slot, part) {
    if (part === "AMB") return slot === "weapon_r" ? "WR04 ソード" : "WL03 シールド";
    if (part === "A" && slot === "weapon_r") return "標準ブレード";
    if (part === "A" && slot === "weapon_l") return "標準シールド";
    if (part === "B") return "重装B";
    return presetNames[part] || part;
}
function eligible(slot) {
    return allowed[slot].filter(value => (options[slot] || []).includes(value));
}
function makeState(raw) {
    if (!raw || raw.format !== format || raw.base_clip !== clip ||
        typeof raw.equipment !== "object" || !raw.equipment || Array.isArray(raw.equipment) ||
        typeof raw.rotation_offset_deg !== "object" || !raw.rotation_offset_deg ||
        Array.isArray(raw.rotation_offset_deg) || !Number.isFinite(raw.waist_height_offset_mm)) {
        throw new Error("NEXUSポーズのJSONファイルを選んでください。");
    }
    const next = {angles: {}, height: inRange(raw.waist_height_offset_mm, -200, 200), parts: {...defaults}};
    for (const slot of Object.keys(slotLabels)) {
        const part = raw.equipment[slot];
        if (part !== undefined && !eligible(slot).includes(part)) {
            throw new Error(`この版に含まれない装備があります（${slotLabels[slot]}）。`);
        }
        if (part !== undefined) next.parts[slot] = part;
    }
    for (const [name, values] of Object.entries(raw.rotation_offset_deg)) {
        if (!Object.hasOwn(jointIds, name) || !numbers(values)) {
            throw new Error("読み込めない関節データがあります。");
        }
        const axes = axesFor(name);
        next.angles[name] = values.map((v, axis) => axes[axis] ? inRange(v, -120, 120) : 0);
    }
    return next;
}
function packet() {
    const offsets = {}, ids = {};
    for (const [name, values] of Object.entries(state.angles)) {
        if (values.some(value => value !== 0)) {
            offsets[name] = values;
            ids[name] = jointIds[name];
        }
    }
    return {
        format, game_revision: ref.revision, base_clip: clip,
        equipment: state.parts, rotation_order: "ZYX", rotation_space: "joint_local_delta",
        rotation_offset_deg: offsets, joint_uuids: ids, waist_height_offset_mm: state.height,
    };
}
function remember() {
    try {
        localStorage.setItem(storageKey, JSON.stringify(packet()));
        return true;
    } catch (_) {
        return false;
    }
}
function status(text) {
    $("status").textContent = text;
}
function pushHistory(previous) {
    if (JSON.stringify(previous) === JSON.stringify(state)) return;
    history.push(previous);
    if (history.length > 60) history.shift();
    $("undo").disabled = false;
}
function stopComparing() {
    comparing = false;
    $("compare").setAttribute("aria-pressed", "false");
    $("compare").textContent = "元の姿勢と比較";
}
function syncPose() {
    cancelAnimationFrame(poseFrame);
    poseFrame = requestAnimationFrame(() => {
        command({
            type: "state", parts: state.parts, angles: comparing ? {} : state.angles,
            height: comparing ? 0 : state.height, joint: selected,
        });
    });
}
function syncCamera() {
    cancelAnimationFrame(viewFrame);
    viewFrame = requestAnimationFrame(() => command({type: "view", ...camera}));
}
function syncVisual() {
    command({type: "visual", outline: $("outline").checked, shade: $("shade").checked});
    showMarker();
}
function showMarker() {
    const visible = ready && $("mark").checked && projected &&
        projected.x >= 0 && projected.x <= 1 && projected.y >= 0 && projected.y <= 1;
    const dot = $("marker");
    dot.hidden = !visible;
    if (visible) {
        dot.style.left = `${projected.x * 100}%`;
        dot.style.top = `${projected.y * 100}%`;
    }
}
function fields() {
    const values = state.angles[selected] || [0, 0, 0];
    const axes = axesFor(selected);
    for (let i = 0; i < axes.length; i++) {
        const range = $("range" + i), number = $("number" + i);
        range.disabled = number.disabled = !axes[i];
        range.value = number.value = values[i];
        range.closest(".channel").hidden = !axes[i];
    }
    $("height-row").hidden = selected !== "Waist";
    $("height").value = $("height-number").value = state.height;
    $("mirror").disabled = !/_[LR]$/.test(selected);
    $("hint").textContent = selected.startsWith("LowerLeg_") ?
        "膝はヒンジ軸で曲げ伸ばしできます。" : selected.startsWith("Thigh_") ?
        "股関節は前後と左右に振れます。腿の長軸まわりのねじりは補正されます。" :
        "数値は本編の展示姿勢からの変化量です。";
}
function syncFields() {
    fields();
    for (const slot of Object.keys(slotLabels)) $("slot-" + slot).value = state.parts[slot];
    const any = state.parts.head;
    const same = ["head", "torso", "arms", "legs"].every(slot => state.parts[slot] === any);
    $("machine").textContent = same ? presetNames[any] : "混成装備";
    for (const button of document.querySelectorAll("[data-preset]")) {
        button.setAttribute("aria-pressed", String(same && button.dataset.preset === any));
    }
    $("undo").disabled = history.length === 0;
}
function applyChange(callback) {
    const previous = structuredClone(state);
    callback();
    stopComparing();
    pushHistory(previous);
    syncFields();
    syncPose();
    status(remember() ? "この端末に自動保存しました" : "編集済み・JSONで保存できます");
}
function changeAngle(axis, value) {
    stopComparing();
    const values = state.angles[selected] ||= [0, 0, 0];
    values[axis] = inRange(value, -120, 120);
    if ($("mirror").checked && /_[LR]$/.test(selected)) {
        const other = selected.endsWith("_R") ? selected.replace(/_R$/, "_L") : selected.replace(/_L$/, "_R");
        if (Object.hasOwn(jointIds, other)) {
            (state.angles[other] ||= [0, 0, 0])[axis] = values[axis] * (axis === 0 ? 1 : -1);
        }
    }
    $("range" + axis).value = values[axis];
    $("number" + axis).value = values[axis];
    syncPose();
}
function changeHeight(value) {
    stopComparing();
    state.height = inRange(value, -200, 200);
    $("height").value = $("height-number").value = state.height;
    syncPose();
}
function bindInput(range, field, onChange) {
    range.addEventListener("input", () => {
        if (!bufferedEdit) bufferedEdit = structuredClone(state);
        onChange(range.valueAsNumber);
    });
    range.addEventListener("change", () => {
        if (bufferedEdit) pushHistory(bufferedEdit);
        bufferedEdit = null;
        status(remember() ? "この端末に自動保存しました" : "編集済み・JSONで保存できます");
    });
    field.addEventListener("change", () => {
        if (Number.isFinite(field.valueAsNumber)) applyChange(() => onChange(field.valueAsNumber));
        else fields();
    });
}
function buildControls() {
    for (const [label, entries] of groups) {
        const group = document.createElement("optgroup");
        group.label = label;
        for (const [name, caption] of entries) {
            if (!Object.hasOwn(jointIds, name)) continue;
            group.append(new Option(caption, name));
        }
        $("joint").append(group);
    }
    $("joint").value = selected;
    for (const [slot, caption] of Object.entries(slotLabels)) {
        const label = document.createElement("label");
        const select = document.createElement("select");
        select.id = "slot-" + slot;
        for (const value of eligible(slot)) select.append(new Option(partName(slot, value), value));
        select.addEventListener("change", () => applyChange(() => {state.parts[slot] = select.value;}));
        label.append(caption, select);
        $("parts").append(label);
    }
}
function readyEditor(data) {
    if (ready) return;
    clearTimeout(loadTimer);
    // BST-S01 was removed (2026-12-27). The pack still starts with it.
    defaults = {...data.parts, booster: data.parts.booster === "C" ? "ARIA" : data.parts.booster};
    options = data.options;
    jointIds = data.joints;
    clip = data.clip;
    state = {angles: {}, height: 0, parts: {...defaults}};
    let restored = false;
    try {
        const saved = localStorage.getItem(storageKey);
        if (saved) {
            state = makeState(JSON.parse(saved));
            restored = true;
        }
    } catch (_) {}
    buildControls();
    for (const element of document.querySelectorAll("button[disabled],input[disabled],select[disabled]")) {
        element.disabled = false;
    }
    $("load").hidden = true;
    status(restored ? "保存済みのポーズを復元しました" : "本編の展示姿勢");
    ready = true;
    syncFields();
    syncPose();
    syncCamera();
    syncVisual();
}
function showError(message) {
    clearTimeout(loadTimer);
    $("load").hidden = false;
    $("loader").hidden = true;
    $("retry").hidden = false;
    $("load-status").textContent = message;
    status("読み込みエラー");
}
window.addEventListener("message", event => {
    if (event.source !== window || typeof event.data !== "string") return;
    let data;
    try { data = JSON.parse(event.data); } catch (_) { return; }
    if (data?.event === "ready") readyEditor(data);
    else if (data?.event === "error") showError(data.text);
    else if (data?.event === "marker") {
        projected = data;
        showMarker();
    }
});
$("retry").addEventListener("click", () => location.reload());
$("joint").addEventListener("change", event => {
    selected = event.target.value;
    fields();
    syncPose();
});
$("joint-reset").addEventListener("click", () => applyChange(() => {
    delete state.angles[selected];
    if (selected === "Waist") state.height = 0;
}));
$("reset").addEventListener("click", () => applyChange(() => {
    state.angles = {};
    state.height = 0;
}));
$("undo").addEventListener("click", () => {
    if (!history.length) return;
    state = history.pop();
    stopComparing();
    syncFields();
    syncPose();
    remember();
    status("一つ前の編集に戻しました");
});
for (let i = 0; i < 3; i++) {
    bindInput($("range" + i), $("number" + i), value => changeAngle(i, value));
}
bindInput($("height"), $("height-number"), changeHeight);
$("compare").addEventListener("click", () => {
    comparing = !comparing;
    $("compare").setAttribute("aria-pressed", String(comparing));
    $("compare").textContent = comparing ? "編集中の姿勢へ" : "元の姿勢と比較";
    status(comparing ? "本編の展示姿勢を表示中" : "編集中の姿勢");
    syncPose();
});
for (const button of document.querySelectorAll("[data-preset]")) {
    button.addEventListener("click", () => applyChange(() => {
        const value = button.dataset.preset;
        for (const slot of ["head", "torso", "arms", "legs"]) {
            if (eligible(slot).includes(value)) state.parts[slot] = value;
        }
        const booster = {WHT: "C", ARIA: "ARIA", A: "A"}[value];
        if (eligible("booster").includes(booster)) state.parts.booster = booster;
    }));
}
for (const id of ["outline", "shade", "mark"]) $(id).addEventListener("change", syncVisual);
$("export").addEventListener("click", () => {
    const url = URL.createObjectURL(new Blob([JSON.stringify(packet(), null, 2)], {type:"application/json"}));
    const link = document.createElement("a");
    link.href = url;
    link.download = "SERA_NEXUS_pose.json";
    document.body.append(link);
    link.click();
    link.remove();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
    status("ポーズJSONを書き出しました");
});
$("import").addEventListener("click", () => $("file").click());
$("file").addEventListener("change", async event => {
    const file = event.target.files[0];
    event.target.value = "";
    if (!file) return;
    try {
        if (file.size > 1000000) throw new Error("サイズが大きすぎます。ポーズJSONを選んでください。");
        const raw = JSON.parse(await file.text());
        const imported = makeState(raw);
        applyChange(() => {state = imported;});
        status(raw.game_revision === ref.revision ? "ポーズを読み込みました" : "別版のポーズ差分を読み込みました");
    } catch (error) {
        status(error instanceof SyntaxError ? "JSON形式のファイルを選んでください。" : error.message);
    }
});
for (const button of document.querySelectorAll("[data-yaw]")) {
    button.addEventListener("click", () => {
        Object.assign(camera, {yaw: Number(button.dataset.yaw), pitch:Number(button.dataset.pitch), panX:0, panY:0});
        syncCamera();
    });
}
$("frame").addEventListener("click", () => {
    Object.assign(camera, cameraStart);
    command({type: "frame"});
    syncCamera();
});
function zoom(multiplier) {
    camera.zoom = inRange(camera.zoom * multiplier, 0.45, 3.5);
    syncCamera();
}
$("closer").addEventListener("click", () => zoom(1.2));
$("farther").addEventListener("click", () => zoom(1 / 1.2));
const surface = $("canvas");
surface.addEventListener("pointerdown", event => {
    if (!ready || pointers.size >= 2 || event.button > 2) return;
    pointers.set(event.pointerId, {x:event.clientX, y:event.clientY});
    surface.setPointerCapture(event.pointerId);
});
surface.addEventListener("pointermove", event => {
    const before = pointers.get(event.pointerId);
    if (!before) return;
    const after = {x:event.clientX, y:event.clientY};
    const dx = after.x - before.x, dy = after.y - before.y;
    if (pointers.size === 2) {
        const mate = [...pointers].find(([id]) => id !== event.pointerId)[1];
        const start = Math.hypot(before.x - mate.x, before.y - mate.y);
        const end = Math.hypot(after.x - mate.x, after.y - mate.y);
        if (start > 2) camera.zoom = inRange(camera.zoom * end / start, 0.45, 3.5);
        camera.panX -= dx * 0.5 / surface.clientHeight;
        camera.panY += dy * 0.5 / surface.clientHeight;
    } else if (event.shiftKey || event.buttons === 2) {
        camera.panX -= dx / surface.clientHeight;
        camera.panY += dy / surface.clientHeight;
    } else {
        camera.yaw = (camera.yaw + dx * 0.46) % 360;
        camera.pitch = inRange(camera.pitch + dy * 0.38, -82, 82);
    }
    pointers.set(event.pointerId, after);
    syncCamera();
});
for (const name of ["pointerup", "pointercancel", "lostpointercapture"]) {
    surface.addEventListener(name, event => pointers.delete(event.pointerId));
}
surface.addEventListener("wheel", event => {
    if (!ready) return;
    event.preventDefault();
    zoom(Math.exp(-inRange(event.deltaY, -700, 700) * 0.0013));
}, {passive:false});
surface.addEventListener("contextmenu", event => event.preventDefault());
function sizeCanvas() {
    const ratio = Math.min(1.5, window.devicePixelRatio || 1);
    const w = Math.round(surface.clientWidth * ratio);
    const h = Math.round(surface.clientHeight * ratio);
    if (w > 0 && h > 0 && (surface.width !== w || surface.height !== h)) {
        surface.width = w;
        surface.height = h;
        syncCamera();
    }
}
new ResizeObserver(sizeCanvas).observe($("viewport"));
sizeCanvas();
async function start() {
    try {
        const reply = await fetch("source.json");
        if (!reply.ok) throw new Error("ゲームの参照情報を取得できませんでした。");
        ref = await reply.json();
        $("revision").textContent = "#" + ref.revision.slice(0, 7);
        if (typeof Engine !== "function") throw new Error("Godot Webを読み込めませんでした。");
        loadTimer = setTimeout(() => {
            if (!ready) showError("機体の読み込みに時間がかかっています。再読み込みをお試しください。");
        }, 90000);
        const runtime = "../../modeling/sera-weapons/r3-native/index";
        const engine = new Engine({
            canvas: surface, canvasResizePolicy: 0, focusCanvas: false,
            ensureCrossOriginIsolationHeaders: false, executable: runtime,
        });
        const pack = fetch("index.pck.gz").then(response => {
            if (!response.ok || !response.body) throw new Error("機体データを取得できませんでした。");
            const stream = response.body.pipeThrough(new DecompressionStream("gzip"));
            return new Response(stream).arrayBuffer();
        });
        const [bytes] = await Promise.all([pack, engine.init(runtime)]);
        engine.copyToFS("index.pck", bytes);
        $("load-status").textContent = "機体を組み立て中…";
        await engine.start({args: ["--main-pack", "index.pck"]});
    } catch (error) {
        console.error(error);
        showError("3D表示を起動できませんでした。WebGL 2に対応したブラウザで開いてください。");
    }
}
start();
