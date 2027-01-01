"""Original 240 cm arc-blade polearm (saber-pike), machined haft and additive light fins for Warband."""
from math import cos, sin, tau
from struct import pack
from templar import u, string, Reader


def atlas():
    # 32-bit BGRA, single mip. Bands for the blade, enamel, brass and titanium.
    header = [124, 0x100f, 64, 64, 256, 0, 0] + [0]*11
    header += [32, 0x41, 0, 32, 0xff0000, 0xff00, 0xff, 0xff000000, 4096, 0, 0, 0, 0]
    out = bytearray(b"DDS " + pack("<31I", *header))
    for y in range(64):
        for x in range(64):
            t = (x+.5)/64
            colors = [(208,254,255), (20,31,45), (255,171,67), (152,188,207),
                      (8,16,24), (0,228,255), (0,106,255), (0,90,246)]
            r,g,b = colors[y//8]
            light = (1-t)**3 if y>=56 else 1
            if y//8 in (1,2,3,4):
                light = .42+.52*abs(cos(t*tau+.3))**8+.12*sin(t*tau)
            out.extend((int(b*light),int(g*light),int(r*light),255))
    return out


def mesh(name, material, glow=False):
    points, vertices, faces = [], [], []

    def vertex(x,y,z,nx,nz,s,t):
        i = len(points)
        points.append(pack("<3f",x,y,z))
        vertices.append(pack("<II3f3fB2f",i,0xffffffff,nx,0,nz,-nz,0,nx,0,s,t))
        return i

    def strip(a,b,c,d):
        faces.append(pack("<6I",a,b,c,a,c,d))

    def band(y0,y1,r0,r1,color):
        first = len(points)
        for k in range(25):
            t = k/24
            x,z = cos(tau*t),sin(tau*t)
            for y,r in ((y0,r0),(y1,r1)):
                vertex(x*r,y,z*r,x,z,t,(color+.5)/8)
            if k:
                j=first+2*k
                strip(j-2,j-1,j+1,j)

    if not glow:
        # Revolved polearm profile aligned with Templar Banner (-0.70..+2.40 m).
        # In BRF coordinates +Y points from the right hand (y=0) to the tip.
        profile = [
            (-.70,0,3),(-.66,.022,3),(-.62,.029,1),(-.60,.031,2),
            (-.58,.025,5),(-.565,.025,3),(-.55,.021,1),
            (-.43,.021,1),(-.42,.025,3),(-.40,.025,1),(-.39,.021,1),
            (-.25,.021,1),(-.24,.025,3),(-.22,.025,1),(-.21,.021,1),
            (-.18,.028,2),(-.16,.028,3),
        ]
        # Right-hand grip zone centered at y = 0.0 (-0.16..+0.14).
        for i in range(12):
            y = -.16+.025*i
            profile += [(y+.004,.027,3),(y+.020,.027,4),(y+.025,.024,1)]
        profile += [
            (.14,.028,2),(.16,.028,3),(.175,.021,1),
            (.29,.021,1),(.30,.025,3),(.31,.024,6),(.34,.024,6),(.35,.025,3),(.36,.021,1),
            (.46,.028,2),(.48,.028,3),
        ]
        # Left-hand forward polearm grip zone (+0.48..+0.78).
        for i in range(12):
            y = .48+.025*i
            profile += [(y+.004,.027,3),(y+.020,.027,4),(y+.025,.024,1)]
        # Emitter collar, focus shroud and 1.44 m glowing plasma glaive blade (+0.96..+2.40).
        profile += [
            (.78,.029,2),(.80,.029,3),(.81,.033,1),(.84,.033,3),
            (.845,.030,5),(.865,.030,5),(.872,.044,2),(.922,.045,1),
            (.930,.046,3),(.955,.026,5),(.960,.026,0),
            (2.365,.025,0),(2.388,.019,0),(2.40,0,0),
        ]
        for (y,r,_),(end,r2,c) in zip(profile,profile[1:]):
            band(y,end,r,r2,c)
    else:
        for i in range(8):
            x,z=cos(i*tau/8),sin(i*tau/8)
            a=len(points)
            for y,r in ((.94,.026),(1.02,.098),(2.33,.098),(2.40,.02)):
                for s in (0,1):
                    vertex(x*r*s,y,z*r*s,-z,x,s*.98+.01,.9375)
                j=len(points)-2
                if j>a:
                    strip(j-2,j,j+1,j-1)
                    strip(j-1,j+1,j,j-2)
    return (string(name)+u(196608)+string(material)+u(len(points))+b"".join(points)
            +u(0)+u(0)+u(len(vertices))+b"".join(vertices)+u(len(faces)*2)+b"".join(faces))


def make_assets(work):
    name = "qol_arc_blade"
    brf = string("rfver ")+u(1)+string("texture")+u(1)+string(name+".dds")+u(0xaa000)
    brf += string("material")+u(2)
    for mat, flags in [(name+"_core",0),(name+"_aura",0x6000200)]:
        brf += string(mat)+u(flags)+string("no_shade")+string(name)+string("none")*4+pack("<4f",1,0,0,0)
    brf += string("mesh")+u(2)+mesh(name,name+"_core")+mesh(name+".1",name+"_aura",True)+string("end")
    reader=Reader(brf)
    reader.seek(brf.index(string("mesh"))+12)
    for part in (name,name+".1"):
        assert reader.name()==part and reader.num()==196608
        reader.name()
        count=reader.vec(12)
        assert reader.num()==reader.num()==0
        assert reader.vec(41)==count
        assert reader.vec(12)>0
    assert reader.name()=="end" and not reader.read()
    (work/"saber.brf").write_bytes(brf)
    (work/"saber.dds").write_bytes(atlas())
