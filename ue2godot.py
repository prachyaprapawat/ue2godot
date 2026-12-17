#!/usr/bin/env python3
"""ue2godot: export Unreal Engine static meshes to .glb for Godot 4 and check how well each one survived.

  python ue2godot.py --content /Game/MyPack --limit 20
  python ue2godot.py --content /Game/MyPack --to C:/my_godot_game

See README.md. Needs Unreal Engine 5, Godot 4 and Python 3.9+ with numpy and Pillow.
"""
import argparse
import html
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
from urllib.parse import quote

import glb

HERE = os.path.dirname(os.path.abspath(__file__))
TILE = 512
MARGIN = 1.15
# camera directions in Godot space (Y up)
VIEWS = [{'dir': [0, 0, 1], 'up': [0, 1, 0]},
         {'dir': [1, 0.6, 1], 'up': [0, 1, 0]},
         {'dir': [-1, 0.6, -1], 'up': [0, 1, 0]},
         {'dir': [0, 1, 0], 'up': [0, 0, -1]}]
ORDER = ['pass', 'warn', 'fail', 'unchecked', 'unsupported', 'error']
MEANING = {'pass': 'looks the same', 'warn': 'usable, check it yourself', 'fail': 'looks wrong', 'unchecked': 'exported, not compared',
           'unsupported': 'skipped: this kind of material cannot be converted', 'error': 'export failed'}


def slash(p):
    return os.path.abspath(os.path.expanduser(p)).replace('\\', '/')


def stop(msg):
    sys.exit('ue2godot: ' + msg)


# ---------------------------------------------------------------- settings
def positive(text):
    n = int(text)
    if n < 1:
        raise argparse.ArgumentTypeError('must be 1 or more')
    return n


def settings(argv=None):
    ap = argparse.ArgumentParser(description='Unreal static meshes -> .glb for Godot 4, with a visual check of every mesh.')
    ap.add_argument('--content', nargs='+', required=True, help='Unreal content folder(s), for example /Game/MyPack')
    ap.add_argument('--to', metavar='GODOT_PROJECT', help='copy the good meshes into this Godot project (folder ue2godot/)')
    ap.add_argument('--keep', help='which results --to copies (default: pass,warn; with --no-compare: unchecked)')
    ap.add_argument('--overwrite', action='store_true', help='let --to replace files that are already there')
    ap.add_argument('--match', help='only meshes whose path matches this regular expression')
    ap.add_argument('--limit', type=positive, help='convert only N meshes, picked at random (good for a first try)')
    ap.add_argument('--seed', type=int, default=0, help='changes which meshes --limit picks')
    ap.add_argument('--no-compare', action='store_true', help='export only, no pictures and no scores')
    ap.add_argument('--size-opaque', type=positive, default=2048, help='baked texture size for solid materials')
    ap.add_argument('--size-masked', type=positive, default=4096, help='baked texture size for cut-out materials (leaves)')
    ap.add_argument('--keep-ao', action='store_true', help='keep the baked ambient occlusion (it often has black patches)')
    ap.add_argument('--timeout', type=positive, default=120, help='minutes before Unreal or Godot is stopped')
    ap.add_argument('--config', default=os.path.join(HERE, 'config.json'))
    for k in ('unreal-editor', 'uproject', 'godot', 'work-dir'):
        ap.add_argument('--' + k, help='overrides config.json')
    a = ap.parse_args(argv)
    cfg = {}
    if os.path.exists(a.config):
        with open(a.config, encoding='utf-8-sig') as f:
            try:
                cfg = json.load(f)
            except ValueError as e:
                stop('%s is not valid JSON (%s). Write paths with / and not with a single \\.' % (a.config, e))
    base = os.path.dirname(os.path.abspath(a.config))       # relative paths in the config start at the config file
    for k in ('unreal_editor', 'uproject', 'godot', 'work_dir'):
        if not getattr(a, k) and cfg.get(k):
            setattr(a, k, os.path.join(base, os.path.expanduser(cfg[k])))
    a.work_dir = slash(a.work_dir or os.path.join(HERE, 'out'))
    need = ['unreal_editor', 'uproject'] + ([] if a.no_compare else ['godot'])
    for k in need:
        if not getattr(a, k):
            stop('"%s" is not set. Copy config.example.json to config.json and fill it in.' % k)
        setattr(a, k, slash(getattr(a, k)))
        if not os.path.isfile(getattr(a, k)):
            stop('%s not found: %s' % (k, getattr(a, k)))
    for c in a.content:
        if not c.startswith('/'):
            stop('--content must be an Unreal path such as /Game/MyPack, not a folder on disk. '
                 'In Git Bash, set MSYS_NO_PATHCONV=1 first.')
    a.content = [c.rstrip('/') for c in a.content]
    a.keep = {k.strip() for k in (a.keep or ('unchecked' if a.no_compare else 'pass,warn')).split(',') if k.strip()}
    if not a.keep <= {'pass', 'warn', 'fail', 'unchecked'}:
        stop('--keep takes pass, warn, fail, unchecked')
    if a.to:
        a.to = slash(a.to)
        if not os.path.isfile(a.to + '/project.godot'):
            stop('--to must be a Godot project folder (no project.godot in %s)' % a.to)
    return a


