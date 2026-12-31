"""Exercise the actual installer in a disposable module, plus BRF and menu checks."""
import shutil, subprocess, sys, tempfile
from pathlib import Path
from templar import Reader, compile_recipe, sha, ITEMS

game=Path(sys.argv[1]).resolve()
source=game/'Modules/Pendor Enhanced'
setup=Path(__file__).resolve().parents[1]/'dist/WarbandQoL-Setup.exe'

def apply(selection, failure=False):
    code = """
$ErrorActionPreference='Stop'
$p=[Reflection.Assembly]::LoadFile($env:QA_SETUP).GetType('Package')
$d=$env:QA_GAME
$out=Join-Path $d 'mb_warband_wse2_x64_QoL_Tracker.exe'
$before=$p.GetMethod('Installed').Invoke($null,[string[]]@($out))
$m=[int]$env:QA_MASK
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
    result=subprocess.run(['powershell.exe','-NoProfile','-Command',code],
        env=dict(os.environ, QA_SETUP=str(setup), QA_GAME=str(folder), QA_MASK=str(selection)),
        capture_output=True,timeout=60)
    assert bool(result.returncode)==failure,result.stderr

def inspect():
    r=Reader((mod/'Resource/qolt_order.brf').read_bytes())
    assert r.name()=='rfver ' and r.num()==1
    assert r.name()=='texture' and r.num()==4
    for _ in range(4):
        tex=r.name()
        assert r.num()==0xaa000
        d=Reader((mod/'Textures'/tex).read_bytes())
        assert d.read(4)==b'DDS ' and d.num()==124
        d.num()
        n=d.num()
        assert n==d.num() and n in (512,1024)
        assert len(d.getvalue())==128+4*sum(4**i for i in range(n.bit_length()))
    assert r.name()=='material' and r.num()==4
    for _ in range(4):
        name=r.name()
        r.num()
        assert r.name().startswith('specular_shader') and name==r.name()
        for _ in range(4):
            ref=r.name()
            assert ref=='none' or any((p/'Textures'/(ref+'.dds')).exists() for p in (game,source))
        r.read(16)
    assert r.name()=='mesh' and r.num()==44
    data=r.getvalue()
    meshes=set()
    for _ in range(44):
        start=r.tell()
        name=r.name()
        assert name.startswith('qolt_') and name not in meshes
        meshes.add(name)
        part=Reader(data[start:])
        flags,mat,offset,n,rig,frames,vert,nv,face,nf,end=part.mesh(name)
        if name in ('qolt_surcoat','qolt_warhorse'):
            assert rig>0
        import struct
        assert max(struct.unpack_from('<%dI'%(nf*3),data,start+face+4))<nv
        for i in range(nv):
            assert struct.unpack_from('<I',data,start+vert+4+i*(41 if flags&65536 else 28))[0]<n
        r.seek(start+end)
    assert r.name()=='end' and not r.read()
    rows=items.read_bytes().splitlines()
    assert rows[1]==b'1661'
    assert sha(items.read_bytes().split(b' itm_qolt_great_helm ')[0].replace(b'1661\r\n itm_no_item',b'1651\r\n itm_no_item'))=='c447d0bbdbac93608466651319df8849c1cde9fef8b45bea2248121f28ca8573'
    tail=[l.decode().split() for l in rows if l.startswith(b' itm_qolt_')]
    assert len(tail)==10
    for fields,definition in zip(tail,ITEMS):
        flags=int(fields[-17])
        assert fields[4] in meshes and flags&4096 and not flags&65536
        assert fields[-13:]==definition[-1].split() and fields[-12]=='0'
        assert int(fields[-8])==(8 if fields[1]=='Templar_Warhorse' else 30)
        assert all(0<=int(x)<=1023 for x in fields[-2:])
    assert (mod/'module.ini').read_bytes().count(b'load_mod_resource = qolt_order')==1
    lines=menu.read_text('latin1').splitlines()
    index=next(i for i,s in enumerate(lines) if s.startswith('menu_camp '))
    assert lines[index].endswith(' 15') and lines[index+1].count('mno_')==15
    tokens=iter(lines[index+1].split())
    def operations():
        ops=[]
        for _ in range(int(next(tokens))):
            op=int(next(tokens))
            ops.append((op,[int(next(tokens)) for _ in range(int(next(tokens)))]))
        return ops
    player=360287970189639680
    ids=list(range(288230376151711744+1651,288230376151711744+1661))
    for label in ('claim','space'):
        assert next(tokens)=='mno_qolt_'+label
        conditions=operations()
        next(tokens)
        actions=operations()
        assert next(tokens)=='.'
        assert conditions[0]==(2147484195,[ids[0],799,314159])
        assert conditions[1:21:2]==[(2147483798,[i]) for i in ids]
        assert conditions[2:21:2]==[(2147483799,[player,i]) for i in ids]
        assert conditions[21][0]==2167 and conditions[21][1][1]==player
        op,args=conditions[22]
        assert args==[conditions[21][1][0],10] and op==(30 if label=='claim' else 2147483678)
        if label=='claim':
            assert actions==[(1530,[player,i,0]) for i in ids]+[(507,[ids[0],799,314159]),(2040,[])]
        else:
            assert actions==[(2040,[])]

with tempfile.TemporaryDirectory() as tmp:
    folder=Path(tmp)
    recipe=folder/'recipe'
    compile_recipe(game,recipe)
    mod=folder/'Modules/Pendor Enhanced'
    for f in ['module.ini','item_kinds1.txt','menus.txt']+[l.split()[1] for l in recipe.read_text().splitlines() if l.startswith('source ')]:
        (mod/f).parent.mkdir(exist_ok=True,parents=True)
        shutil.copyfile(source/f,mod/f)
    exe='mb_warband_wse2_x64.exe'
    shutil.copyfile(game/exe,folder/exe)
    items=mod/'item_kinds1.txt'
    menu=mod/'menus.txt'
    original=items.read_bytes()
    items.write_bytes(original+b'X')
    apply(2048,True)
    items.write_bytes(original)
    apply(2048)
    inspect()
    files=[items,mod/'module.ini',mod/'Resource/qolt_order.brf',*mod.glob('Textures/qolt*.dds')]
    hashes=[sha(p.read_bytes()) for p in files]
    apply(4095)
    apply(2047)
    assert b'mno_qolt_' not in menu.read_bytes()
    apply(4095)
    inspect()
    apply(0)
    assert b'mno_qolt_' not in menu.read_bytes()
    assert hashes==[sha(p.read_bytes()) for p in files]
    assert sha((folder/exe).read_bytes())==sha((game/exe).read_bytes())
    print('PASS: integrity refusal, standalone and combined settings, history, 44 meshes, maps, stats, claim guards, disable/re-enable, retained save dependencies')
