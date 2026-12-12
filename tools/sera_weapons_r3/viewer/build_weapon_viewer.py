#!/usr/bin/env python3
"""Stage the canonical Godot renderer and add only weapon-specific controls."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import shutil
import struct
import subprocess
import sys

HERE = Path(__file__).resolve().parent

def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()

def set_canvas_resize_policy(html):
    """Let the controls size the buffer to their CSS canvas, not the window."""
    matches = list(re.finditer(r'(?m)^const GODOT_CONFIG = (\{[^\n]+\});[ \t]*$', html))
    if len(matches) != 1:
        raise ValueError('Expected exactly one JSON GODOT_CONFIG in the official export')
    match = matches[0]
    config = json.loads(match.group(1))
    if config.get('canvasResizePolicy') not in (0, 1, 2):
        raise ValueError('Unexpected Godot canvas resize configuration')
    # Official policy 0 observes externally set canvas.width/height and updates
    # the engine framebuffer without replacing the controls' CSS dimensions.
    config['canvasResizePolicy'] = 0
    encoded = json.dumps(config, separators=(',', ':'))
    return html[:match.start(1)] + encoded + html[match.end(1):]

def run_godot(arguments, log_path):
    """Godot can return zero after a script failure; require clean observed output."""
    result = subprocess.run(arguments, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    log_path.parent.mkdir(parents=True, exist_ok=True)
    log_path.write_text(result.stdout, encoding='utf-8')
    sys.stdout.write(result.stdout)
    cleaned = re.sub(r'\x1b\[[0-?]*[ -/]*[@-~]', '', result.stdout)
    errors = re.findall(r'(?m)^\s*(?:ERROR|SCRIPT ERROR|SHADER ERROR):.*$', cleaned)
    if result.returncode != 0 or errors:
        raise RuntimeError('Godot failed validation (exit=%d, error_lines=%d); log: %s' %
                           (result.returncode, len(errors), log_path))
    return {'returncode':result.returncode, 'error_lines':len(errors), 'log_sha256':sha(log_path)}

def triangle_count(path):
    raw = Path(path).read_bytes()
    if raw[:4] != b'glTF':
        raise ValueError('Expected GLB')
    data = json.loads(raw[20:20 + struct.unpack_from('<I', raw, 12)[0]])
    total = 0
    for mesh in data.get('meshes', []):
        for p in mesh['primitives']:
            if p.get('mode', 4) != 4:
                raise ValueError('Expected triangle primitive')
            accessor = p.get('indices', p['attributes']['POSITION'])
            total += data['accessors'][accessor]['count'] // 3
    return total

def main():
    p = argparse.ArgumentParser()
    p.add_argument('--sera', type=Path, required=True)
    p.add_argument('--models', type=Path, required=True, help='JSON mapping Sword_5000 etc to GLB paths')
    p.add_argument('--stage', type=Path, required=True)
    p.add_argument('--site', type=Path, required=True)
    p.add_argument('--godot', required=True)
    p.add_argument('--export', action='store_true')
    a = p.parse_args()
    models = json.loads(a.models.read_text())
    names = {f'{kind}_{budget}' for kind in ('Sword','Shield') for budget in (5000,2500,1000)}
    if set(models) != names:
        raise ValueError('Exactly six weapon variants are required')
    source = Path(models['Sword_5000'])
    canonical = a.sera / 'tools/modeling_studio/native_preview/build.py'
    subprocess.run(['python3',str(canonical),'--glb',str(source),'--stage',str(a.stage),
                    '--site',str(a.site),'--expected-sha256',sha(source)],check=True)
    target = a.stage / 'assets'
    target.mkdir(exist_ok=True)
    catalog = {}
    for name, filename in sorted(models.items()):
        item = Path(filename)
        tris = triangle_count(item)
        if tris > int(name.split('_')[1]):
            raise ValueError('Weapon exceeds the requested budget: ' + name)
        shutil.copy2(item,target/(name+'.glb'))
        catalog[name] = {'sha256':sha(item),'triangles':tris,'quads':tris//2,
                         'source_filename':item.name,
                         'quad_count_basis':'Runtime triangle count / 2; validity requires the separately sealed all-quad flat source inspection'}
    (a.stage/'weapon_catalog.json').write_text(json.dumps(catalog,indent=2)+'\n')
    shutil.copy2(HERE/'weapons_preview.gd',a.stage/'weapons_preview.gd')
    scene = a.stage/'preview.tscn'
    scene.write_text(scene.read_text().replace('res://preview.gd','res://weapons_preview.gd'))
    presets = a.stage/'export_presets.cfg'
    text = presets.read_text()
    if 'exclude_filter=' not in text:
        text = text.replace('export_filter="all_resources"', 'export_filter="all_resources"\nexclude_filter=""')
    presets.write_text(text)
    receipt_path = a.site/'preview_receipt.json'
    receipt = json.loads(receipt_path.read_text())
    receipt.update({'weapon_catalog':catalog,'canonical_builder_sha256':sha(canonical),
                    'weapon_builder_sha256':sha(Path(__file__)),
                    'weapon_controls_sha256':sha(HERE/'weapon_controls.html'),
                    'weapon_extension_sha256':sha(HERE/'weapons_preview.gd'),
                    'customization':'Asset selection, framing and controls only; canonical renderer sources unchanged',
                    'browser_verified':False,'android_parity_verified':False,'https_verified':False})
    for name, expected in receipt['renderer_sources'].items():
        if sha(a.stage/name) != expected:
            raise ValueError('Canonical renderer changed: ' + name)
    receipt['exported'] = False
    receipt_path.write_text(json.dumps(receipt,indent=2)+'\n')
    if a.export:
        log_root = a.stage.parent / (a.stage.name + '-logs')
        imported = run_godot([a.godot,'--headless','--editor','--path',str(a.stage),'--import','--quit'],
                             log_root/'import.log')
        exported = run_godot([a.godot,'--headless','--path',str(a.stage),'--export-release','Model Web',
                             str((a.site/'index.html').resolve())], log_root/'export.log')
        for name in ('index.html', 'index.js', 'index.wasm', 'index.pck'):
            path = a.site/name
            if not path.is_file() or path.stat().st_size == 0:
                raise ValueError('Missing or empty Godot Web output: ' + name)
        html_path = a.site/'index.html'
        html = html_path.read_text()
        marker = '<script src="index.js"></script>'
        if marker not in html:
            raise ValueError('Unexpected Godot export template')
        html = set_canvas_resize_policy(html)
        html = html.replace(marker,(HERE/'weapon_controls.html').read_text()+'\n'+marker,1)
        html = html.replace("'onProgress': function (current, total) {",
                            "'onProgress': function (current, total) {\nwindow.seraBoot.progress(current,total);",1)
        html = html.replace("function displayFailureNotice(err) {",
                            "function displayFailureNotice(err) {\nwindow.seraBoot.fail(String(err));",1)
        html_path.write_text(html.replace('lang="en"','lang="ja"',1))
        receipt['exported'] = True
        receipt['canvas_sizing'] = {'canvas_resize_policy':0,
                                   'buffer_source':'CSS canvas bounding rectangle multiplied by devicePixelRatio on both axes',
                                   'rounding':'floor, matching the official Godot HiDPI resize path',
                                   'browser_verified':False}
        receipt['observed_godot_validation'] = {'import':imported, 'export':exported}
        receipt['engine_version'] = subprocess.check_output([a.godot,'--version'],text=True).strip()
        receipt['web_files'] = {f.name:sha(f) for f in sorted(a.site.iterdir()) if f.is_file() and f.name!='preview_receipt.json'}
    receipt_path.write_text(json.dumps(receipt,indent=2)+'\n')
    print(json.dumps({'stage':str(a.stage),'site':str(a.site),'catalog':catalog,'exported':receipt['exported']}))

if __name__ == '__main__':
    main()
