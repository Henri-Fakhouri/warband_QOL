"""Package the verified unsigned distribution for manual installation."""
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

root = Path(__file__).resolve().parents[1]
dist = root / 'dist'
docs = root / 'docs' / 'nexus'
version = '1.1.0'
out = root / 'release' / 'nexus'
out.mkdir(parents=True, exist_ok=True)
exe = 'WarbandQol.exe'
files = {exe: (dist / exe).read_bytes()}
if (dist / 'SHA256SUMS').read_text().split() != [sha256(files[exe]).hexdigest(), exe]:
    raise ValueError('The installer does not match the tested checksum')
for name in ('README.txt', 'CREDITS.txt'):
    files[name] = (docs / name).read_text(encoding='utf-8-sig').replace('\n', '\r\n').encode()
if not files['README.txt'].startswith(f'Warband QoL v{version}\r\n'.encode()):
    raise ValueError('Update the player README for this release')
files['SHA256SUMS'] = ''.join(f'{sha256(data).hexdigest()}  {name}\n'
                              for name, data in files.items()).encode('ascii')
archive = out / f'WarbandQol-v{version}.zip'
with ZipFile(archive, 'w') as bundle:
    for name, data in files.items():
        info = ZipInfo(name, (2027, 1, 1, 0, 0, 0))
        info.create_system = 0
        info.external_attr = 0x20
        bundle.writestr(info, data, compress_type=ZIP_DEFLATED, compresslevel=9)
with TemporaryDirectory() as work, ZipFile(archive) as check:
    if check.namelist() != list(files) or check.testzip() is not None:
        raise ValueError('Unexpected archive contents')
    check.extractall(work)
    for name, data in files.items():
        if (Path(work) / name).read_bytes() != data:
            raise ValueError('Extraction failed for ' + name)
description = (docs / 'description.txt').read_text(encoding='utf-8-sig').strip()
credits = (docs / 'CREDITS.txt').read_text(encoding='utf-8-sig')
(out / 'Nexus-description.txt').write_text(description + '\n\n' + credits, encoding='utf-8')
print(archive, archive.stat().st_size, sha256(archive.read_bytes()).hexdigest())
