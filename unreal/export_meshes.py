"""Runs INSIDE the Unreal editor. Started by ue2godot.py, not by hand.

Reads the job file named in the UE2GODOT_JOB environment variable, then for every static mesh:
  1. looks at the blend mode of each material and picks a bake mode,
  2. exports a .glb with Epic's own glTF exporter,
  3. takes reference pictures (base colour) that the Godot render is compared with.
Nothing in the Unreal project is saved or changed on disk by this script.
"""
import json
import os
import random
import re
import traceback

import unreal

JOB = json.load(open(os.environ['UE2GODOT_JOB'], encoding='utf-8'))
OUT = JOB['out']
TILE = JOB['tile']
VIEWS = JOB['views']
RESULT = {'finished': False, 'meshes': [], 'notes': []}


def last_error():
    return traceback.format_exc().strip().splitlines()[-1][:300]


def save_result():
    tmp = OUT + '/manifest.tmp'
    with open(tmp, 'w', encoding='utf-8') as f:
        json.dump(RESULT, f, indent=1)
    os.replace(tmp, OUT + '/manifest.json')


# ---------------------------------------------------------------- finding meshes
def find_meshes():
    reg = unreal.AssetRegistryHelpers.get_asset_registry()
    reg.search_all_assets(True)
    found = {}
    for root in JOB['content']:
        for data in reg.get_assets_by_path(root, recursive=True) or []:
            try:
                kind = str(data.asset_class_path.asset_name)
            except AttributeError:                      # Unreal 5.0
                kind = str(data.asset_class)
            if kind == 'StaticMesh':
                found[str(data.package_name)] = True
    paths = sorted(found)
    if JOB.get('match'):
        rx = re.compile(JOB['match'], re.I)
        paths = [p for p in paths if rx.search(p)]
    if JOB.get('limit') and len(paths) > JOB['limit']:
        paths = sorted(random.Random(JOB.get('seed', 0)).sample(paths, JOB['limit']))
    return paths


# ---------------------------------------------------------------- materials
def blend_mode(mat):
    """OPAQUE / MASKED / TRANSLUCENT / ... ; walks up the material instances until one sets it."""
    for _ in range(32):
        if mat is None:
            return 'UNKNOWN'
        if isinstance(mat, unreal.MaterialInstance):
            try:
                o = mat.get_editor_property('base_property_overrides')
                if o.get_editor_property('override_blend_mode'):
                    return clean_enum(o.get_editor_property('blend_mode'))
            except Exception:
                pass
            mat = mat.get_editor_property('parent')
        else:
            try:
                return clean_enum(mat.get_editor_property('blend_mode'))
            except Exception:
                return 'UNKNOWN'
    return 'UNKNOWN'


def clean_enum(value):
    m = re.search(r'BLEND_([A-Za-z_]+)', str(value))
    return m.group(1).upper() if m else 'UNKNOWN'


def plan_for(blends):
    """(bake mode, texture size, reason it is not supported or None)"""
    bad = sorted({b for b in blends if b not in ('OPAQUE', 'MASKED', 'UNKNOWN')})
    if bad:
        return None, 0, 'material blend mode %s cannot be baked' % ', '.join(bad)
    if 'MASKED' in blends:
        # a bake on the lightmap UVs blurs the cut-out mask of leaves; SIMPLE keeps it sharp
        return 'SIMPLE', JOB['size_masked'], None
    # layered / world-aligned materials (rock, cliffs) need the real mesh to bake correctly
    return 'USE_MESH_DATA', JOB['size_opaque'], None


