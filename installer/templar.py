"""Compile a local import recipe. No Pendor geometry or texture pixels in Setup."""
import math, struct, hashlib
from pathlib import Path
from io import BytesIO

def u(n):
    return struct.pack('<I', n)

def string(s):
    return u(len(s)) + s.encode('ascii')

def sha(b):
    return hashlib.sha256(b).hexdigest()

class Reader(BytesIO):
    def num(self):
        return struct.unpack('<I',self.read(4))[0]

    def name(self):
        return self.read(self.num()).decode('ascii')

    def vec(self, size):
        n = self.num()
        assert 0 <= n < 1000000
        self.seek(size*n, 1)
        return n

    def mesh(self, name):
        self.seek(self.getvalue().index(string(name))+4+len(name))
        flags = self.num()
        mat = self.name()
        start = self.tell()
        positions = self.vec(12)
        rig = self.num()
        for _ in range(rig):
            self.num()
            self.vec(8)
        frames = self.num()
        for _ in range(frames):
            self.num()
            self.vec(12)
            self.vec(12)
        vert = self.tell()
        nv = self.vec(41 if flags & 65536 else 28)
        face = self.tell()
        nf = self.vec(12)
        assert nv and nf and positions
        return flags, mat, start, positions, rig, frames, vert, nv, face, nf, self.tell()

# Order, module mesh, source BRF, base item, stats following modifier mask.
# Numeric damage uses the low byte, with 256 for pierce.
ITEMS = [
 ('Great_Helm','pa_pop_helmet_12_1cir','PegasusArmory_POP_helmmod','helmet_knight_helm','2.5 0 120 0 0 30 0 0 0 0 0 0 0'),
 ('Surcoat','surcoat_21','pop_surcoats','surcoat_over_mail_06','8 0 0 150 100 30 0 0 0 0 0 0 0'),
 ('Gauntlets','mail_mittens_L','wb_gloves','mail_mittens','0.5 0 0 30 0 30 0 0 0 0 0 0 0'),
 ('Chausses','mail_chausses_a','wb_boots','mail_chausses','1 0 0 0 100 30 0 0 0 0 0 0 0'),
 ('Shield','shield_heater_306','pop_shields','heater_shield_19','2 0 0 100 0 30 10000 120 54 29 0 0 0'),
 ('Longsword','lionsword3','PegasusArmory_POP','bastard_sword_a','1.5 0 0 0 0 30 30720 120 0 115 0 376 150'),
 ('Greatsword','hyren3','PegasusArmory_POP','sword_two_handed_b','2 0 0 0 0 30 45056 115 0 140 0 406 200'),
 ('Lance','lance_knight_short_wood1','FLC_equipment','great_lance','3.5 0 0 0 0 30 0 100 0 240 0 406 0'),
 ('Warhorse','caparisoned_horse_white','pop_horses','white_hunter','0 0 0 100 0 8 500 60 60 0 0 80 0'),
 # Keep the banner mesh and ID. Inherit native foot and mounted polearm slashes.
 ('Banner','lance_knight_short_wood1','FLC_equipment','hafted_blade_b','3.5 0 0 0 0 30 0 100 0 240 0 406 150'),
]
LEGACY_BANNER = b' itm_qolt_banner Templar_Banner Templar_Banner 1  qolt_banner 0  2251939538817028 27021597965549824 1 0 3.5 0 0 0 0 30 0 100 0 240 0 406 0'
ART = {
 'surcoat': ('pop_materials','surcoat_21'),
 'shield': ('pop_shields','shield_heater_snouz_19'),
 'warhorse': ('pop_horses','barded5aW'),
 'lance': ('FLC_equipment','PoP_Knight_Lances_FLC'),
}

def cloth(positions, nv, standard):
    """Two-sided rippled cloth, on the shaft's +Y axis, UV in unused atlas strip."""
    pos, verts, faces = bytearray(),bytearray(),bytearray()
    cols, rows = 16, 8
    for j in range(rows+1):
        for i in range(cols+1):
            t, v = i/cols, j/rows
            width = (.82 if standard else .48) * (1-.24*(1-abs(2*v-1))**2)
            height = .54 if standard else .26
            z = .011+t*width
            x = .035*math.sin(9*t+v)*t
            y = 2.08-height*v-.06*t*t
            # Cant the cloth so it is visible in the inventory as well as in profile.
            c, s = .6, .8
            pos.extend(struct.pack('<3f',c*x+s*z,y,c*z-s*x))
            k = j*(cols+1)+i
            for sign in [1,-1]:
                verts.extend(struct.pack('<II3f3fB2f',positions+k,0xffffffff,sign*c,0,-sign*s,s,0,c,
                                         int(sign<0),.01+.28*t,.98-.45*v))
            if i and j:
                a = nv+2*k
                b = a-2*(cols+1)
                for tri in [(b-2,b,a),(b-2,a,a-2)]:
                    faces.extend(struct.pack('<6I',*tri,*(x+1 for x in reversed(tri))))
    return pos,verts,faces

