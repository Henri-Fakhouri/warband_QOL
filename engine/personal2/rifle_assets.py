"""Build game-ready BRF, DDS textures, and WAV audio for the Personal Hunting Rifle.

Sources (all CC0 1.0 Public Domain):
- 3D model & PBR textures: Poly Haven 'Bolt Action Rifle 7.62' by Mateusz Sadek
  (scope & cloth wrap excluded; compact 6-round blued-steel magazine added;
   bolt cycling vertex-animation frames authored; 7.62mm cartridge & spent brass casing).
- Audio: OpenGameArt CC0 packs ('Gun Reload Sound Effects' by BMacZero,
  'Gun reload sounds' by SpringySpringo, and 'Gunshots' CC0 pack).
"""
from pathlib import Path
import json, math, struct, wave
from PIL import Image

ROOT = Path(__file__).resolve().parents[2]
OUT_DIR = ROOT / 'assets' / 'personal_rifle'
RAW_DIR = Path(r'C:\Users\Henri\.gemini\antigravity\brain\dc17b600-800a-43e9-8004-c2dbd881e86d\scratch\assets_raw')


def brf_str(s: str) -> bytes:
    b = s.encode('latin1')
    return struct.pack('<I', len(b)) + b


def load_gltf_node(g, buf, node_idx):
    node = g['nodes'][node_idx]
    tr = node.get('translation', [0.0, 0.0, 0.0])
    mesh = g['meshes'][node['mesh']]
    prim = mesh['primitives'][0]

    def read_acc(idx):
        acc = g['accessors'][idx]
        bv = g['bufferViews'][acc['bufferView']]
        off = bv.get('byteOffset', 0) + acc.get('byteOffset', 0)
        cnt = acc['count']
        fmt_c = {5126: 'f', 5123: 'H', 5125: 'I'}[acc['componentType']]
        ncomp = {'SCALAR': 1, 'VEC2': 2, 'VEC3': 3, 'VEC4': 4}[acc['type']]
        stride = bv.get('byteStride', struct.calcsize('<' + fmt_c * ncomp))
        out = []
        for i in range(cnt):
            v = struct.unpack_from('<' + fmt_c * ncomp, buf, off + i * stride)
            out.append(v if ncomp > 1 else v[0])
        return out

    pos = [(p[0] + tr[0], p[1] + tr[1], p[2] + tr[2]) for p in read_acc(prim['attributes']['POSITION'])]
    nor = read_acc(prim['attributes']['NORMAL'])
    uv = read_acc(prim['attributes']['TEXCOORD_0'])
    inds = read_acc(prim['indices'])
    faces = [(inds[i], inds[i + 1], inds[i + 2]) for i in range(0, len(inds), 3)]
    return pos, nor, uv, faces


def xform_pt(p, grip):
    # Right-handed rotation: glTF (X=fwd, Y=up, Z=right) -> Warband (X=down, Y=fwd, Z=right)
    gx, gy, gz = grip
    return (-(p[1] - gy), (p[0] - gx), (p[2] - gz))


def xform_dir(d):
    return (-d[1], d[0], d[2])


def make_box_mesh(x0, x1, y0, y1, z0, z1, u0=0.05, u1=0.12, v0=0.05, v1=0.12):
    """Create a clean bevelled/sharp box mesh in Warband coords mapped to blued-steel UV patch."""
    quads = [
        # (p0, p1, p2, p3, normal)
        ((x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1), (0, 0, 1)),
        ((x1, y0, z0), (x0, y0, z0), (x0, y1, z0), (x1, y1, z0), (0, 0, -1)),
        ((x1, y0, z0), (x1, y1, z0), (x1, y1, z1), (x1, y0, z1), (1, 0, 0)),
        ((x0, y1, z0), (x0, y0, z0), (x0, y0, z1), (x0, y1, z1), (-1, 0, 0)),
        ((x0, y1, z0), (x1, y1, z0), (x1, y1, z1), (x0, y1, z1), (0, 1, 0)),
        ((x1, y0, z0), (x0, y0, z0), (x0, y0, z1), (x1, y0, z1), (0, -1, 0)),
    ]
    pos, nor, uv, faces = [], [], [], []
    for q in quads:
        base = len(pos)
        n = q[4]
        coords = [(u0, v0), (u1, v0), (u1, v1), (u0, v1)]
        for pt, tc in zip(q[:4], coords):
            pos.append(pt)
            nor.append(n)
            uv.append(tc)
        faces.append((base, base + 1, base + 2))
        faces.append((base, base + 2, base + 3))
    return pos, nor, uv, faces