# ---------------------------------------------------------------- programs
def no_space_copy(script, work):
    """Unreal cannot take a script path with spaces on its command line."""
    for folder in (work, tempfile.gettempdir().replace('\\', '/')):
        if ' ' not in folder:
            handle, target = tempfile.mkstemp(prefix='ue2godot_', suffix='.py', dir=folder)
            os.close(handle)
            shutil.copyfile(script, target)
            return target.replace('\\', '/')
    stop('set work_dir to a folder without spaces in its path, for example C:/ue2godot-work')


def kill(p):
    if os.name == 'nt':
        subprocess.run(['taskkill', '/T', '/F', '/PID', str(p.pid)], capture_output=True)
    else:
        p.kill()


def run(cmd, log, timeout, env=None, exit_line=None):
    """Run a program with its output in a log file. exit_line: Unreal sometimes hangs after this line, so stop it 60 s later."""
    start, seen = time.time(), None
    with open(log, 'wb') as f:
        p = subprocess.Popen(cmd, stdout=f, stderr=subprocess.STDOUT, env=env)
        try:
            while True:
                try:
                    return p.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    pass
                if time.time() - start > timeout:
                    kill(p)
                    stop('stopped after %d minutes, see %s' % (timeout // 60, log))
                if exit_line and seen is None:
                    with open(log, 'rb') as r:
                        r.seek(max(0, os.path.getsize(log) - 4096))
                        if exit_line in r.read():
                            seen = time.time()
                elif seen and time.time() - seen > 60:
                    kill(p)
                    return 0
        except KeyboardInterrupt:
            kill(p)
            raise


def export(a, out):
    job = {'out': out, 'content': a.content, 'match': a.match, 'limit': a.limit, 'seed': a.seed, 'tile': TILE, 'margin': MARGIN,
           'views': VIEWS, 'compare': not a.no_compare, 'size_opaque': a.size_opaque, 'size_masked': a.size_masked}
    with open(out + '/job.json', 'w', encoding='utf-8') as f:
        json.dump(job, f, indent=1)
    script = no_space_copy(HERE + '/unreal/export_meshes.py', out)
    cmd = [a.unreal_editor, a.uproject, '-ExecutePythonScript=' + script, '-RenderOffscreen', '-ResX=640', '-ResY=480', '-Windowed',
           '-unattended', '-nosplash', '-nosound', '-stdout', '-FullStdOutLogOutput']
    print('Unreal: exporting (the first start can take several minutes) ...', flush=True)
    try:
        run(cmd, out + '/unreal.log', a.timeout * 60, dict(os.environ, UE2GODOT_JOB=out + '/job.json'), b'LogExit: Exiting.')
    finally:
        os.remove(script)
    if not os.path.exists(out + '/manifest.json'):
        stop('Unreal wrote no result. Are the plugins "Python Editor Script Plugin" and "glTF Exporter" enabled? Log: %s/unreal.log' % out)
    with open(out + '/manifest.json', encoding='utf-8') as f:
        m = json.load(f)
    for n in m['notes']:
        print('note from Unreal: ' + n)
    if not m['finished']:
        print('warning: Unreal stopped early, the list is not complete. Log: %s/unreal.log' % out)
    if not m['meshes'] and not m['finished']:
        stop('nothing was exported')
    if not m['meshes']:
        stop('no static meshes found in %s' % ', '.join(a.content))
    return m


# ---------------------------------------------------------------- checks
def check_files(out, meshes, keep_ao):
    for m in meshes:
        if m['status'] != 'exported':
            continue
        try:
            path = '%s/glb/%s.glb' % (out, m['id'])
            g, data = glb.read(path)
            if not keep_ao:
                g, data, n = glb.drop_occlusion(g, data)
                if n:
                    glb.write(path, g, data)
            m['mb'] = round(os.path.getsize(path) / 1e6, 1)
            bad = glb.empty_bakes(g)
            if not g.get('meshes'):
                m.update(status='fail', reason='the file has no geometry')
            elif bad:
                m.update(status='unchecked', black=bad, reason='black material, maybe a failed bake: ' + ', '.join(bad))
            else:
                m['status'] = 'unchecked'
        except (OSError, ValueError, KeyError, IndexError) as e:
            m.update(status='error', reason=str(e))


def compare(a, out, meshes):
    import compare as C
    todo = [m for m in meshes if m['status'] == 'unchecked' and 'centre' in m]
    if not todo:
        return
    proj = out + '/godot_check'
    shutil.copytree(HERE + '/godot', proj)
    items = []
    for i, m in enumerate(todo):
        os.makedirs(proj + '/m', exist_ok=True)
        shutil.copyfile('%s/glb/%s.glb' % (out, m['id']), '%s/m/%d.glb' % (proj, i))
        items.append({'res': 'res://m/%d.glb' % i, 'out': '%s/godot/%s' % (out, m['id']), 'centre': m['centre'], 'radius': m['radius']})
    with open(out + '/render.json', 'w', encoding='utf-8') as f:
        json.dump({'tile': TILE, 'margin': MARGIN, 'views': VIEWS, 'items': items}, f)
    print('Godot: importing and rendering %d meshes ...' % len(todo), flush=True)
    for what, args in (('import', ['--headless', '--path', proj, '--import']),
                       ('render', ['--path', proj, '--script', 'res://render.gd', '--', out + '/render.json'])):
        log = '%s/godot_%s.log' % (out, what)
        code = run([a.godot] + args, log, a.timeout * 60)
        if code:
            print('warning: Godot %s ended with an error (code %s), some pictures may be missing. Log: %s' % (what, code, log))
    for m in todo:
        try:
            ue = [C.load_unreal('%s/unreal/%s__mask%d.png' % (out, m['id'], i), '%s/unreal/%s__base%d.png' % (out, m['id'], i))
                  for i in range(len(VIEWS))]
            gd = [C.load_godot('%s/godot/%s__%d.png' % (out, m['id'], i)) for i in range(len(VIEWS))]
        except OSError as e:
            m['reason'] = 'no picture to compare (%s)' % os.path.basename(str(e.filename or ''))
            continue
        views = [v for v in map(C.compare_view, ue, gd) if v]
        m['status'], m['score'] = C.verdict(views)
        if m['status'] == 'pass' and C.is_black(ue):
            m.update(status='warn', reason='black in Unreal too, the material probably needs a landscape or a level around it')
        elif m['status'] == 'pass' and m.get('black'):
            m['status'] = 'warn'
        elif m['status'] == 'pass' and len(views) < len(VIEWS):
            m.update(status='warn', reason='only %d of %d angles could be compared' % (len(views), len(VIEWS)))
        os.makedirs(os.path.dirname('%s/sheets/%s' % (out, m['id'])), exist_ok=True)
        C.sheet(ue, gd, '%s/sheets/%s.jpg' % (out, m['id']))
        m['sheet'] = 'sheets/%s.jpg' % m['id']


# ---------------------------------------------------------------- results
def write_report(out, meshes):
    meshes.sort(key=lambda m: (ORDER.index(m['status']), m['id']))
    count = {k: sum(m['status'] == k for m in meshes) for k in ORDER}
    with open(out + '/report.json', 'w', encoding='utf-8') as f:
        json.dump({'count': count, 'meshes': meshes}, f, indent=1)
    e = html.escape
    rows = []
    for m in meshes:
        s = m.get('score')
        text = 'colour %.1f, worst spot %.1f, shape %.0f%%, %.1f MB' % (s['colour'], s['worst'], 100 * s['shape'], m.get('mb', 0)) if s else ''
        pic = '<img loading="lazy" alt="top row Unreal, bottom row Godot" src="%s">' % quote(m['sheet']) if m.get('sheet') else ''
        rows.append('<article class="%s"><h2><b>%s</b> %s</h2><p>%s</p>%s</article>' % (
            m['status'], m['status'], e(m['id']), e(' - '.join(x for x in (text, m.get('reason', '')) if x)), pic))
    page = '''<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width"><title>ue2godot report</title>
<style>body{font:16px/1.5 system-ui,sans-serif;margin:2rem auto;max-width:860px;padding:0 1rem;background:#16181d;color:#e8e8ea}
article{border-left:6px solid #888;background:#20232a;margin:1rem 0;padding:.6rem 1rem}h2{font-size:1rem;margin:0;overflow-wrap:anywhere}
p{margin:.2rem 0 .5rem;color:#b9bcc4}img{max-width:100%%}.pass{border-color:#3fb37f}.warn{border-color:#e0a83a}.fail,.error{border-color:#e05a4e}</style>
<h1>ue2godot report</h1><ul>%s</ul><p>In every picture: top row = Unreal, bottom row = Godot. Base colour only, no lighting.</p>%s</html>''' % (
        ''.join('<li>%s: %d (%s)</li>' % (k, count[k], MEANING[k]) for k in ORDER if count[k]), ''.join(rows))
    with open(out + '/report.html', 'w', encoding='utf-8') as f:
        f.write(page)
    return count


def copy_good(a, out, meshes):
    n = there = 0
    for m in meshes:
        if m['status'] in a.keep:
            t = '%s/ue2godot/%s.glb' % (a.to, m['id'])
            if os.path.exists(t) and not a.overwrite:
                there += 1
                continue
            os.makedirs(os.path.dirname(t), exist_ok=True)
            shutil.copyfile('%s/glb/%s.glb' % (out, m['id']), t)
            n += 1
    print('copied %d meshes to %s/ue2godot' % (n, a.to))
    if there:
        print('left %d files alone because they were already there (--overwrite replaces them)' % there)


def main(argv=None):
    a = settings(argv)
    if not a.no_compare:
        try:
            import compare as _  # noqa: F401  (fail now, not after a long export)
        except ImportError:
            stop('run "pip install -r requirements.txt" first, or use --no-compare')
    os.makedirs(a.work_dir, exist_ok=True)
    out = slash(tempfile.mkdtemp(prefix=time.strftime('%Y%m%d-%H%M%S-'), dir=a.work_dir))
    result = export(a, out)
    meshes = result['meshes']
    check_files(out, meshes, a.keep_ao)
    if not a.no_compare:
        compare(a, out, meshes)
    count = write_report(out, meshes)
    for k in ORDER:
        if count[k]:
            print('%5d %-12s %s' % (count[k], k, MEANING[k]))
    if a.to and not result['finished']:
        print('nothing copied to your Godot project, because Unreal stopped early')
    elif a.to:
        copy_good(a, out, meshes)
    print('report: %s/report.html' % out)


if __name__ == '__main__':
    main()
