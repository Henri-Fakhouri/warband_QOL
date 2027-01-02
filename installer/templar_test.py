"""Exercise the actual installer in a disposable module: Templar, Rifle, and Warband QoL Camp submenu."""
import shutil, subprocess, sys, tempfile
from pathlib import Path
from templar import Reader, compile_recipe, sha, ITEMS, LEGACY_BANNER

game = Path(sys.argv[1]).resolve()
source = game / 'Modules/Pendor Enhanced'
setup = Path(__file__).resolve().parents[1] / 'dist/WarbandQol.exe'


def apply(selection, failure=False, upgrade=""):
    code = """
$ErrorActionPreference='Stop'
$p=[Reflection.Assembly]::LoadFile($env:QA_SETUP).GetType('Package')
$d=$env:QA_GAME
$out=Join-Path $d 'mb_warband_wse2_x64_QoL_Tracker.exe'
$before=$p.GetMethod('Installed').Invoke($null,[string[]]@($out))
$m=[int]$env:QA_MASK
if($env:QA_UPGRADE -ne ''){
    $upgrade=$p.GetMethod('NeedsQolMenuUpgrade').Invoke($null,@($d,$m,0))
    if($upgrade -ne ($env:QA_UPGRADE -eq 'yes')){throw 'Wrong village upgrade state'}
}
if($m -eq 0){
    $p.GetMethod('Remove').Invoke($null,[string[]]@($d))
    if(Test-Path $out){throw 'remove'}
}else{
    $p.GetMethod('Apply').Invoke($null,@($d,$m))
    if($p.GetMethod('Installed').Invoke($null,[string[]]@($out)) -ne $m){throw 'mask'}
    if($before -ne $m -and $p.GetMethod('Previous').Invoke($null,[string[]]@($out)) -ne [Math]::Max(0,$before)){throw 'history'}
}
"""
    import os
    result = subprocess.run(
        ['powershell.exe', '-NoProfile', '-Command', code],
        env=dict(os.environ, QA_SETUP=str(setup), QA_GAME=str(folder), QA_MASK=str(selection), QA_UPGRADE=upgrade),
        capture_output=True, timeout=60,
    )
    assert bool(result.returncode) == failure, result.stderr.decode('utf-8', 'replace')


def check_price_loop(ops):
    # Evaluate the generated loop against mixed stacks. Removal changes subsequent indices.
    local = 1224979098644774912
    party = 648518346341351424
    prisoners = [(10, 4, False), (50, 1, True), (33, 3, False)]
    values = {local: 0, local+1: len(prisoners)}
    assert ops[2] == (7, [local+2, 0, local+1])
    for i in reversed(range(len(prisoners))):
        values[local+2] = i
        for op, args in ops[3:]:
            a = args[0] if args else None
            if op == 3:
                break
            if op == 1656:
                assert args[1] == party
                values[a] = prisoners[values[args[2]]]
            elif op == 2147485155:
                if values[a][2]:
                    break
            elif op == 1657:
                assert args[1] == party
                values[a] = prisoners[values[args[2]]][1]
            elif op == 2171:
                values[a] = values[args[1]][0]
            elif op == 1616:
                assert a == party and values[args[2]] == prisoners[i][1]
                prisoners.remove(values[args[1]])
            else:
                x = values.get(args[1], args[1])
                values[a] = {2105: int.__add__, 2107: int.__mul__, 2108: int.__floordiv__}[op](values[a], x)
    assert values[local] == 4 * 56 + 3 * 261
    assert prisoners == [(50, 1, True)]


