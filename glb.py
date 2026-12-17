"""Small .glb helpers: read, find empty bakes, drop the baked ambient occlusion."""
import json
import struct


def read(path):
    """-> (gltf dict, binary part)"""
    with open(path, 'rb') as f:
        d = f.read()
    if len(d) < 20 or d[:4] != b'glTF' or d[16:20] != b'JSON':
        raise ValueError('not a .glb file')
    n = struct.unpack('<I', d[12:16])[0]
    gltf = json.loads(d[20:20 + n])
    rest = d[20 + n:]
    size = struct.unpack('<I', rest[:4])[0] if len(rest) >= 8 and rest[4:8] == b'BIN\0' else 0
    return gltf, rest[8:8 + size]


def write(path, gltf, binary):
    j = json.dumps(gltf, separators=(',', ':')).encode('utf-8')
    j += b' ' * (-len(j) % 4)
    b = binary + b'\0' * (-len(binary) % 4)
    out = struct.pack('<I', len(j)) + b'JSON' + j + (struct.pack('<I', len(b)) + b'BIN\0' + b if b else b'')
    with open(path, 'wb') as f:
        f.write(b'glTF' + struct.pack('<II', 2, 12 + len(out)) + out)


def empty_bakes(gltf):
    """Materials the exporter gave up on: black, no texture, no glow."""
    bad = []
    for m in gltf.get('materials', []):
        pbr = m.get('pbrMetallicRoughness', {})
        if ('baseColorTexture' not in pbr and max(pbr.get('baseColorFactor', [1, 1, 1, 1])[:3]) <= 0
                and 'emissiveTexture' not in m and max(m.get('emissiveFactor', [0, 0, 0])) <= 0):
            bad.append(m.get('name', '?'))
    return bad


def texture_refs(node):
    """every {'index': n} that sits under a key ending in 'Texture'"""
    if isinstance(node, dict):
        for k, v in node.items():
            if k.endswith('Texture') and isinstance(v, dict) and 'index' in v:
                yield v
            yield from texture_refs(v)
    elif isinstance(node, list):
        for v in node:
            yield from texture_refs(v)


def drop_occlusion(gltf, binary):
    """Remove occlusion textures and every image nobody uses after that. -> (gltf, binary, number removed)"""
    n = sum(m.pop('occlusionTexture', None) is not None for m in gltf.get('materials', []))
    if not n:
        return gltf, binary, 0
    refs = list(texture_refs(gltf.get('materials', [])))
    keep_tex = sorted({r['index'] for r in refs})
    if any('source' not in gltf['textures'][i] for i in keep_tex):
        return gltf, binary, n                      # image sits in an extension: leave the data alone
    keep_img = sorted({gltf['textures'][i]['source'] for i in keep_tex})
    dropped = {im['bufferView'] for i, im in enumerate(gltf.get('images', [])) if i not in keep_img and 'bufferView' in im}
    for r in refs:
        r['index'] = keep_tex.index(r['index'])
    gltf['textures'] = [dict(gltf['textures'][i], source=keep_img.index(gltf['textures'][i]['source'])) for i in keep_tex]
    gltf['images'] = [gltf['images'][i] for i in keep_img]
    for k in ('textures', 'images'):
        if not gltf[k]:
            del gltf[k]
    views, data, new = [], bytearray(), {}
    for i, v in enumerate(gltf.get('bufferViews', [])):
        if i in dropped:
            continue
        data += b'\0' * (-len(data) % 4)
        o = v.get('byteOffset', 0)
        new[i] = len(views)
        views.append(dict(v, byteOffset=len(data)))
        data += binary[o:o + v['byteLength']]
    gltf['bufferViews'] = views
    for a in gltf.get('accessors', []):
        for h in [a] + [a['sparse'][k] for k in ('indices', 'values') if 'sparse' in a]:
            if 'bufferView' in h:
                h['bufferView'] = new[h['bufferView']]
    for im in gltf.get('images', []):
        if 'bufferView' in im:
            im['bufferView'] = new[im['bufferView']]
    gltf['buffers'][0]['byteLength'] = len(data)
    return gltf, bytes(data), n
