"""End-to-end tests. Only modify a temporary game folder."""
from pathlib import Path
from package import ROOT, DIST
import sys, hashlib, subprocess, tempfile, shutil

stock = 'mb_warband_wse2_x64.exe'
output = 'mb_warband_wse2_x64_QoL_Tracker.exe'


def check(cmd, ok=True, module=None):
    r = subprocess.run([str(DIST / 'WarbandQol.exe'), cmd, str(game)] + ([module] if module else []), timeout=30)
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
    assert sha(dst) == '0e12e10d6e949dc60e49941a90e6dea2105fb9148c551af7b7c001f1599a1151'
    assert dst.read_bytes()[7571968 + 0xf05] == 129  # Bit 16 Exchange + Bit 23 SortInv on; Bits 17..22 off by default.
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
    native = game / "Modules" / "Native"
    native.mkdir(parents=True)
    (native / "module.ini").write_bytes(b"")
    check("--install", module="Native")
    profile = game / "mb_warband_wse2_x64_QoL_Native_SP.exe"
    assert profile.exists() and not dst.exists()
    image = profile.read_bytes()
    assert image[7571968 + 0xf02] == 0  # No quest, equipment, campaign or combat bits.
    assert image[7571968 + 0xf05] == 129  # Bit 16 Exchange + Bit 23 SortInv on; Bits 17..22 off by default.
    check("--install", module="Native")
    assert profile.read_bytes() == image
    check("--install", False, module="Pendor Enhanced")
    check("--uninstall", module="Native")
    assert not profile.exists() and list(native.iterdir()) == [native / "module.ini"]
    assert not (game / "Modules" / "Pendor Enhanced").exists()
    print("PASS: Native-only install, reinstall, unsupported module and removal")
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