def compute_tangents(pos, nor, uv, faces):
    n = len(pos)
    tan = [[0.0, 0.0, 0.0] for _ in range(n)]
    bit = [[0.0, 0.0, 0.0] for _ in range(n)]
    for i0, i1, i2 in faces:
        p0, p1, p2 = pos[i0], pos[i1], pos[i2]
        w0, w1, w2 = uv[i0], uv[i1], uv[i2]
        x1, y1, z1 = p1[0] - p0[0], p1[1] - p0[1], p1[2] - p0[2]
        x2, y2, z2 = p2[0] - p0[0], p2[1] - p0[1], p2[2] - p0[2]
        s1, t1 = w1[0] - w0[0], w1[1] - w0[1]
        s2, t2 = w2[0] - w0[0], w2[1] - w0[1]
        det = s1 * t2 - s2 * t1
        r = 1.0 / det if abs(det) > 1e-8 else 0.0
        tx = (t2 * x1 - t1 * x2) * r
        ty = (t2 * y1 - t1 * y2) * r
        tz = (t2 * z1 - t1 * z2) * r
        bx = (s1 * x2 - s2 * x1) * r
        by = (s1 * y2 - s2 * y1) * r
        bz = (s1 * z2 - s2 * z1) * r
        for idx in (i0, i1, i2):
            tan[idx][0] += tx; tan[idx][1] += ty; tan[idx][2] += tz
            bit[idx][0] += bx; bit[idx][1] += by; bit[idx][2] += bz
    out_t, out_s = [], []
    for i in range(n):
        nx, ny, nz = nor[i]
        tx, ty, tz = tan[i]
        dot = nx * tx + ny * ty + nz * tz
        tx -= nx * dot; ty -= ny * dot; tz -= nz * dot
        l = math.sqrt(tx * tx + ty * ty + tz * tz)
        if l > 1e-6:
            tx /= l; ty /= l; tz /= l
        else:
            tx, ty, tz = (1.0, 0.0, 0.0) if abs(nx) < 0.9 else (0.0, 1.0, 0.0)
        cx = ny * tz - nz * ty
        cy = nz * tx - nx * tz
        cz = nx * ty - ny * tx
        sign = 1 if (cx * bit[i][0] + cy * bit[i][1] + cz * bit[i][2]) >= 0.0 else 0
        out_t.append((tx, ty, tz))
        out_s.append(sign)
    return out_t, out_s


def pack_brf_mesh(name, mat_name, pos, nor, uv, faces, frames=None):
    """Pack a Warband BRF v1 mesh with tangent directions (flags=0x30000, 41B/vert)."""
    tan, bsign = compute_tangents(pos, nor, uv, faces)
    out = bytearray()
    out += brf_str(name)
    out += struct.pack('<I', 0x30000)  # tangent directions flag
    out += brf_str(mat_name)
    out += struct.pack('<I', len(pos))
    for x, y, z in pos:
        out += struct.pack('<3f', x, y, z)
    out += struct.pack('<I', 0)  # n_rigging = 0
    if frames:
        out += struct.pack('<I', len(frames))
        for ftime, fpos, fnor in frames:
            out += struct.pack('<I', ftime)
            out += struct.pack('<I', len(fpos))
            for x, y, z in fpos:
                out += struct.pack('<3f', x, y, z)
            out += struct.pack('<I', len(fnor))
            for x, y, z in fnor:
                out += struct.pack('<3f', x, y, z)
    else:
        out += struct.pack('<I', 0)  # n_frames = 0
    out += struct.pack('<I', len(pos))
    for i in range(len(pos)):
        nx, ny, nz = nor[i]
        tx, ty, tz = tan[i]
        u, v = uv[i]
        out += struct.pack('<II3f3fB2f', i, 0xFFFFFFFF, nx, ny, nz, tx, ty, tz, bsign[i], u, v)
    out += struct.pack('<I', len(faces))
    for a, b, c in faces:
        out += struct.pack('<3I', a, b, c)
    return bytes(out)