def check_max_fiefs(cond_ops, apply_ops, qol_tag):
    # Full Warband statement interpreter for mno_qol_max_fiefs (condition + consequence).
    active_skills = [0,1,2,7,8,9,10,11,12,13,14,15,16,17,22,23,24,25,26,27,33,34,35,36]
    def make_troop(attr=10, skl=2, prof=50):
        return {'a': [attr]*4, 's': {k: skl for k in active_skills}, 'p': [prof]*7}
    troops = {
        0: make_troop(5, 1, 10),         # player (must never be touched)
        755: make_troop(63, 10, 699),    # town steward already maxed
        773: make_troop(63, 10, 699),    # castle steward missing one skill
        941: make_troop(12, 3, 80),      # village 1 elder via slot 293
        942: make_troop(9, 1, 40),       # village 2 elder via slot 25 fallback
        943: make_troop(11, 2, 60),      # enemy village elder (must never be touched)
    }
    troops[773]['s'][0] = 4  # Trade < 10 -> pending!
    parties = {
        22: {7: 0, 293: 755},            # player town (already maxed)
        40: {7: 0, 293: 773},            # player castle (needs Trade 4->10)
        80: {7: 0, 293: 941, 25: 941},   # player village 1
        81: {7: 0, 293: 0,   25: 942},   # player village 2 (fallback to slot 25)
        82: {7: 0, 293: 0,   25: 0},     # degenerate zero troop (must not touch player)
        83: {7: 50, 293: 943, 25: 943},  # enemy lord village
    }
    regs = {}
    jumped = []

    def eval_block(ops):
        vals = {}
        def get(x):
            if x in vals: return vals[x]
            if x in regs: return regs[x]
            if x >= (1 << 56): return x & ((1 << 56) - 1)
            return x
        def put(x, v):
            if (x >> 56) == 1: regs[x] = v
            else: vals[x] = v
        # Precompute matching try_end for each block opener (4, 6)
        stack, ends = [], {}
        for idx, (op, _) in enumerate(ops):
            if op in (4, 6): stack.append(idx)
            elif op == 3: ends[stack.pop()] = idx
        assert not stack
        def run(lo, hi):
            i = lo
            while i < hi:
                op, args = ops[i]
                if op == 4:
                    run(i + 1, ends[i])
                    i = ends[i] + 1
                elif op == 6:
                    var, a, b = args
                    for v in range(get(a), get(b)):
                        put(var, v)
                        run(i + 1, ends[i])
                    i = ends[i] + 1
                elif op == 2133: put(args[0], get(args[1])); i += 1
                elif op == 2105: put(args[0], get(args[0]) + get(args[1])); i += 1
                elif op == 2121: put(args[0], get(args[1]) - get(args[2])); i += 1
                elif op == 541:
                    if parties.get(get(args[0]), {}).get(get(args[1]), -1) != get(args[2]): return False
                    i += 1
                elif op == 521:
                    put(args[0], parties.get(get(args[1]), {}).get(get(args[2]), 0)); i += 1
                elif op == 32:
                    if not (get(args[0]) > get(args[1])): return False
                    i += 1
                elif op == 2147483680:
                    if get(args[0]) > get(args[1]): return False
                    i += 1
                elif op == 2147483678:
                    if get(args[0]) >= get(args[1]): return False
                    i += 1
                elif op == 2172:
                    put(args[0], troops[get(args[1])]['a'][get(args[2])]); i += 1
                elif op == 2170:
                    put(args[0], troops[get(args[2])]['s'][get(args[1])]); i += 1
                elif op == 2176:
                    put(args[0], troops[get(args[1])]['p'][get(args[2])]); i += 1
                elif op == 1520:
                    troops[get(args[0])]['a'][get(args[1])] += get(args[2]); i += 1
                elif op == 1521:
                    troops[get(args[0])]['s'][get(args[1])] += get(args[2]); i += 1
                elif op == 1523:
                    troops[get(args[0])]['p'][get(args[1])] += get(args[2]); i += 1
                elif op == 2060:
                    jumped.append(args[0]); i += 1
                else:
                    raise AssertionError(f'Unexpected op {op}')
            return True
        return run(0, len(ops))

    assert eval_block(cond_ops) is True
    assert regs[72057594037927997] == 4  # reg61 = 4 owned fiefs with valid elder/steward
    assert regs[72057594037927998] == 3  # reg62 = 3 pending (town 22 already maxed)
    assert eval_block(apply_ops) is True
    assert jumped == [qol_tag]
    for tid in (755, 773, 941, 942):
        assert troops[tid]['a'] == [63]*4, (tid, troops[tid]['a'])
        assert all(troops[tid]['s'][k] == 10 for k in active_skills), (tid, troops[tid]['s'])
        assert troops[tid]['p'] == [699]*7, (tid, troops[tid]['p'])
    # Player (0) and enemy village elder (943) must be completely untouched!
    assert troops[0] == make_troop(5, 1, 10)
    assert troops[943] == make_troop(11, 2, 60)
    # Re-evaluating condition now hides the button (0 pending)
    assert eval_block(cond_ops) is False


