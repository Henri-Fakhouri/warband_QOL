"""Build the portable Windows installer from the user's own stock WSE2."""
from pathlib import Path
import hashlib, os, struct, subprocess, sys, tempfile
ROOT=Path(__file__).resolve().parents[1]
ENGINE=ROOT/'engine'/'personal2'
DIST=ROOT/'dist'
def delta(original,result):
    # Store only changed runs and our appended sections. No original byte ranges.
    i=0
    while i<len(original):
        if original[i]==result[i]:
            i+=1
            continue
        start=i
        while i<len(original) and original[i]!=result[i]:
            i+=1
        yield start,result[start:i]
    for start in range(len(original),len(result),4096):
        yield start,result[start:start+4096]
def compile_setup(game):
    subprocess.run([sys.executable,str(ENGINE/'build.py')],cwd=game,check=True)
    src=(game/'mb_warband_wse2_x64.exe').read_bytes()
    out=(ENGINE/'mb_warband_wse2_x64_QoL_Tracker.exe').read_bytes()
    if hashlib.sha256(out).hexdigest()!='a27a57fee1d1170c8c7613aafbaf2aa5e362f790a63666c6570e806e909482ac':
        raise ValueError('Tracker did not reproduce the tested build')
    compiler=Path(os.environ['WINDIR'])/'Microsoft.NET'/'Framework64'/'v4.0.30319'/'csc.exe'
    DIST.mkdir(exist_ok=True)
    exe=DIST/'WarbandQoL-Setup.exe'
    kick_wav=ROOT/'assets'/'spartan_kick'/'Sounds'/'qol_spartan_kick.wav'
    if not kick_wav.exists():
        raise FileNotFoundError(f'Missing Spartan Kick WAV asset: {kick_wav}')
    with tempfile.TemporaryDirectory() as work:
        from templar import compile_recipe
        compile_recipe(game,Path(work)/'order')
        (Path(work)/'spartan_kick.wav').write_bytes(kick_wav.read_bytes())
        patch=Path(work)/'qol.delta'
        with patch.open('wb') as f:
            for offset,block in delta(src,out):
                f.write(struct.pack('<II',offset,len(block))+block)
        subprocess.run([str(compiler),'/nologo','/target:winexe','/platform:x64','/optimize+',
                        '/resource:order,order','/resource:spartan_kick.wav,spartan_kick.wav','/resource:qol.delta,qol.delta',
                        '/out:'+str(exe),
                        str(ROOT/'installer'/'Order.cs'),
                        str(ROOT/'installer'/'Heraldry.cs'),
                        str(ROOT/'installer'/'Spartan.cs'),
                        str(ROOT/'installer'/'Setup.cs')],cwd=work,check=True)
    digest=hashlib.sha256(exe.read_bytes()).hexdigest()
    (DIST/'SHA256SUMS').write_text(digest+'  '+exe.name+'\n',encoding='ascii')
    print(exe,digest)
if __name__=='__main__':
    compile_setup(Path(sys.argv[1]).resolve())
