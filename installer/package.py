"""Build the portable Windows installer from the user's own stock WSE2."""
from pathlib import Path
import hashlib, os, struct, subprocess, sys, tempfile, zlib

ROOT = Path(__file__).resolve().parents[1]
ENGINE = ROOT / 'engine' / 'personal2'
RIFLE_ASSETS = ROOT / 'assets' / 'personal_rifle'
SPARTAN_WAV = ROOT / 'assets' / 'spartan_kick' / 'Sounds' / 'qol_spartan_kick.wav'
DIST = ROOT / 'dist'
EXPECTED_OUT_HASH = '7180522b8de1618a9aac774342f7a8a9435727d669355b8d7a6f3fe3652df62c'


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
    # A stale BRF with an extra float after the material crashed WSE2 at startup.
    brf = RIFLE_ASSETS / 'Resource' / 'warband_qol_rifle.brf'
    if hashlib.sha256(brf.read_bytes()).hexdigest() != '99b1e16fbe34ec67bba2b0986833bb0a66838cd36b257a132944afa89c8408b4':
        raise ValueError('Unexpected rifle BRF. Validate the resource in WSE2 before updating its hash.')
    raw = bytearray()
    files = sorted(p for p in RIFLE_ASSETS.rglob('*') if p.is_file())
    if not files:
        raise RuntimeError(f'Missing rifle assets under {RIFLE_ASSETS}')
    raw += struct.pack('<I', len(files))
    for f in files:
        rel = f.relative_to(RIFLE_ASSETS).as_posix().encode('utf-8')
        data = f.read_bytes()
        raw += struct.pack('<I', len(rel)) + rel + struct.pack('<I', len(data)) + data
    comp = zlib.compressobj(level=9, wbits=-15)  # raw deflate for .NET DeflateStream
    dest.write_bytes(comp.compress(bytes(raw)) + comp.flush())


def compile_setup(game):
    subprocess.run([sys.executable, str(ENGINE / 'build.py')], cwd=game, check=True)
    src = (game / 'mb_warband_wse2_x64.exe').read_bytes()
    out = (ENGINE / 'mb_warband_wse2_x64_QoL_Tracker.exe').read_bytes()
    got = hashlib.sha256(out).hexdigest()
    if got != EXPECTED_OUT_HASH:
        raise ValueError('Tracker did not reproduce the tested build: ' + got)
    if not SPARTAN_WAV.exists():
        raise FileNotFoundError(f'Missing Spartan Kick WAV asset: {SPARTAN_WAV}')
    compiler = Path(os.environ['WINDIR']) / 'Microsoft.NET' / 'Framework64' / 'v4.0.30319' / 'csc.exe'
    DIST.mkdir(exist_ok=True)
    exe = DIST / 'WarbandQol.exe'
    with tempfile.TemporaryDirectory() as work:
        from saber import make_assets
        from bonk import make_assets as make_bonk
        make_assets(Path(work))
        make_bonk(Path(work))
        from templar import compile_recipe
        compile_recipe(game, Path(work) / 'order')
        (Path(work) / 'spartan_kick.wav').write_bytes(SPARTAN_WAV.read_bytes())
        pack_rifle_assets(Path(work) / 'rifle.assets')
        sys.path.insert(0, str(ENGINE))
        from fief_presentation import render_presentation
        (Path(work) / 'fief_manager.prsnt').write_bytes(render_presentation().encode('latin1'))
        patch = Path(work) / 'qol.delta'
        with patch.open('wb') as f:
            for offset, block in delta(src, out):
                f.write(struct.pack('<II', offset, len(block)) + block)
        subprocess.run([
            str(compiler), '/nologo', '/target:winexe', '/platform:x64', '/optimize+',
            '/win32icon:' + str(ROOT / 'installer' / 'Templar.ico'),
            '/resource:' + str(ROOT / 'installer' / 'Templar.ico') + ',templar.ico',
            '/resource:order,order',
            '/resource:bonk.brf,bonk.brf', '/resource:bonk.dds,bonk.dds',
            '/resource:saber.brf,saber.brf', '/resource:saber.dds,saber.dds',
            '/resource:spartan_kick.wav,spartan_kick.wav',
            '/resource:rifle.assets,rifle.assets',
            '/resource:fief_manager.prsnt,fief_manager.prsnt',
            '/resource:qol.delta,qol.delta',
            '/out:' + str(exe),
            str(ROOT / 'installer' / 'Saber.cs'),
            str(ROOT / 'installer' / 'Discovery.cs'),
            str(ROOT / 'installer' / 'Theme.cs'),
            str(ROOT / 'installer' / 'WarbandFont.cs'),
            str(ROOT / 'installer' / 'Order.cs'),
            str(ROOT / 'installer' / 'Heraldry.cs'),
            str(ROOT / 'installer' / 'Spartan.cs'),
            str(ROOT / 'installer' / 'Rifle.cs'),
            str(ROOT / 'installer' / 'Economy.cs'),
            str(ROOT / 'installer' / 'Speed.cs'),
            str(ROOT / 'installer' / 'FiefManager.cs'),
            str(ROOT / 'installer' / 'QolMenu.cs'),
            str(ROOT / 'installer' / 'Setup.cs'),
        ], cwd=work, check=True)
    digest = hashlib.sha256(exe.read_bytes()).hexdigest()
    (DIST / 'SHA256SUMS').write_text(digest + '  ' + exe.name + '\n', encoding='ascii')
    print(exe, digest)


if __name__ == '__main__':
    compile_setup(Path(sys.argv[1]).resolve())
