"""Original Giant Bonk polehammer. BRF +Y runs through the grip toward the head."""
from math import sin, cos, tau, hypot
from struct import pack
from templar import string, u

OAK, IRON, STEEL, BRASS, HIDE, RED, DARK, LIGHT = range(8)


def atlas():
    size = 256
    colors = [(153,85,42), (65,71,81), (161,166,171), (217,157,72),
              (75,39,26), (148,31,23), (36,33,33), (255,209,111)]
    header = [124,0x100f,size,size,size*4,0,0]+[0]*11
    header += [32,0x41,0,32,0xff0000,0xff00,0xff,0xff000000,4096,0,0,0,0]
    out = bytearray(b'DDS '+pack('<31I',*header))
    for y in range(size):
        band, row = divmod(y,32)
        for x in range(size):
            a = tau*x/size
            grain = ((x*139+y*97+x*y*67)%101-50)/650
            if band == OAK:
                grain += .14*sin(43*a+.6*sin(row*.15+3*a))+.09*sin(77*a)
                if x%16 < 2:
                    grain -= .38
            elif band in (HIDE,RED):
                grain += .10*sin(32*a+row)
            else:
                grain += .20*cos(4*a)**12+.07*sin(8*a)+.035*sin(row*2)
            shade = .91+grain-.28*(abs(row-15.5)/15.5)**5
            out.extend(max(0,min(255,round(c*shade))) for c in reversed(colors[band]))
            out.append(255)
    return out


def make_assets(work):
    name = 'qol_giant_bonk'
    points, vertices, faces = [], [], []

    def turn(profile, axis='y', center=(0,0,0), sides=16):
        # Rotate the shaft profile into the head or stud axis, preserving winding.
        def rotate(x,y,z):
            return {'x': (y,-x,z), 'y': (x,y,z), 'z': (x,-z,y)}[axis]
        for (lo,r,_),(hi,s,material) in zip(profile,profile[1:]):
            length = hypot(hi-lo,r-s)
            for k in range(sides+1):
                a = tau*k/sides
                x,z = cos(a),sin(a)
                normal = rotate(x*(hi-lo)/length,(r-s)/length,z*(hi-lo)/length)
                tangent = rotate(-z,0,x)
                j = len(points)
                for h,rad,v in [(lo,r,.09),(hi,s,.91)]:
                    pos = rotate(rad*x,h,rad*z)
                    points.append(pack('<3f',*(p+c for p,c in zip(pos,center))))
                    vertices.append(pack('<II3f3fB2f',len(vertices),0xffffffff,*normal,*tangent,0,
                                         (k/sides)*.992+.004,(material+v)/8))
                if k and r:
                    faces.append(pack('<3I',j-2,j-1,j))
                if k and s:
                    faces.append(pack('<3I',j,j-1,j+1))

    turn([(-.70,0,IRON),(-.68,.041,BRASS),(-.64,.046,IRON),(-.62,.041,BRASS),
          (-.60,.025,STEEL),(1.54,.034,OAK),(1.59,.055,BRASS),(1.89,.077,IRON),
          (1.93,.079,BRASS),(1.96,0,IRON)])
    for start in (-.18,.45):
        for i in range(12):
            h = start+i*.03
            turn([(h,.030,HIDE),(h+.006,.032,HIDE),(h+.028,.032,RED),(h+.030,.03,DARK)],sides=12)
    for h in (-.58,-.21,.18,.42,.81,1.35,1.48):
        turn([(h,.024,IRON),(h+.005,.038,BRASS),(h+.024,.038,IRON),(h+.03,.024,BRASS)])
    # Broad iron striking faces, brass hoops, longitudinal oak staves and blackened socket.
    mid = 2.15
    half = [(.0,.236,IRON),(.084,.236,IRON),(.093,.237,BRASS),(.102,.216,LIGHT),
            (.11,.204,IRON),(.288,.204,OAK),(.293,.219,BRASS),(.326,.219,IRON),
            (.333,.205,BRASS),(.348,.205,OAK),(.363,.239,IRON),(.382,.249,STEEL),
            (.394,.249,BRASS),(.444,.249,IRON),(.466,.232,STEEL),(.466,.191,STEEL),
            (.472,.185,IRON),(.472,0,STEEL)]
    left = [(-h,r,half[i+1][2] if i+1<len(half) else IRON)
            for i,(h,r,_) in reversed(list(enumerate(half)))]
    turn(left+half[1:],'x',(0,mid,0),24)
    for side in (-1,1):
        for i in range(12):
            angle = tau*i/12
            y,z = cos(angle),sin(angle)
            # Raised rivets on each striking plate.
            stud = [(.462,0,IRON),(.466,.014,IRON),(.473,.012,BRASS),(.477,0,LIGHT)]
            if side < 0:
                stud = [(-.477,0,IRON),(-.473,.012,LIGHT),(-.466,.014,BRASS),(-.462,0,IRON)]
            turn(stud,'x',(0,mid+.211*y,.211*z),8)
    # Octagonal gold bosses with red enamel centers on the two broad sides.
    turn([(-.266,0,IRON),(-.26,.041,RED),(-.254,.047,LIGHT),(-.254,.076,BRASS),
          (-.24,.088,IRON),(-.21,.088,BRASS),(.21,.088,IRON),(.24,.088,BRASS),
          (.254,.076,IRON),(.254,.047,BRASS),(.26,.041,LIGHT),(.266,0,RED)],'z',(0,mid,0),8)
    mat = name+'_oak'
    brf = string('rfver ')+u(1)+string('texture')+u(1)+string(name+'.dds')+u(0xaa000)
    brf += string('material')+u(1)+string(mat)+u(0)+string('simple_shader')+string(name)+string('none')*4+pack('<4f',1,0,0,0)
    brf += string('mesh')+u(1)+string(name)+u(196608)+string(mat)+u(len(points))+b''.join(points)
    brf += u(0)+u(0)+u(len(vertices))+b''.join(vertices)+u(len(faces))+b''.join(faces)+string('end')
    (work/'bonk.brf').write_bytes(brf)
    (work/'bonk.dds').write_bytes(atlas())
