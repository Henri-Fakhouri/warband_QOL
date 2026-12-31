"""End-to-end tests. Only modify a temporary game folder."""
from pathlib import Path
from package import ROOT, DIST
import sys, hashlib, subprocess, tempfile, shutil

stock = 'mb_warband_wse2_x64.exe'
output = 'mb_warband_wse2_x64_QoL_Tracker.exe'


def check(cmd, ok=True):
    r = subprocess.run([str(DIST / 'WarbandQoL-Setup.exe'), cmd, str(game)], timeout=30)
    assert r.returncode == (0 if ok else 1), (cmd, r.returncode)


def sha(f):
    return hashlib.sha256(f.read_bytes()).hexdigest()


with tempfile.TemporaryDirectory(prefix='Warband QoL ') as tmp:
    game = Path(tmp)
    src = game / stock
    dst = game / output
    check('--install', False)
    shutil.copyfile(Path(sys.argv[1]) / stock, src)
    initial = sha(src)
    check('--verify')
    check('--install')
    assert sha(dst) == '47edfc977b70660f77ceef9aeb326fed597a4cde6621a397b456542751adda09'
    check('--install')
    assert set(game.iterdir()) == {src, dst}
    good = dst.read_bytes()
    with dst.open('r+b') as f:
        f.seek(7571968 + 0xf00)
        f.write(bytes([255]))
    check('--install', False)
    check('--uninstall', False)
    assert dst.read_bytes() != good
    dst.write_bytes(good)
    check('--uninstall')
    assert set(game.iterdir()) == {src} and sha(src) == initial
    dst.write_bytes(b'unrelated file')
    check('--install', False)
    check('--uninstall', False)
    assert dst.read_bytes() == b'unrelated file'
    dst.unlink()
    with src.open('r+b') as f:
        f.write(b'XX')
    check('--install', False)
    assert not dst.exists()
    print('PASS: install, exact hash, reinstall, removal, source unchanged, collision and incompatible input')