def inspect(expect_rifle=False):
    r = Reader((mod / 'Resource/qolt_order.brf').read_bytes())
    assert r.name() == 'rfver ' and r.num() == 1
    assert r.name() == 'texture' and r.num() == 4
    for _ in range(4):
        tex = r.name()
        assert r.num() == 0xaa000
        d = Reader((mod / 'Textures' / tex).read_bytes())
        assert d.read(4) == b'DDS ' and d.num() == 124
        d.num()
        n = d.num()
        assert n == d.num() and n in (512, 1024)
        assert len(d.getvalue()) == 128 + 4 * sum(4 ** i for i in range(n.bit_length()))
    assert r.name() == 'material' and r.num() == 4
    for _ in range(4):
        name = r.name()
        r.num()
        assert r.name().startswith('specular_shader') and name == r.name()
        for _ in range(4):
            ref = r.name()
            assert ref == 'none' or any((p / 'Textures' / (ref + '.dds')).exists() for p in (game, source))
        r.read(16)
    assert r.name() == 'mesh' and r.num() == 44
    data = r.getvalue()
    meshes = set()
    for _ in range(44):
        start = r.tell()
        name = r.name()
        assert name.startswith('qolt_') and name not in meshes
        meshes.add(name)
        part = Reader(data[start:])
        flags, mat, offset, n, rig, frames, vert, nv, face, nf, end = part.mesh(name)
        if name in ('qolt_surcoat', 'qolt_warhorse'):
            assert rig > 0
        import struct
        assert max(struct.unpack_from('<%dI' % (nf * 3), data, start + face + 4)) < nv
        for i in range(nv):
            assert struct.unpack_from('<I', data, start + vert + 4 + i * (41 if flags & 65536 else 28))[0] < n
        r.seek(start + end)
    assert r.name() == 'end' and not r.read()

    rows = items.read_bytes().splitlines()
    expected_item_count = b'1683' if expect_rifle else b'1681'
    assert rows[1] == expected_item_count, rows[1]
    assert sha(items.read_bytes().split(b' itm_qolt_great_helm ')[0].replace(
        expected_item_count + b'\r\n itm_no_item', b'1651\r\n itm_no_item'
    )) == 'c447d0bbdbac93608466651319df8849c1cde9fef8b45bea2248121f28ca8573'
    tail = [l.decode().split() for l in rows if l.startswith(b' itm_qolt_')]
    assert len(tail) == 30
    for i, (prefix, title) in enumerate(zip(('qolt','qolk','qolb'),('Crusader','Templar','TemplarBoss'))):
        data=(mod / ('Resource/'+prefix+'_order.brf')).read_bytes()
        for row,base in zip(tail[i*10:i*10+10],tail):
            assert row[1]==base[1].replace('Crusader',title)
            assert row[4]==base[4].replace('qolt',prefix) and row[4].encode() in data
            assert row[-17:]==base[-17:]
        assert (mod/'module.ini').read_bytes().count(('load_mod_resource = '+prefix+'_order').encode())==1
    for key in ('surcoat','shield','warhorse','lance'):
        colors=[(mod/'Textures'/(prefix+'_'+key+'.dds')).read_bytes() for prefix in ('qolt','qolk','qolb')]
        assert len(set(colors))==3 and len(set(map(len,colors)))==1
    lance, banner = tail[7], tail[9]
    assert lance[0] == 'itm_qolt_lance' and lance[-2:] == ['406','0']
    assert int(lance[-17]) & (1 << 31) and int(lance[-16]) == 27021597965549824
    assert banner[0] == 'itm_qolt_banner' and banner[-2:] == ['406','150']
    flags, caps = map(int,banner[-17:-15])
    assert flags & 255 == 4 and not flags & ((1 << 28) | (1 << 31))
    assert caps & 0xf00 == 0xf00 and caps & (1 << 52)  # thrust, overhead, both sides, horseback
    assert banner[-4] == '240' and banner[-6] == '100'
    for fields, definition in zip(tail, ITEMS):
        flags = int(fields[-17])
        assert fields[4] in meshes and flags & 4096 and not flags & 65536
        assert fields[-13:] == definition[-1].split() and fields[-12] == '0'
        assert int(fields[-8]) == (8 if fields[1] == 'Crusader_Warhorse' else 30)
        assert all(0 <= int(x) <= 1023 for x in fields[-2:])
    assert (mod / 'module.ini').read_bytes().count(b'load_mod_resource = qolt_order') == 1

    # Verify menu_camp has ONLY ONE Warband QoL submenu entry (13 + 1 = 14) and zero direct clutter!
    lines = menu.read_text('latin1').splitlines()
    assert int(lines[1].strip()) == 320, f"Expected 320 menus, got {lines[1]}"
    camp_idx = next(i for i, s in enumerate(lines) if s.startswith('menu_camp '))
    assert lines[camp_idx].endswith(' 14') and lines[camp_idx + 1].count('mno_') == 14
    assert 'mno_qol_menu ' in lines[camp_idx + 1]
    assert 'mno_qolt_' not in lines[camp_idx + 1] and 'mno_qol_rifle_' not in lines[camp_idx + 1]

    # Verify dedicated menu_warband_qol submenu at tail (menu ID 319 -> tag 864691128455135551)
    qol_idx = next(i for i, s in enumerate(lines) if s.startswith('menu_warband_qol '))
    qol_tag = 864691128455135232 + 319
    camp_tag = 864691128455135232 + 27
    expected_sub_opts = 9 if expect_rifle else 6
    assert lines[qol_idx].endswith(f' {expected_sub_opts}'), lines[qol_idx]
    assert lines[qol_idx + 1].count('mno_') == expected_sub_opts
    assert f'1 2060 1 {qol_tag}' in lines[camp_idx + 1]

    tokens = iter(lines[qol_idx + 1].split())
    def operations():
        ops = []
        for _ in range(int(next(tokens))):
            op = int(next(tokens))
            ops.append((op, [int(next(tokens)) for _ in range(int(next(tokens)))]))
        return ops

    player = 360287970189639680
    ids = list(range(288230376151711744 + 1651, 288230376151711744 + 1661))
    if expect_rifle:
        assert next(tokens) == 'mno_qol_sell'
        preview = operations()
        assert 'reg60' in next(tokens)
        sale = operations()
        assert next(tokens) == '.'
        assert preview[:14] == sale[:14]
        assert [op for op, args in preview] == [2133,1651,7,1656,2147485155,1657,2171,2105,2107,2108,2107,2108,2107,2105,3,32,2133]
        assert [op for op,args in sale[14:]] == [1616,3,4,32,1,3,2060]
        check_price_loop(sale)
        assert sale[14][1][0] == 648518346341351424
        assert sale[-3][1][:2] == [936748722493063628,player]
        assert sale[-1][1] == [qol_tag]
        v = next(i for i,s in enumerate(lines) if s.startswith('menu_recruit_volunteers '))
        assert lines[v].count('2107 2 1224979098644774913 4 ') == 1
        assert '  3 501 3 144115188075856143 93 72057594037927941 1 1 936748722493063621 ' in lines[v+1]
        assert next(tokens) == 'mno_qol_max_fiefs'
        mf_cond = operations()
        mf_label = next(tokens)
        assert 'reg62' in mf_label and 'reg61' in mf_label
        mf_apply = operations()
        assert next(tokens) == '.'
        check_max_fiefs(mf_cond, mf_apply, qol_tag)
    for i,label in enumerate(('claim0','claim1','claim2','space')):
        assert next(tokens) == 'mno_qolt_' + label
        conditions = operations()
        next(tokens)
        actions = operations()
        assert next(tokens) == '.'
        assert len(conditions) == 2 and conditions[0] == (2167, [1224979098644774912, player])
        op, args = conditions[1]
        assert args == [conditions[0][1][0], 10] and op == (30 if label.startswith('claim') else 2147483678)
        if label.startswith('claim'):
            assert actions == [(1530, [player, x+10*i, 0]) for x in ids] + [(2060, [qol_tag])]
        else:
            assert actions == [(2040, [])]

    assert next(tokens)=='mno_qolt_ranks' and operations()==[]
    next(tokens)
    ranks=operations()
    assert next(tokens)=='.' and ranks[-1]==(2060,[qol_tag])
    for i,troop in enumerate((347,1166,404,1167)):
        block=ranks[20*i:20*i+20]
        assert block[0][1][1]==(5<<56)+troop
        assert [x[0] for x in block]==[1540,6,1541]+[4,30,2147483678,1542,2105,1543,1544,3]*2+[3]
        for j in (3,11):
            start=block[j+1][1][1]
            assert block[j+2][1][1]==start+10
            assert start+block[j+4][1][1]==(1661 if i<2 else 1651)
    if expect_rifle:
        itm_r = 288230376151711744 + 1681
        assert next(tokens) == 'mno_qol_rifle_claim'
        r_cond = operations()
        next(tokens)
        r_act = operations()
        assert next(tokens) == '.'
        assert r_cond[-1] == (30, [1224979098644774912, 1])
        assert r_act == [(1530, [player, itm_r, 0]), (2060, [qol_tag])]
        assert 'mno_qol_rifle_remove' not in lines[qol_idx + 1]

    assert next(tokens) == 'mno_qol_back'
    assert operations() == []
    next(tokens)
    assert operations() == [(2060, [camp_tag])]
    assert next(tokens) == '.'