# ---------------------------------------------------------------- export
def export_options(bake, size, nanite):
    o = unreal.GLTFExportOptions()
    values = {
        'bake_material_inputs': getattr(unreal.GLTFMaterialBakeMode, bake),
        'texture_image_format': unreal.GLTFTextureImageFormat.PNG,
        'export_vertex_colors': False,      # the bake already contains them; on = applied twice
        'default_level_of_detail': 0,
        'export_source_model': nanite,
        'export_lights': False,
        'export_cameras': False,
        'export_proxy_materials': False,
        'export_animation_sequences': False,
        'use_mesh_quantization': False,
    }
    if hasattr(unreal, 'GLTFMaterialVariantMode'):
        values['export_material_variants'] = unreal.GLTFMaterialVariantMode.NONE
    for k, v in values.items():
        try:
            o.set_editor_property(k, v)
        except Exception:
            note('export option %s: %s' % (k, last_error()))
    try:
        s = unreal.GLTFMaterialBakeSize()
        s.set_editor_property('x', size)
        s.set_editor_property('y', size)
        o.set_editor_property('default_material_bake_size', s)
    except Exception:
        note('bake size: ' + last_error())
    return o


def note(text):
    if text not in RESULT['notes']:
        RESULT['notes'].append(text)


def is_nanite(mesh):
    try:
        return bool(mesh.get_editor_property('nanite_settings').get_editor_property('enabled'))
    except Exception:
        return False


# ---------------------------------------------------------------- reference pictures
class Camera:
    OFF = ('Fog', 'Atmosphere', 'Bloom', 'EyeAdaptation', 'MotionBlur', 'AntiAliasing', 'AmbientOcclusion', 'DynamicShadows',
           'Tonemapper', 'PostProcessing', 'LensFlares', 'ScreenSpaceReflections', 'SkyLighting', 'VolumetricFog', 'Grain',
           'Vignette', 'ColorGrading', 'TemporalAA', 'DistanceFieldAO', 'LumenGlobalIllumination', 'LumenReflections',
           'GlobalIllumination', 'ContactShadows', 'CapsuleShadows', 'BillboardSprites', 'Grid', 'Selection')

    def __init__(self):
        self.world = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
        self.actors = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
        self.target = unreal.RenderingLibrary.create_render_target2d(
            self.world, TILE, TILE, unreal.TextureRenderTargetFormat.RTF_RGBA8_SRGB)
        actor = self.actors.spawn_actor_from_class(unreal.SceneCapture2D, unreal.Vector(0, 0, 0), unreal.Rotator(0, 0, 0))
        self.actor, self.cap = actor, actor.capture_component2d
        flags = []
        for name in self.OFF:
            s = unreal.EngineShowFlagsSetting()
            s.set_editor_property('show_flag_name', name)
            s.set_editor_property('enabled', False)
            flags.append(s)
        for k, v in (('projection_type', unreal.CameraProjectionMode.ORTHOGRAPHIC), ('capture_every_frame', False),
                     ('capture_on_movement', False), ('texture_target', self.target), ('show_flag_settings', flags),
                     ('primitive_render_mode', unreal.SceneCapturePrimitiveRenderMode.PRM_USE_SHOW_ONLY_LIST)):
            self.cap.set_editor_property(k, v)

    @staticmethod
    def to_unreal(v, k=1.0):
        """Godot (x, y, z) metres -> Unreal (x, z, y)."""
        return unreal.Vector(v[0] * k, v[2] * k, v[1] * k)

    def place(self, centre, radius, view):
        d = view['dir']
        n = sum(x * x for x in d) ** 0.5
        d = [x / n for x in d]
        pos = centre + self.to_unreal(d, 4.0 * radius)
        rot = unreal.MathLibrary.make_rot_from_xz(self.to_unreal([-x for x in d]), self.to_unreal(view['up']))
        self.actor.set_actor_location_and_rotation(pos, rot, False, False)

    def capture(self, source, path=None):
        self.cap.set_editor_property('capture_source', source)
        self.cap.capture_scene()
        if not path:
            return
        folder, name = os.path.split(path)
        for p in (path, path + '.png'):
            if os.path.exists(p):
                os.remove(p)
        unreal.RenderingLibrary.export_render_target(self.world, self.target, folder, name)
        if not os.path.exists(path) and os.path.exists(path + '.png'):
            os.replace(path + '.png', path)
        if not os.path.exists(path):
            raise RuntimeError('Unreal wrote no picture')

    def shoot(self, mesh, stem):
        """two pictures per view: 'mask' (its alpha = coverage) and 'base' (base colour without light)."""
        src = unreal.SceneCaptureSource
        b = mesh.get_bounds()
        centre, radius = b.origin, max(b.sphere_radius, 0.1)
        actor = self.actors.spawn_actor_from_class(unreal.StaticMeshActor, unreal.Vector(0, 0, 0), unreal.Rotator(0, 0, 0))
        try:
            comp = actor.static_mesh_component
            comp.set_static_mesh(mesh)
            comp.set_forced_lod_model(1)                        # LOD 0, the one that is exported
            try:
                comp.set_evaluate_world_position_offset(False)  # no wind: glTF has none
            except Exception:
                pass
            self.cap.clear_show_only_components()
            self.cap.show_only_actor_components(actor, True)
            self.cap.set_editor_property('ortho_width', 2.0 * radius * JOB['margin'])
            self.place(centre, radius, VIEWS[0])
            self.capture(src.SCS_SCENE_COLOR_HDR)               # asks for missing shaders and textures
            self.capture(src.SCS_BASE_COLOR)
            unreal.AutomationLibrary.finish_loading_before_screenshot()
            for i, view in enumerate(VIEWS):
                self.place(centre, radius, view)
                self.capture(src.SCS_SCENE_COLOR_HDR, '%s__mask%d.png' % (stem, i))
                self.capture(src.SCS_BASE_COLOR, '%s__base%d.png' % (stem, i))
        finally:
            self.actors.destroy_actor(actor)
        return [centre.x / 100.0, centre.z / 100.0, centre.y / 100.0], radius / 100.0