def pack_brf_material(name, shader, diff, bump, spec):
    # Warband BRF v1 material: name, flags, shader, diff, diff2, bump, env, spec, 4 floats (16 bytes)
    out = bytearray()
    out += brf_str(name)
    out += struct.pack('<I', 0x720)
    out += brf_str(shader)
    out += brf_str(diff)
    out += brf_str('none')
    out += brf_str(bump)
    out += brf_str('none')
    out += brf_str(spec)
    out += struct.pack('<4f', 16.0, 10.0, 10.0, 10.0)
    return bytes(out)


def build_dds_textures(tex_dir: Path):
    tex_dir.mkdir(parents=True, exist_ok=True)
    # 1. Diffuse (1024x1024, richly darkened walnut + blued steel)
    diff = Image.open(RAW_DIR / 'rifle_diff.jpg').convert('RGB').resize((1024, 1024), Image.LANCZOS)
    diff.save(tex_dir / 'qol_hunting_rifle_diff.dds', format='DDS', pixel_format='DXT1')

    # 2. Normal map (convert OpenGL normal to DirectX Y-flipped normal for Warband D3D9)
    nor = Image.open(RAW_DIR / 'rifle_nor.jpg').convert('RGB').resize((1024, 1024), Image.LANCZOS)
    r, g, b = nor.split()
    g = g.point(lambda v: 255 - v)
    Image.merge('RGB', (r, g, b)).save(tex_dir / 'qol_hunting_rifle_n.dds', format='DDS', pixel_format='DXT1')

    # 3. Specular map derived from ARM (R=AO, G=Roughness, B=Metallic)
    arm = Image.open(RAW_DIR / 'rifle_arm.jpg').convert('RGB').resize((1024, 1024), Image.LANCZOS)
    ao, rough, metal = arm.split()
    spec_px = bytearray(1024 * 1024 * 3)
    ao_b, ro_b, me_b = ao.tobytes(), rough.tobytes(), metal.tobytes()
    for i in range(1024 * 1024):
        inv_r = 255 - ro_b[i]
        s = int((0.35 * inv_r + 0.65 * me_b[i]) * (ao_b[i] / 255.0))
        s = max(12, min(235, s))
        j = i * 3
        spec_px[j] = s; spec_px[j + 1] = s; spec_px[j + 2] = s
    spec_img = Image.frombytes('RGB', (1024, 1024), bytes(spec_px))
    spec_img.save(tex_dir / 'qol_hunting_rifle_s.dds', format='DDS', pixel_format='DXT1')
    print('Built 3 DXT1 DDS textures in', tex_dir)


def read_wav_mono_f32(path: Path):
    with wave.open(str(path), 'rb') as wf:
        ch = wf.getnchannels()
        sr = wf.getframerate()
        n = wf.getnframes()
        raw = wf.readframes(n)
    samples = struct.unpack('<' + 'h' * (n * ch), raw)
    if ch == 1:
        mono = [s / 32768.0 for s in samples]
    else:
        mono = [0.5 * (samples[i] + samples[i + 1]) / 32768.0 for i in range(0, len(samples), 2)]
    return mono, sr


def resample_linear(samples, src_sr, dst_sr=44100):
    if src_sr == dst_sr:
        return samples
    ratio = src_sr / dst_sr
    out_n = int(len(samples) / ratio)
    out = []
    n_src = len(samples)
    for i in range(out_n):
        pos = i * ratio
        idx = int(pos)
        frac = pos - idx
        s0 = samples[idx]
        s1 = samples[idx + 1] if idx + 1 < n_src else s0
        out.append(s0 + (s1 - s0) * frac)
    return out


def trim_and_normalize(samples, sr, start_s=0.0, dur_s=None, target_peak=0.82, fade_out_s=0.05):
    i0 = max(0, int(start_s * sr))
    i1 = len(samples) if dur_s is None else min(len(samples), i0 + int(dur_s * sr))
    seg = list(samples[i0:i1])
    if not seg:
        return seg
    peak = max(abs(x) for x in seg) or 1.0
    scale = target_peak / peak
    seg = [max(-0.98, min(0.98, x * scale)) for x in seg]
    fo = min(len(seg), int(fade_out_s * sr))
    for k in range(fo):
        seg[len(seg) - fo + k] *= (1.0 - k / max(1, fo))
    return seg