with tempfile.TemporaryDirectory() as tmp:
    folder = Path(tmp)
    recipe = folder / 'recipe'
    compile_recipe(game, recipe)
    mod = folder / 'Modules/Pendor Enhanced'
    extra_files = ['module.ini', 'item_kinds1.txt', 'menus.txt', 'sounds.txt', 'particle_systems.txt', 'scripts.txt']
    for f in extra_files + [l.split()[1] for l in recipe.read_text().splitlines() if l.startswith('source ')]:
        (mod / f).parent.mkdir(exist_ok=True, parents=True)
        shutil.copyfile(source / f, mod / f)
    exe = 'mb_warband_wse2_x64.exe'
    shutil.copyfile(game / exe, folder / exe)
    items = mod / 'item_kinds1.txt'
    menu = mod / 'menus.txt'
    orig_menu_hash = sha(menu.read_bytes())

    # Integrity refusal on tampered items
    original = items.read_bytes()
    items.write_bytes(original + b'X')
    apply(2048, True)
    items.write_bytes(original)

    apply(32768)
    assert b'menu_warband_qol' not in menu.read_bytes()
    boosted = menu.read_bytes()
    start = boosted.index(b'menu_recruit_volunteers ')
    header = boosted[start:].splitlines()[0]
    multiplier = b'2107 2 1224979098644774913 4 '
    assert header.count(multiplier) == 1
    legacy = boosted[:start] + boosted[start:].replace(multiplier, multiplier[:-2] + b'2 ', 1)
    menu.write_bytes(legacy)
    apply(32768, upgrade='yes')
    assert menu.read_bytes() == boosted
    apply(32768, upgrade='no')
    assert menu.read_bytes() == boosted
    menu.write_bytes(legacy)
    apply(16384)
    assert b'2107 2 1224979098644774913 2 ' not in menu.read_bytes().split(b'menu_recruit_volunteers ')[1].splitlines()[0]
    assert b'mno_qol_sell' in menu.read_bytes()
    apply(1519)
    assert sha(menu.read_bytes()) == orig_menu_hash

    def migrate_banner(mask):
        updated = items.read_bytes()
        banner = next(line for line in updated.splitlines() if line.startswith(b' itm_qolt_banner '))
        legacy = updated.replace(banner, LEGACY_BANNER)
        assert legacy != updated
        items.write_bytes(legacy)
        apply(mask)
        assert items.read_bytes() == updated
        apply(mask)
        assert items.read_bytes() == updated

    # Templar alone -> submenu with Templar + Back
    apply(2048)
    inspect(expect_rifle=False)
    migrate_banner(2048)
    templar_files = [mod / 'Resource/qolt_order.brf', *mod.glob('Textures/qolt*.dds')]
    templar_hashes = [sha(p.read_bytes()) for p in templar_files]

    # Enable ALL 17 bits (131071 = Templar + Spartan Kick + Personal Hunting Rifle + Multi Hit + all QoL)
    apply(131071)
    inspect(expect_rifle=True)
    migrate_banner(131071)
    rifle = mod / 'Resource/warband_qol_rifle.brf'
    assert rifle.read_bytes() == (setup.parents[1] / 'assets/personal_rifle/Resource' / rifle.name).read_bytes()
    # Read the material independently of the asset generator. Warband expects four floats.
    reader = Reader(rifle.read_bytes())
    assert reader.name() == 'rfver ' and reader.num() == 1
    assert reader.name() == 'texture'
    for _ in range(reader.num()):
        reader.name()
        reader.num()
    assert reader.name() == 'material' and reader.num() == 1
    reader.name()
    reader.num()
    for _ in range(6):
        reader.name()
    reader.read(16)
    assert reader.name() == 'mesh' and reader.num() == 6
    assert (mod / 'Sounds/qol_spartan_kick.wav').exists()
    assert (mod / 'Sounds/qol_rifle_shot.wav').exists()

    # Disable both Templar and Rifle (keep Multi Hit + defaults = 1519) -> submenu cleanly removed!
    apply(1519)
    assert sha(menu.read_bytes()) == orig_menu_hash, "menus.txt should restore byte-for-byte when Templar & Rifle are off"
    assert b'menu_warband_qol' not in menu.read_bytes()
    assert b'mno_qol_menu' not in menu.read_bytes()

    # Re-enable ALL (131071) -> exact same IDs (1651..1660 Templar, 1681..1682 Rifle) & clean submenu!
    apply(131071)
    inspect(expect_rifle=True)

    # Uninstall -> removes submenu cleanly, reverts recognized edits, preserves save-compatible items & Templar assets
    apply(0)
    raw_menu = menu.read_bytes()
    assert b'menu_warband_qol' not in raw_menu and b'mno_qol_menu' not in raw_menu
    assert b'mno_qolt_' not in raw_menu and b'mno_qol_rifle_' not in raw_menu
    assert templar_hashes == [sha(p.read_bytes()) for p in templar_files]
    assert not (mod / 'Resource/warband_qol_rifle.brf').exists()
    assert not (mod / 'Sounds/qol_spartan_kick.wav').exists()
    assert sha((folder / exe).read_bytes()) == sha((game / exe).read_bytes())
    print('PASS: Templar + Rifle + Spartan Kick integration, Warband QoL Camp submenu, integrity refusal, save-compatible uninstall & byte-identical menu restore')

    # Install into an existing equipment save, remove, then re-enable without renumbering.
    def ids_now():
        return [r.split()[0] for r in items.read_bytes().splitlines() if r.startswith(b' itm_')]

    saber = 1 << 20
    old_ids = ids_now()
    # Legacy rifle installs could leave a single CRLF between the banner and rifle.
    items.write_bytes(items.read_bytes().replace(b'\r\n\r\n itm_personal_hunting_rifle ',b'\r\n itm_personal_hunting_rifle '))
    apply(131071 | saber)
    assert ids_now() == old_ids+[b'itm_qol_lightsaber', b'itm_qol_giant_bonk']
    saber_row = next(row for row in items.read_bytes().splitlines() if row.startswith(b' itm_qol_lightsaber '))
    assert saber_row.split()[-4] == b'240'
    flags, caps = saber_row.split()[6], saber_row.split()[7]
    assert int(flags) == 137579728900 and int(flags) & 255 == 4
    assert int(caps) == (8725730477215488 & ~0xff0000000)
    bonk = next(r.split() for r in items.read_bytes().splitlines() if r.startswith(b' itm_qol_giant_bonk '))
    assert bonk[6:-2] == saber_row.split()[6:-2] and bonk[-2:] == [b'762', b'762']
    choices = menu.read_bytes().split(b'menu_warband_qol ')[1].splitlines()
    assert int(choices[0].split()[-1]) == choices[1].count(b'mno_')
    tag = str((4 << 56) + len(old_ids) + 1).encode()
    assert choices[1].count(b'mno_qol_bonk_claim') == 1
    assert b'mno_qol_bonk_remove' not in choices[1]
    assert tag in choices[1].split(b'mno_qol_bonk_claim')[1].split(b'  . ')[0]
    assert (mod/'Textures/qol_giant_bonk.dds').read_bytes()[:4] == b'DDS '
    raw_brf = (mod/'Resource/qol_giant_bonk.brf').read_bytes()
    mesh = Reader(raw_brf[raw_brf.index(b'mesh')+8:])
    flags_mesh, material, start, count, *_ = mesh.mesh('qol_giant_bonk')
    assert material == 'qol_giant_bonk_oak'
    import struct
    mesh.seek(start+4)
    xs,ys,zs = zip(*(struct.unpack('<fff',mesh.read(12)) for _ in range(count)))
    assert min(ys)<-.69 and 2.39<max(ys)<2.41 and max(xs)-min(xs)>.9
    fixed = items.read_bytes()
    # Upgrade a pre-Bonk save where the saber is already registered.
    legacy_items = fixed.split(b' itm_qol_giant_bonk ')[0].replace(
        b'version 3\r\n%d\r\n'%len(ids_now()), b'version 3\r\n%d\r\n'%(len(ids_now())-1))
    items.write_bytes(legacy_items)
    apply(131071 | saber)
    assert items.read_bytes() == fixed
    for old_pair in (b'137443151875 9223635919670608127', b'137443151875 9223635954298781951'):
        legacy = fixed.replace(saber_row, saber_row.replace(flags + b' ' + caps, old_pair))
        assert legacy != fixed
        items.write_bytes(legacy)
        apply(131071 | saber)
        assert items.read_bytes() == fixed
    assert menu.read_bytes().count(b'mno_qol_saber_claim') == 1
    assert b'mno_qol_saber_remove' not in menu.read_bytes()
    assert str(288230376151711744+len(old_ids)).encode() in menu.read_bytes()
    assert (mod/'Textures/qol_arc_blade.dds').read_bytes()[:4]==b'DDS '
    mesh = Reader((mod/'Resource/qol_arc_blade.brf').read_bytes())
    mesh.seek(mesh.getvalue().index(b'mesh')+8)
    mesh = Reader(mesh.read())
    mesh.mesh('qol_arc_blade')
    mesh.mesh('qol_arc_blade.1')
    apply(131071 | saber)
    assert (mod/'module.ini').read_bytes().count(b'load_mod_resource = qol_arc_blade') == 1
    apply(2048)
    assert b'mno_qol_bonk' not in menu.read_bytes()
    assert b'mno_qol_saber' not in menu.read_bytes() and ids_now() == old_ids+[b'itm_qol_lightsaber', b'itm_qol_giant_bonk']
    apply(saber)
    assert menu.read_bytes().count(b'mno_qol_saber_claim') == 1
    apply(0)
    # Full removal also resets relation and construction toggles from the source module.
    assert menu.read_bytes() == raw_menu

    # Start with the saber, add the other equipment afterwards.
    for name in extra_files:
        shutil.copyfile(source/name,mod/name)
    apply(saber)
    assert ids_now()[1651:] == [b'itm_qol_lightsaber', b'itm_qol_giant_bonk']
    apply(saber | 8192)
    first_ids=ids_now()
    apply(saber | 8192 | 2048)
    assert (mod/'module.ini').read_bytes().count(b'load_mod_resource = qol_giant_bonk') == 1
    assert ids_now()[:len(first_ids)] == first_ids
    assert ids_now()[1655]==b'itm_qolt_great_helm'
    assert str(288230376151711744+1655).encode() in menu.read_bytes()
    apply(saber | 8192 | 2048)
    compile_recipe(folder,recipe)
    print('PASS: standalone lightsaber, radius, assets, menu, disable, re-enable, save IDs in both equipment orders')

    # Verify Fief relations to 99 (love) adds mno_qol_love_faction to Camp > Warband QoL and executes cleanly
    def set_love(mask, on):
        import os
        code = """
$ErrorActionPreference='Stop'
$p=[Reflection.Assembly]::LoadFile($env:QA_SETUP).GetType('Package')
$a=[object[]]@([string]$env:QA_GAME,0)
$m=[int]$p.GetMethod('MenuState',[type[]]@([string],[int].MakeByRefType())).Invoke($null,$a)
$target=if($env:QA_ON -eq '1'){ $m -bor 2 } else { $m -band (-bnot 2) }
$p.GetMethod('Change').Invoke($null,[object[]]@([string]$env:QA_GAME,[int]$env:QA_MASK,[int]$m,[int]$target))
"""
        r = subprocess.run(['powershell.exe', '-NoProfile', '-Command', code],
                           env=dict(os.environ, QA_SETUP=str(setup), QA_GAME=str(folder),
                                    QA_MASK=str(mask), QA_ON='1' if on else '0'),
                           capture_output=True, timeout=60)
        assert r.returncode == 0, r.stderr.decode('utf-8', 'replace')

    set_love(1519, True)
    m_lines = menu.read_text('latin1').splitlines()
    q_idx = next(i for i, s in enumerate(m_lines) if s.startswith('menu_warband_qol '))
    assert m_lines[q_idx].endswith(' 2') and 'mno_qol_love_faction' in m_lines[q_idx + 1]
    toks = iter(m_lines[q_idx + 1].split())
    def parse_ops():
        out = []
        for _ in range(int(next(toks))):
            op = int(next(toks))
            out.append((op, [int(next(toks)) for _ in range(int(next(toks)))]))
        return out
    assert next(toks) == 'mno_qol_love_faction'
    lf_cond = parse_ops()
    lf_label = next(toks)
    assert 'reg62' in lf_label and 'reg61' in lf_label
    lf_apply = parse_ops()
    assert next(toks) == '.'

    # Execute compiled bytecode for mno_qol_love_faction across owned, faction-vassal, unassigned, 100-rel, and enemy centers
    p_data = {
        22: {'fac': 14, 7: 0,  26: 15},   # player-owned town in player kingdom -> 99
        40: {'fac': 14, 7: 50, 26: 10},   # vassal-owned castle in player kingdom -> 99
        80: {'fac': 14, 7: -1, 26: 0},    # unassigned village in player kingdom -> 99
        81: {'fac': 14, 7: 51, 26: 100},  # vassal village already at 100 -> stays 100 (not pending)
        82: {'fac': 15, 7: 60, 26: 5},    # enemy kingdom village -> untouched!
    }
    regs = {}
    jumped = []
    def run_lf(ops, pk):
        vals = {}
        def get(x):
            if x == 144115188075856294: return pk
            if x in vals: return vals[x]
            if x in regs: return regs[x]
            if x >= (1 << 56): return x & ((1 << 56) - 1)
            return x
        def put(x, v):
            if (x >> 56) == 1: regs[x] = v
            else: vals[x] = v
        st, ends = [], {}
        for idx, (op, _) in enumerate(ops):
            if op in (4, 6): st.append(idx)
            elif op == 3: ends[st.pop()] = idx
        assert not st
        def ex(lo, hi):
            i = lo
            while i < hi:
                op, a = ops[i]
                if op == 4: ex(i + 1, ends[i]); i = ends[i] + 1
                elif op == 6:
                    var, x, y = a
                    for v in range(get(x), get(y)):
                        put(var, v); ex(i + 1, ends[i])
                    i = ends[i] + 1
                elif op == 2133: put(a[0], get(a[1])); i += 1
                elif op == 2105: put(a[0], get(a[0]) + get(a[1])); i += 1
                elif op == 541:
                    if p_data.get(get(a[0]), {}).get(get(a[1]), -99) != get(a[2]): return False
                    i += 1
                elif op == 521: put(a[0], p_data.get(get(a[1]), {}).get(get(a[2]), 0)); i += 1
                elif op == 501: p_data[get(a[0])][get(a[1])] = get(a[2]); i += 1
                elif op == 2204: put(a[0], p_data.get(get(a[1]), {}).get('fac', 0)); i += 1
                elif op == 31:
                    if get(a[0]) != get(a[1]): return False
                    i += 1
                elif op == 32:
                    if not (get(a[0]) > get(a[1])): return False
                    i += 1
                elif op == 2147483678:
                    if get(a[0]) >= get(a[1]): return False
                    i += 1
                elif op == 2060: jumped.append(a[0]); i += 1
                else: raise AssertionError(f'Unexpected op {op}')
            return True
        return ex(0, len(ops))

    assert run_lf(lf_cond, 14) is True
    assert regs[72057594037927997] == 4  # 4 centers in player faction (22, 40, 80, 81)
    assert regs[72057594037927998] == 3  # 3 pending (81 is already 100)
    assert run_lf(lf_apply, 14) is True
    assert p_data[22][26] == 99 and p_data[40][26] == 99 and p_data[80][26] == 99
    assert p_data[81][26] == 100  # never lowered!
    assert p_data[82][26] == 5    # enemy untouched!
    assert run_lf(lf_cond, 14) is False
    # Disabling love restores menus.txt cleanly without mno_qol_love_faction!
    set_love(1519, False)
    assert b'mno_qol_love_faction' not in menu.read_bytes() and b'menu_warband_qol' not in menu.read_bytes()
    print('PASS: mno_qol_love_faction bytecode simulator, faction/owned/vassal/enemy/100-cap guards, and clean toggle off')
