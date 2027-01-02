"""Exercise the packaged Pendor speed options using a clean Pendor Enhanced module."""
from pathlib import Path
import os
import shutil
import subprocess
import sys
import tempfile

setup = Path(__file__).resolve().parents[1] / 'dist/WarbandQol.exe'
source = Path(sys.argv[1]) / 'Modules/Pendor Enhanced'
files = ('scripts.txt', 'presentations.txt', 'menus.txt', 'simple_triggers.txt')
local = 17 << 56


def parse(tokens):
    count = int(next(tokens))
    return [(int(next(tokens)), *[int(next(tokens)) for _ in range(int(next(tokens)))])
            for _ in range(count)]


def verify(original, fast):
    for name in ('ladders', 'siege_tower'):
        def blocks(data):
            lines = data['menus.txt'].decode('latin1').splitlines()
            start = next(i for i, line in enumerate(lines) if line.startswith('menu_construct_'+name+' '))
            quote = iter(lines[start].split()[4:])
            confirm = iter(lines[start+1].split()[3:])
            result = parse(quote), parse(confirm)
            assert list(quote) == ['2'] and next(confirm) == '.'
            return result
        for index, (old, new) in enumerate(zip(blocks(original), blocks(fast))):
            dest = (1 << 56) + 4 if index == 0 else local + 1
            start = next(i for i, op in enumerate(old) if op[:2] == (2121, dest))
            end = start + (3 if name == 'ladders' else 2)
            assert new == old[:end] + [(2105, dest, 3), (2108, dest, 4)] + old[end:]
            for engineer in range(15):
                hours = new[start][2] - engineer
                for opcode, target, n in new[start+1:end+2]:
                    assert target == dest
                    hours = {2107: hours*n, 2108: hours//n, 2105: hours+n}[opcode]
                stock = (19-engineer)*2//3 if name == 'ladders' else (15-engineer)*6
                assert hours == (stock+3)//4 and hours >= 1

    def ops(data, file, row, skip):
        tokens = iter(data[file].splitlines()[row].split()[skip:])
        result = parse(tokens)
        assert not list(tokens)
        return result

    old, new = (ops(data, 'scripts.txt', 727, 0) for data in (original, fast))
    duration = local + 8
    assert old[37] == (2133, duration, 1000000) and old[38] == (5,)
    assert old[39] == (2108, duration, (2 << 56) + 1164)
    assert new == old[:40] + [(2108, duration, 4), (4,), (2147483678, duration, 1),
                              (2133, duration, 1), (3,)] + old[40:]
    old, new = (ops(data, 'simple_triggers.txt', 89, 1) for data in (original, fast))
    assert old[9] == (2105, local+2, 7)
    assert new == old[:9] + [(2105, local+2, 28), (2110, local+2, 1000)] + old[10:]
    old_esc, new_esc = (ops(data, 'simple_triggers.txt', 57, 1) for data in (original, fast))
    assert old_esc[14] == (2108, local+1, 2) and old_esc[20] == (2133, local+1, 5)
    assert new_esc == old_esc[:14] + [(2133, local+1, 0)] + old_esc[15:20] + [(2133, local+1, 0)] + old_esc[21:]


with tempfile.TemporaryDirectory() as root:
    mod = Path(root) / 'Modules/Pendor Enhanced'
    mod.mkdir(parents=True)
    for name in files:
        shutil.copyfile(source / name, mod / name)

    def snapshot():
        return {name: (mod / name).read_bytes() for name in files}

    def change(previous, target):
        code = """
$ErrorActionPreference='Stop'
$p=[Reflection.Assembly]::LoadFile($env:QA_SETUP).GetType('Package')
$d=$env:QA_GAME
$p.GetMethod('SetModule',[Reflection.BindingFlags]'Static,NonPublic').Invoke($null,@($d,[int]$env:OLD_MASK,[int]$env:NEW_MASK))
$info=[object[]]@($d,0)
if($p.GetMethod('ModuleState').Invoke($null,$info) -ne [int]$env:NEW_MASK){throw 'Detection failed'}
"""
        subprocess.run(['powershell.exe', '-NoProfile', '-Command', code], check=True,
                       env=dict(os.environ, QA_SETUP=str(setup), QA_GAME=root,
                                OLD_MASK=str(previous), NEW_MASK=str(target)), timeout=30)

    original = snapshot()
    change(0, 960)
    fast = snapshot()
    verify(original, fast)
    previous = 960
    for target in (960, 512, 768, 256, 64, 128, 144, 16, 464, 976, 0):
        change(previous, target)
        current = snapshot()
        for file, bit in [('menus.txt', 64), ('scripts.txt', 128)]:
            if file == 'scripts.txt' and target & 16:
                continue
            assert current[file] == (fast if target & bit else original)[file]
        if (target & 768) in (0, 768):
            assert current['simple_triggers.txt'] == (fast if target & 768 else original)['simple_triggers.txt']
        previous = target
    assert snapshot() == original
    print('PASS: siege estimates and timers for Engineering 0-14, staffed travel, reading, prisoner tower 0% escape, wage combinations and exact restore')