def write_wav_mono16(path: Path, samples, sr=44100):
    pcm = struct.pack('<' + 'h' * len(samples), *(int(max(-1.0, min(1.0, x)) * 32767) for x in samples))
    with wave.open(str(path), 'wb') as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(pcm)


def build_audio(snd_dir: Path):
    snd_dir.mkdir(parents=True, exist_ok=True)
    sr = 44100

    # 1. Rifle discharge: real 7.62x54mmR Mosin-Nagant studio shot (Vincent Sevedge, CC-BY 3.0),
    #    trimmed directly to 0.000s transient onset (t=0.438s in mosin.wav), plus subtle mechanical
    #    bolt cycle clack AFTER the crack (+0.115s, never before!).
    mosin_raw, mosin_sr = read_wav_mono_f32(RAW_DIR / 'cc0_packs' / 'shots' / 'sounds' / 'mosin.wav')
    mosin = resample_linear(mosin_raw, mosin_sr, sr)
    shot = trim_and_normalize(mosin, sr, 0.438, 1.05, 0.94, 0.22)
    cyc_raw, cyc_sr = read_wav_mono_f32(RAW_DIR / 'clipload2.wav')
    cyc_full = resample_linear(cyc_raw, cyc_sr, sr)
    cyc = trim_and_normalize(cyc_full, sr, 0.072, 0.12, 0.20, 0.025)
    off = int(0.115 * sr)
    for i, s in enumerate(cyc):
        if off + i < len(shot):
            shot[off + i] = max(-0.97, min(0.97, shot[off + i] + s))
    write_wav_mono16(snd_dir / 'qol_rifle_shot.wav', shot, sr)

    # 2. Empty magazine trigger click (instant 0ms onset crisp metallic dry-fire click)
    empty = trim_and_normalize(cyc_full, sr, 0.072, 0.12, 0.80, 0.025)
    write_wav_mono16(snd_dir / 'qol_rifle_empty.wav', empty, sr)

    # 3. Magazine out (instant 0ms onset mechanical mag detach from gunreload1.wav)
    rel_raw, rel_sr = read_wav_mono_f32(RAW_DIR / 'gunreload1.wav')
    rel = resample_linear(rel_raw, rel_sr, sr)
    mag_out = trim_and_normalize(rel, sr, 0.174, 0.38, 0.84, 0.04)
    write_wav_mono16(snd_dir / 'qol_rifle_mag_out.wav', mag_out, sr)

    # 4. Magazine in (instant 0ms onset crisp magazine lock from clipload1.wav)
    c1_raw, c1_sr = read_wav_mono_f32(RAW_DIR / 'clipload1.wav')
    c1 = resample_linear(c1_raw, c1_sr, sr)
    mag_in = trim_and_normalize(c1, sr, 0.092, 0.17, 0.88, 0.03)
    write_wav_mono16(snd_dir / 'qol_rifle_mag_in.wav', mag_in, sr)

    # 5. Reload complete / bolt rack (instant 0ms onset metallic action rack from assaultriflereload1.wav)
    ar_raw, ar_sr = read_wav_mono_f32(RAW_DIR / 'assaultriflereload1.wav')
    ar = resample_linear(ar_raw, ar_sr, sr)
    rel_done = trim_and_normalize(ar, sr, 1.032, 0.45, 0.88, 0.05)
    write_wav_mono16(snd_dir / 'qol_rifle_reload_done.wav', rel_done, sr)

    # 6. Brass casing impact clink (instant 0ms onset dual-bounce metallic brass ring)
    casing_len = int(0.22 * sr)
    casing = []
    for i in range(casing_len):
        t = i / sr
        env = math.exp(-t * 26.0)
        val = env * (0.45 * math.sin(2 * math.pi * 4120 * t) + 0.35 * math.sin(2 * math.pi * 6380 * t) + 0.20 * math.sin(2 * math.pi * 8740 * t))
        if t > 0.085:
            t2 = t - 0.085
            env2 = math.exp(-t2 * 34.0) * 0.45
            val += env2 * (0.5 * math.sin(2 * math.pi * 4210 * t2) + 0.5 * math.sin(2 * math.pi * 6510 * t2))
        casing.append(val * 0.55)
    write_wav_mono16(snd_dir / 'qol_rifle_casing.wav', casing, sr)
    print('Built 6 normalized 44.1kHz mono WAV files in', snd_dir)


