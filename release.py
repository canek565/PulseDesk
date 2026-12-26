import json,hashlib,zipfile
from pathlib import Path
from updater import FILES,VERSION
dest=Path('../PulseDesk-linux.zip')
with zipfile.ZipFile(dest,'w',compression=zipfile.ZIP_DEFLATED) as archive:
    for name in FILES:archive.write(name)
Path('../update.json').write_text(json.dumps(dict(version='v'+VERSION,size=dest.stat().st_size,sha256=hashlib.sha256(dest.read_bytes()).hexdigest()))+'\n')
