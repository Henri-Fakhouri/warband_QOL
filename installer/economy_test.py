"""Verify Pendor economy settings through the packaged installer on disposable files."""
from pathlib import Path
import os
import shutil
import subprocess
import sys
import tempfile

SETUP = Path(__file__).resolve().parents[1] / 'dist/WarbandQol.exe'
SOURCE = Path(sys.argv[1]) / 'Modules/Pendor Enhanced'
FILES = ('scripts.txt', 'presentations.txt', 'triggers.txt')


def operations(line, skip):
    fields = line.split()[skip:]
    count, index = int(fields[0]), 1
    result = []
    for _ in range(count):
        size = int(fields[index + 1])
        result.append((int(fields[index]), *map(int, fields[index + 2:index + 2 + size])))
        index += size + 2
    assert index == len(fields)
    return result


def verify(before, after):
    for name, row, skip, position, local in [
        ('scripts.txt', 481, 0, 66, 1),
        ('presentations.txt', 251, 1, 474, 60),
    ]:
        old = operations(before[name].splitlines()[row], skip)
        new = operations(after[name].splitlines()[row], skip)
        subtotal = (17 << 56) + local
        assert old[position] == (2108, subtotal, 2)
        if name == 'presentations.txt':
            v5 = (17 << 56) + 5
            assert old[369] == (32, v5, 0)
            expected = old[:369] + [(32, v5, v5)] + old[370:position] + [(2107, subtotal, 3), (2108, subtotal, 20)] + old[position+1:]
            assert new == expected
        else:
            assert new == old[:position] + [(2107, subtotal, 3), (2108, subtotal, 20)] + old[position+1:]

    for row, floors in [(4, [3500]), (8, [4500, 4500, 4500, 6000, 8000])]:
        old = operations(before['triggers.txt'].splitlines()[row], 4)
        new = operations(after['triggers.txt'].splitlines()[row], 4)
        expected = []
        for op in old:
            if op[0] == 2147483678 and op[2] in floors:
                cash, floor = op[1], 3 * floors.pop(0)
                assert floor == 3 * op[2]
                expected.append((op[0], cash, floor))
            elif op[0] == 2136 and op[2] in (400, 500, 600, 2000):
                gift = op[1]
                expected.extend([(2136, gift, op[2]*3, op[3]*3), (2121, cash, floor, cash),
                                 (4,), (2147483678, gift, cash), (2133, gift, cash), (3,)])
            elif op[0] == 32 and op[2] in (15000, 40000):
                expected.append((32, op[1], 3*op[2]))
            else:
                expected.append(op)
        assert not floors and new == expected


with tempfile.TemporaryDirectory() as root:
    mod = Path(root) / 'Modules/Pendor Enhanced'
    mod.mkdir(parents=True)
    for name in FILES:
        shutil.copyfile(SOURCE / name, mod / name)

    def snapshot():
        return {name: (mod / name).read_bytes() for name in FILES}

    def change(previous, target):
        code = """
$ErrorActionPreference='Stop'
$p=[Reflection.Assembly]::LoadFile($env:QA_SETUP).GetType('Package')
$d=$env:QA_GAME
$p.GetMethod('SetModule',[Reflection.BindingFlags]'Static,NonPublic').Invoke($null,@($d,[int]$env:OLD_MASK,[int]$env:NEW_MASK))
$info=[object[]]@($d,0)
if($p.GetMethod('ModuleState').Invoke($null,$info) -ne [int]$env:NEW_MASK -or ($info[1] -band 1072) -ne 1072){throw 'Detection failed'}
"""
        subprocess.run(['powershell.exe', '-NoProfile', '-Command', code], check=True,
                       env=dict(os.environ, QA_SETUP=str(SETUP), QA_GAME=root,
                                OLD_MASK=str(previous), NEW_MASK=str(target)), timeout=30)

    original = snapshot()
    change(0, 1072)
    boosted = snapshot()
    verify(original, boosted)
    previous = 1072
    for target in (1072, 1024, 1040, 48, 16, 32, 0):
        change(previous, target)
        cur = snapshot()
        assert cur['scripts.txt'] == (boosted if target & 16 else original)['scripts.txt']
        assert cur['triggers.txt'] == (boosted if target & 32 else original)['triggers.txt']
        if (target & 1040) in (0, 1040):
            assert cur['presentations.txt'] == (boosted if target & 1040 else original)['presentations.txt']
        previous = target
    assert snapshot() == original
    print('PASS: player wages, budget report, no tax inefficiency, six merchant groups, independent settings and exact restore')