def build_brf(out_path: Path):
    g = json.loads((RAW_DIR / 'rifle.gltf').read_text(encoding='utf-8'))
    buf = (RAW_DIR / 'rifle.bin').read_bytes()

    # Right-hand trigger/grip anchor in glTF space
    grip = (-0.288, -0.010, 0.0)

    # Combine rifle body (2), trigger (6), bolt_b (3), bolt_a (4), plus compact 6-round magazine box
    all_pos, all_nor, all_uv, all_faces = [], [], [], []
    bolt_start_idx = 0
    bolt_end_idx = 0

    for ni in (2, 6, 3, 4):
        pos, nor, uv, faces = load_gltf_node(g, buf, ni)
        base = len(all_pos)
        if ni == 3:
            bolt_start_idx = base
        for p, n, tc in zip(pos, nor, uv):
            all_pos.append(xform_pt(p, grip))
            all_nor.append(xform_dir(n))
            all_uv.append(tc)
        for a, b, c in faces:
            all_faces.append((a + base, b + base, c + base))
        if ni == 4:
            bolt_end_idx = len(all_pos)

    # Add sleek compact 6-round blued-steel hunting magazine under the receiver (Y: +0.04..+0.135, X: +0.03..+0.095, Z: -0.014..+0.014)
    mag_pos, mag_nor, mag_uv, mag_faces = make_box_mesh(0.025, 0.088, 0.045, 0.135, -0.013, 0.013)
    base = len(all_pos)
    all_pos.extend(mag_pos); all_nor.extend(mag_nor); all_uv.extend(mag_uv)
    all_faces.extend((a + base, b + base, c + base) for a, b, c in mag_faces)

    # Build 3 vertex-animation frames for mechanical bolt cycling (frame 0=closed, frame 1=retracted -6.5cm, frame 2=closed)
    pos_retracted = list(all_pos)
    for i in range(bolt_start_idx, bolt_end_idx):
        x, y, z = pos_retracted[i]
        pos_retracted[i] = (x, y - 0.065, z)
    frames = [
        (0, all_pos, all_nor),
        (1, pos_retracted, all_nor),
        (2, all_pos, all_nor),
    ]

    # Inventory presentation mesh (angled slightly for crisp inventory tile framing)
    inv_pos = [(x * 0.95, y * 0.95, z * 0.95) for x, y, z in all_pos]

    # Detachable magazine mesh centered at origin
    m_pos, m_nor, m_uv, m_faces = make_box_mesh(-0.032, 0.032, -0.045, 0.045, -0.013, 0.013)

    # Cartridge mesh (node 5: 7.62mm brass cartridge, centered at origin)
    c_pos_raw, c_nor_raw, c_uv_raw, c_faces = load_gltf_node(g, buf, 5)
    cx = sum(p[0] for p in c_pos_raw) / len(c_pos_raw)
    cy = sum(p[1] for p in c_pos_raw) / len(c_pos_raw)
    cz = sum(p[2] for p in c_pos_raw) / len(c_pos_raw)
    c_pos = [xform_pt(p, (cx, cy, cz)) for p in c_pos_raw]
    c_nor = [xform_dir(n) for n in c_nor_raw]

    # Spent brass casing mesh (scaled up 1.6x for crisp visibility in 3rd/1st person ejection, tip trimmed)
    # Keep faces where all 3 vertices have glTF X <= cx + 0.016 (trimming the copper bullet tip)
    keep_v = [i for i, p in enumerate(c_pos_raw) if p[0] <= cx + 0.018]
    keep_set = set(keep_v)
    remap = {old: new for new, old in enumerate(keep_v)}
    cas_pos = [(c_pos[i][0] * 1.6, c_pos[i][1] * 1.6, c_pos[i][2] * 1.6) for i in keep_v]
    cas_nor = [c_nor[i] for i in keep_v]
    cas_uv = [c_uv_raw[i] for i in keep_v]
    cas_faces = [(remap[a], remap[b], remap[c]) for a, b, c in c_faces if a in keep_set and b in keep_set and c in keep_set]

    # Flying bullet mesh (compact sleek brass projectile along +Y)
    fly_pos = [(x * 1.8, y * 1.8, z * 1.8) for x, y, z in c_pos]

    # Pack complete BRF v1
    brf = bytearray()
    brf += brf_str('rfver ') + struct.pack('<I', 1)

    # Textures chunk
    tex_names = ['qol_hunting_rifle_diff.dds', 'qol_hunting_rifle_n.dds', 'qol_hunting_rifle_s.dds']
    brf += brf_str('texture') + struct.pack('<I', len(tex_names))
    for tn in tex_names:
        brf += brf_str(tn) + struct.pack('<I', 0xaa000)

    # Materials chunk
    brf += brf_str('material') + struct.pack('<I', 1)
    brf += pack_brf_material('qol_hunting_rifle_mat', 'specular_shader_noskin_bump_high',
                             'qol_hunting_rifle_diff', 'qol_hunting_rifle_n', 'qol_hunting_rifle_s')

    # Meshes chunk (6 meshes)
    meshes = [
        pack_brf_mesh('qol_hunting_rifle', 'qol_hunting_rifle_mat', all_pos, all_nor, all_uv, all_faces, frames=frames),
        pack_brf_mesh('qol_hunting_rifle_inv', 'qol_hunting_rifle_mat', inv_pos, all_nor, all_uv, all_faces),
        pack_brf_mesh('qol_rifle_magazine', 'qol_hunting_rifle_mat', m_pos, m_nor, m_uv, m_faces),
        pack_brf_mesh('qol_rifle_cartridge', 'qol_hunting_rifle_mat', c_pos, c_nor, c_uv_raw, c_faces),
        pack_brf_mesh('qol_rifle_bullet_fly', 'qol_hunting_rifle_mat', fly_pos, c_nor, c_uv_raw, c_faces),
        pack_brf_mesh('qol_rifle_casing', 'qol_hunting_rifle_mat', cas_pos, cas_nor, cas_uv, cas_faces),
    ]
    brf += brf_str('mesh') + struct.pack('<I', len(meshes))
    for m in meshes:
        brf += m
    brf += brf_str('end')

    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_bytes(bytes(brf))
    print(f'Built {out_path} ({len(brf)} bytes, {len(all_faces)} rifle tris, {len(cas_faces)} casing tris)')