# ---------------------------------------------------------------- main
def one_mesh(path, camera):
    rec = {'id': path.strip('/'), 'path': path, 'status': 'error', 'reason': ''}
    mesh = unreal.load_asset(path)
    if not isinstance(mesh, unreal.StaticMesh):
        rec['reason'] = 'could not be loaded as a static mesh'
        return rec
    blends = [blend_mode(m.get_editor_property('material_interface')) for m in mesh.get_editor_property('static_materials')]
    bake, size, why = plan_for(blends)
    rec.update(blend_modes=sorted(set(blends)), bake=bake, bake_size=size, nanite=is_nanite(mesh))
    if why:
        rec.update(status='unsupported', reason=why)
        return rec
    glb = '%s/glb/%s.glb' % (OUT, rec['id'])
    os.makedirs(os.path.dirname(glb), exist_ok=True)
    if os.path.exists(glb):
        os.remove(glb)
    r = unreal.GLTFExporter.export_to_gltf(mesh, glb, export_options(bake, size, rec['nanite']), set())
    msgs = r[1] if isinstance(r, tuple) and len(r) > 1 else None
    if msgs is not None:
        for k in ('warnings', 'errors'):
            rec[k] = [str(x)[:300] for x in (msgs.get_editor_property(k) or [])][:20]
    if not os.path.exists(glb):
        rec['reason'] = 'the glTF exporter wrote no file'
        return rec
    rec['status'] = 'exported'
    if camera:
        stem = '%s/unreal/%s' % (OUT, rec['id'])
        os.makedirs(os.path.dirname(stem), exist_ok=True)
        try:
            rec['centre'], rec['radius'] = camera.shoot(mesh, stem)
        except Exception:
            rec['picture_error'] = last_error()
    return rec


def main():
    paths = find_meshes()
    unreal.log('ue2godot: %d meshes' % len(paths))
    camera = None
    if JOB['compare'] and paths:
        try:
            camera = Camera()
        except Exception:
            note('reference camera: ' + last_error())
    for i, path in enumerate(paths):
        try:
            rec = one_mesh(path, camera)
        except Exception:
            rec = {'id': path.strip('/'), 'path': path, 'status': 'error', 'reason': last_error()}
        RESULT['meshes'].append(rec)
        unreal.log('ue2godot: %d/%d %s %s' % (i + 1, len(paths), rec['status'], path))
        if i % 10 == 9:
            save_result()
            unreal.SystemLibrary.collect_garbage()
    RESULT['finished'] = True


try:
    main()
except Exception:
    note('stopped: ' + traceback.format_exc()[-1500:])
save_result()
unreal.SystemLibrary.quit_editor()
