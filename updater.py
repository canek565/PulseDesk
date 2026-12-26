"""User-local releases. Do not modify distribution-managed installations."""
import hashlib, json, os, re, tempfile, urllib.request, zipfile, shutil, sys, subprocess
from pathlib import Path

VERSION='1.2.0'
ROOT=Path.home()/'.local/share/pulsedesk'
BASE='https://github.com/canek565/PulseDesk/releases/download/'
FILES=('pulsedesk.py','monitor.py','tray.py','languages.py','timeline.py','updater.py')
def supported():
    return Path(__file__).resolve().is_relative_to(ROOT.resolve()) if sys.version_info>=(3,9) else ROOT in Path(__file__).resolve().parents

def version(tag):
    if not re.fullmatch(r'v\d+\.\d+\.\d+',tag):raise ValueError(tag)
    return tuple(map(int,tag[1:].split('.')))

def activate(folder):
    with tempfile.TemporaryDirectory(dir=ROOT) as tmp:
        link=Path(tmp)/'current'
        link.symlink_to(folder.resolve(),target_is_directory=True)
        os.replace(link,ROOT/'current')

def install(tag,progress):
    if not supported() or version(tag)<=version('v'+VERSION):raise ValueError(tag)
    base=BASE+tag+'/'
    with urllib.request.urlopen(base+'update.json',timeout=15) as response:
        meta=json.loads(response.read(4096))
    size=meta['size']
    if meta['version']!=tag or not 1<=size<=4000000:raise ValueError('Invalid release')
    releases=ROOT/'releases'
    releases.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=releases) as tmp:
        archive=Path(tmp)/'update.zip'
        digest=hashlib.sha256()
        with urllib.request.urlopen(base+'PulseDesk-linux.zip',timeout=25) as r, archive.open('wb') as out:
            while True:
                part=r.read(16384)
                if not part:break
                out.write(part)
                if out.tell()>size:raise ValueError('Invalid size')
                digest.update(part)
                progress(.9*out.tell()/size)
        if archive.stat().st_size!=size or digest.hexdigest()!=meta['sha256']:raise ValueError('SHA-256 mismatch')
        folder=Path(tempfile.mkdtemp(prefix=tag+'-',dir=releases))
        try:
            with zipfile.ZipFile(archive) as z:
                if sorted(z.namelist())!=sorted(FILES):raise ValueError('Invalid files')
                for name in FILES:
                    if z.getinfo(name).file_size>1000000:raise ValueError(name)
                    content=z.read(name)
                    compile(content,name,'exec')
                    (folder/name).write_bytes(content)
            subprocess.run([sys.executable,'-c','import pulsedesk, timeline, tray, updater; assert updater.VERSION=='+repr(tag[1:])],cwd=folder,check=True,timeout=10)
            activate(folder)
        except Exception:
            shutil.rmtree(folder)
            raise
    progress(1.)
    return folder