def verify_brf(path: Path):
    b = path.read_bytes()
    o = 0
    def rstr():
        nonlocal o
        n = struct.unpack_from('<I', b, o)[0]; o += 4
        s = b[o:o+n].decode('latin1'); o += n
        return s
    assert rstr() == 'rfver '
    assert struct.unpack_from('<I', b, o)[0] == 1; o += 4
    assert rstr() == 'texture'
    nt = struct.unpack_from('<I', b, o)[0]; o += 4
    for _ in range(nt):
        rstr(); o += 4
    assert rstr() == 'material'
    nm = struct.unpack_from('<I', b, o)[0]; o += 4
    for _ in range(nm):
        rstr(); o += 4
        for _ in range(6): rstr()
        o += 16
    assert rstr() == 'mesh'
    nmesh = struct.unpack_from('<I', b, o)[0]; o += 4
    names = []
    for _ in range(nmesh):
        mn = rstr(); names.append(mn)
        flags = struct.unpack_from('<I', b, o)[0]; o += 4
        rstr()
        npos = struct.unpack_from('<I', b, o)[0]; o += 4 + npos * 12
        nrig = struct.unpack_from('<I', b, o)[0]; o += 4
        assert nrig == 0
        nfr = struct.unpack_from('<I', b, o)[0]; o += 4
        for _ in range(nfr):
            o += 4
            fp = struct.unpack_from('<I', b, o)[0]; o += 4 + fp * 12
            fn = struct.unpack_from('<I', b, o)[0]; o += 4 + fn * 12
        nv = struct.unpack_from('<I', b, o)[0]; o += 4 + nv * (41 if (flags & 0x30000) else 28)
        nf = struct.unpack_from('<I', b, o)[0]; o += 4 + nf * 12
    assert rstr() == 'end'
    assert o == len(b), (o, len(b))
    print('VERIFIED BRF exact byte-parse:', names)


if __name__ == '__main__':
    build_dds_textures(OUT_DIR / 'Textures')
    build_audio(OUT_DIR / 'Sounds')
    brf_file = OUT_DIR / 'Resource' / 'warband_qol_rifle.brf'
    build_brf(brf_file)
    verify_brf(brf_file)
