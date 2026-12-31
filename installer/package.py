"""Build the portable Windows installer from the user's own stock WSE2."""
from pathlib import Path
import hashlib, os, struct, subprocess, sys, tempfile, zlib

ROOT = Path(__file__).resolve().parents[1]
ENGINE = ROOT / 'engine' / 'personal2'
ASSETS = ROOT / 'assets' / 'personal_rifle'
DIST = ROOT / 'dist'
EXPECTED_OUT_HASH = '7701188d4be5936042c13f9db16d712bd671e36608848f961ed237574b9c3265'


def delta(original, result):
    # Store only changed runs and our appended sections. No original byte ranges.
    i = 0
    while i < len(original):
        if original[i] == result[i]:
            i += 1
            continue
        start = i
        while i < len(original) and original[i] != result[i]:
            i += 1
        yield start, result[start:i]
    for start in range(len(original), len(result), 4096):
        yield start, result[start:start + 4096]


def pack_rifle_assets(dest: Path):
    """Pack CC0 Personal Hunting Rifle BRF/DDS/WAV assets into a raw Deflate stream."""
    raw = bytearray()
    files = sorted(p for p in ASSETS.rglob('*') if p.is_file())
    if not files:
        raise RuntimeError(f'Missing rifle assets under {ASSETS}')
    raw += struct.pack('<I', len(files))
    for f in files:
        rel = f.relative_to(ASSETS).as_posix().encode('utf-8')
        data = f.read_bytes()
        raw += struct.pack('<I', len(rel)) + rel + struct.pack('<I', len(data)) + data
    comp = zlib.compressobj(level=9, wbits=-15)  # raw deflate for .NET DeflateStream
    dest.write_bytes(comp.compress(bytes(raw)) + comp.flush())


def compile_setup(game):
    subprocess.run([sys.executable, str(ENGINE / 'build.py')], cwd=game, check=True)
    src = (game / 'mb_warband_wse2_x64.exe').read_bytes()
    out = (ENGINE / 'mb_warband_wse2_x64_QoL_Tracker.exe').read_bytes()
    if hashlib.sha256(out).hexdigest() != EXPECTED_OUT_HASH:
        raise ValueError('Tracker build did not reproduce the tested hash: ' + hashlib.sha256(out).hexdigest())
    compiler = Path(os.environ['WINDIR']) / 'Microsoft.NET' / 'Framework64' / 'v4.0.30319' / 'csc.exe'
    DIST.mkdir(exist_ok=True)
    exe = DIST / 'WarbandQoL-Setup.exe'
    with tempfile.TemporaryDirectory() as work:
        patch = Path(work) / 'qol.delta'
        with patch.open('wb') as f:
            for offset, block in delta(src, out):
                f.write(struct.pack('<II', offset, len(block)) + block)
        rifle_pack = Path(work) / 'rifle.assets'
        pack_rifle_assets(rifle_pack)
        subprocess.run([
            str(compiler), '/nologo', '/target:winexe', '/platform:x64', '/optimize+',
            '/resource:qol.delta,qol.delta',
            '/resource:rifle.assets,rifle.assets',
            '/out:' + str(exe),
            str(ROOT / 'installer' / 'Setup.cs'),
        ], cwd=work, check=True)
    digest = hashlib.sha256(exe.read_bytes()).hexdigest()
    (DIST / 'SHA256SUMS').write_text(digest + '  ' + exe.name + '\n', encoding='ascii')
    print(exe, digest)


if __name__ == '__main__':
    compile_setup(Path(sys.argv[1]).resolve())