def compile_recipe(game, dest):
    module = game/'Modules/Pendor Enhanced'
    items = (module/'item_kinds1.txt').read_bytes()
    ini = (module/'module.ini').read_bytes()
    # Allow reproducible builds from a previously registered module.
    for name in (b'qol_giant_bonk', b'qol_arc_blade', b'warband_qol_rifle', b'qolt_order', b'qolk_order', b'qolb_order'):
        ini = ini.replace(b'\r\nload_mod_resource = '+name+b'\r\n',b'')
    original=items
    rows=[l for l in items.splitlines() if l.startswith(b' itm_')]
    if len(rows)>1651:
        assert int(items.splitlines()[1])==len(rows)
        items=items[:items.index(rows[1651])]
        items=items.replace(b'version 3\r\n%d\r\n'%len(rows),b'version 3\r\n1651\r\n')
    assert sha(items)=='c447d0bbdbac93608466651319df8849c1cde9fef8b45bea2248121f28ca8573'
    assert sha(ini)=='4ff7ce4f8fec9cb35f18692a52aac0ce77b2b5859c5743cd9b9866f45081ce0b'
    rows = {r.split()[0]:r.split() for r in items.decode('latin1').splitlines() if r.startswith(' itm_')}
    assert sum(line.startswith(b' itm_') for line in items.splitlines())==1651
    recipe, sources, meshes, text = [], {}, [], []
    def source(path):
        if path not in sources:
            sources[path]=(module/path).read_bytes()
            recipe.append('source '+path+' '+sha(sources[path]))
        return sources[path]
    def literal(b):
        recipe.append('hex '+b.hex())
    def copy(path,start,end,scale=1):
        recipe.append(f'copy {path} {start} {end-start} {scale}')
    def brf(f):
        return 'Resource/'+f+'.brf'
    def add(key, f, old, new):
        path=brf(f)
        data=source(path)
        assert string(old) in data
        for suffix in ['']+['.lod'+str(i) for i in range(1,7)]:
            if string(old+suffix) not in data:
                continue
            r=Reader(data)
            flags,mat,start,np,rig,frames,vert,nv,face,nf,end=r.mesh(old+suffix)
            if key in ['surcoat','warhorse']:
                assert rig
            meshes.append((new+suffix,key,path,flags,mat,start,np,rig,frames,vert,nv,face,nf,end))
    for label,old,f,base,stats in ITEMS:
        key=label.lower()
        new='qolt_'+key
        if key=='gauntlets':
            add(key,f,'mail_mittens_R',new+'_R')
            new+='_L'
        add(key,f,old,new)
        names='1  '+new+' 0'
        if key=='longsword':
            add(key,f,old+'_scabbard',new+'_scabbard')
            names='2  '+new+' 0  '+new+'_scabbard 3458764513820540928'
        row=rows['itm_'+base]
        idx=4+2*int(row[3])
        flags=(int(row[idx]) & ~65536) | 4096
        if key in ('shield','greatsword','longsword','banner','lance'):
            flags |= 1<<37  # itp_no_pick_up_from_ground
        text.append(f' itm_qolt_{key} Templar_{label} Templar_{label} {names}  {flags} {row[idx+1]} 1 0 {stats}\n 0\n0\n\n')
    if b' itm_qolt_great_helm ' in original:
        tail = ''.join(text).replace('\n','\r\n').encode('ascii')
        banner = next(line for line in tail.splitlines() if line.startswith(b' itm_qolt_banner '))
        original=original.replace(b' Crusader_',b' Templar_')
        assert tail.rstrip(b'\r\n')+b'\r\n' in original or tail.replace(banner, LEGACY_BANNER).rstrip(b'\r\n')+b'\r\n' in original
    literal(string('rfver ')+u(1)+string('texture')+u(len(ART)))
    for key in ART:
        literal(string('qolt_'+key+'.dds')+u(0xaa000))
    literal(string('material')+u(len(ART)))
    for key,(f,mat) in ART.items():
        path=brf(f)
        r=Reader(source(path))
        r.seek(r.getvalue().index(string(mat))+len(mat)+4)
        head=r.tell()
        r.num()
        shader=r.name()
        mid=r.tell()
        diffuse=r.name()
        tail=r.tell()
        maps=[r.name() for _ in range(4)]
        print(key,shader,diffuse,maps)
        literal(string('qolt_'+key))
        copy(path,head,mid)
        literal(string('qolt_'+key))
        copy(path,tail,r.tell()+16)
        dds='Textures/'+diffuse+'.dds'
        assert source(dds)[84:88]==b'DXT1'
        recipe.append('paint '+key+' '+dds)
    literal(string('mesh')+u(len(meshes)))
    for name,key,path,flags,mat,start,np,rig,frames,vert,nv,face,nf,end in meshes:
        art='lance' if key=='banner' else key
        material='qolt_'+art if art in ART else mat
        literal(string(name)+u(flags)+string(material))
        if art=='lance':
            assert not rig and not frames and flags&65536
            p,v,t=cloth(np,nv,key=='banner')
            literal(u(np+len(p)//12))
            copy(path,start+4,start+4+12*np)
            literal(p+u(0)+u(0)+u(nv+len(v)//41))
            copy(path,vert+4,face)
            literal(v+u(nf+len(t)//12))
            copy(path,face+4,end)
            literal(t)
        elif key=='greatsword':
            assert not rig and not frames
            copy(path,start,start+4)
            copy(path,start+4,start+4+12*np,140/131)
            copy(path,start+4+12*np,vert+4)
        elif art in ART:
            copy(path,start,end)
        else:
            copy(path,start,vert+4)
        if art not in ART:
            # Vertex colors darken shared metal without modifying the module's materials.
            recipe.append(f'metal {path} {vert+4} {nv} {41 if flags & 65536 else 28}')
            copy(path,face,end)
    literal(string('end'))
    dest.write_text('\n'.join(recipe)+'\nitems\n'+''.join(text),encoding='ascii',newline='\n')
    print(len(meshes),'meshes including LODs')
if __name__=='__main__':
    import sys
    compile_recipe(Path(sys.argv[1]),Path(sys.argv[2]))
