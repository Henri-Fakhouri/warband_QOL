"""End-to-end tests. Only modify a temporary game folder."""
from pathlib import Path
from package import ROOT,DIST
import sys,hashlib,subprocess,tempfile,shutil
stock='mb_warband_wse2_x64.exe'
output='mb_warband_wse2_x64_QoL_Portable.exe'
def check(cmd,ok=True):
    r=subprocess.run([str(DIST/'WarbandQoL-Setup.exe'),cmd,str(game)],timeout=30)
    assert r.returncode==(0 if ok else 1),(cmd,r.returncode)
def sha(f):return hashlib.sha256(f.read_bytes()).hexdigest()
with tempfile.TemporaryDirectory(prefix='Warband QoL ') as tmp:
    game=Path(tmp)
    src=game/stock
    dst=game/output
    check('--install',False)
    shutil.copyfile(Path(sys.argv[1])/stock,src)
    initial=sha(src)
    check('--verify')
    check('--install')
    assert sha(dst)=='9a085f8965c876a050924caef2ad9c6906a4babc1770b239c403a0ca6258bf21'
    check('--install')
    check('--uninstall')
    assert not dst.exists() and sha(src)==initial
    dst.write_bytes(b'unrelated file')
    check('--install',False)
    check('--uninstall',False)
    assert dst.read_bytes()==b'unrelated file'
    dst.unlink()
    with src.open('r+b') as f:f.write(b'XX')
    check('--install',False)
    assert not dst.exists()
    print('PASS: install, exact hash, reinstall, removal, source unchanged, collision and incompatible input')
