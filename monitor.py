import re
import os, pwd, time, json, sys, subprocess, signal
from pathlib import Path

def read(path):
    return Path(path).read_text(errors='replace')

def field(path,default=''):
    try:return read(path).strip()
    except OSError:return default

def query(args):
    try:return subprocess.check_output(args,timeout=1.5,text=True,stderr=subprocess.DEVNULL).strip()
    except (OSError,subprocess.SubprocessError):return ''

def graphics():
    cards=[p for p in sorted(Path('/sys/class/drm').glob('card*')) if p.name[4:].isdigit() and (p/'device/vendor').exists()]
    nv={}
    if any(field(p/'device/vendor')=='0x10de' for p in cards):
        for line in query(['nvidia-smi','--query-gpu=pci.bus_id,name,utilization.gpu,memory.used,memory.total,temperature.gpu','--format=csv,noheader,nounits']).splitlines():
            parts=line.split(', ')
            if len(parts)==6:nv[parts[0].lower()[-12:]]=parts[1:]
    result={}
    for p in cards:
        dev=p/'device'
        addr=dev.resolve().name
        vendor=field(dev/'vendor')
        name=query(['lspci','-s',addr]).split(': ')[-1].split(' (rev')[0] or p.name
        if '[' in name:name=name.split('[')[-1].split(']')[0]
        value=field(dev/'gpu_busy_percent')
        unit='%'
        details=''
        if addr in nv:
            name,value,used,total,temp=nv[addr]
            details=f'Видеопамять   {used} / {total} МиБ     Температура   {temp} °C'
        elif vendor=='0x8086':
            name='Intel '+(name[6:] if name.startswith('Intel ') else name)
            gt=p/'gt/gt0'
            freq=field(gt/'rps_act_freq_mhz') or field(p/'gt_cur_freq_mhz')
            if not value:value,unit=freq,'МГц'
            details='Встроенная графика' if addr.endswith('00:02.0') else 'Графика Intel'
            details+='     Частота   '+(freq or '—')+' МГц'
        elif field(dev/'mem_info_vram_total').isdigit():
            details='Видеопамять   %d / %d МиБ'%(int(field(dev/'mem_info_vram_used','0'))//2**20,int(field(dev/'mem_info_vram_total'))//2**20)
        try:value=float(value)
        except ValueError:value=None
        result[addr]=[name,value,unit,details]
    return result

def tcp_counters():
    try:
        raw=subprocess.check_output(['ss','-HtinpeO'],timeout=2,stderr=subprocess.DEVNULL,text=True,errors='replace')
    except (OSError,subprocess.SubprocessError):
        return None
    result={}
    for line in raw.splitlines():
        owner=re.search(r'pid=(\d+)',line)
        inode=re.search(r'\bino:(\d+)',line)
        if owner and inode:
            count=sum(int(x) for x in re.findall(r'\bbytes_(?:sent|received):(\d+)',line))
            result.setdefault(owner[1],{})[inode[1]]=count
    return result

def throughput(current,previous,seconds):
    rates={}
    for key,(disk,sockets) in current.items():
        before,old=previous.get(key,(None,None))
        readwrite=network=-1.
        if disk is not None and before is not None:
            readwrite=max(0,disk-before)/seconds/1e6
        if sockets is not None and old is not None:
            network=sum(max(0,n-old.get(k,0)) for k,n in sockets.items())*8/seconds/1e6
        rates[key]=[readwrite,network]
    return rates

def hardware():
    sensors={}
    for hw in sorted(Path('/sys/class/hwmon').glob('hwmon*')):
        chip=field(hw/'name',hw.name)
        for path in sorted(hw.glob('temp*_input')):
            value=field(path)
            if not value.lstrip('-').isdigit():continue
            label=field(path.with_name(path.name.replace('input','label')),path.stem.split('_')[0])
            t=int(value)/1000
            if 0<t<150:sensors[f'{chip} · {label} ({hw.name})']=t
    cores={}
    for line in read('/proc/stat').splitlines():
        name,*parts=line.split()
        if name.startswith('cpu') and name[3:].isdigit():
            ticks=list(map(int,parts[:8]))
            cores[name]=[sum(ticks),sum(ticks[3:5])]
    dmi=Path('/sys/class/dmi/id')
    specs=[' '.join(field(dmi/x) for x in keys) for keys in [('board_vendor','board_name'),('bios_vendor','bios_version','bios_date')]]
    return [sensors,cores,specs,os.uname().release]

def executable(pid,start):
    pid=int(pid)
    if read('/proc/%d/stat'%pid).rsplit(')',1)[1].split()[19]!=start:
        raise ProcessLookupError(pid)
    return os.readlink('/proc/%d/exe'%pid)

def toggle_startup(name,enabled):
    import tempfile
    if Path(name).name!=name or not name.endswith('.desktop'):raise ValueError(name)
    folder=Path(os.environ.get('XDG_CONFIG_HOME') or Path.home()/'.config')/'autostart'
    dest=folder/name
    if dest.is_symlink():raise ValueError('Symbolic link')
    source=dest if dest.exists() else Path('/etc/xdg/autostart')/name
    text=source.read_text()
    if '[Desktop Entry]' not in text:raise ValueError(name)
    lines=text.splitlines()
    i=lines.index('[Desktop Entry]')+1
    j=next((n for n in range(i,len(lines)) if lines[n].startswith('[')),len(lines))
    flags=['Hidden='+('false' if enabled=='1' else 'true')]
    if any(x.startswith('X-GNOME-Autostart-enabled=') for x in lines[i:j]):
        flags.append('X-GNOME-Autostart-enabled='+('true' if enabled=='1' else 'false'))
    lines[i:j]=flags+[x for x in lines[i:j] if not re.match(r'^(Hidden|X-GNOME-Autostart-enabled)\s*=',x)]
    folder.mkdir(parents=True,exist_ok=True)
    with tempfile.NamedTemporaryFile('w',dir=folder,delete=False) as tmp:
        tmp.write('\n'.join(lines)+'\n')
    os.chmod(tmp.name,source.stat().st_mode & 0o755)
    os.replace(tmp.name,dest)

def smart():
    records={}
    for block in re.split(r'(?m)^/org/freedesktop/UDisks2/',query(['udisksctl','dump']))[1:]:
        key,_,rest=block.partition(':')
        records[key]=dict(re.findall(r'(?m)^ +([A-Za-z]+):[ \t]+([^\n]+)',rest))
    result={}
    for key,fields in records.items():
        if not key.startswith('block_devices/'):continue
        drive=fields.get('Drive','').strip("' ").split('/UDisks2/')[-1]
        info=records.get(drive,{})
        if info.get('SmartEnabled')!='true':continue
        try:
            temp=float(info.get('SmartTemperature','0'))-273.15
            hours=int(info.get('SmartPowerOnSeconds','0'))//3600
            updated=int(info.get('SmartUpdated','0'))
            if updated:
                result[key.split('/')[-1]]=[round(temp) if temp>0 else None,hours,info.get('SmartFailing','unknown'),updated]
        except ValueError:continue
    return result

def gpu_tasks():
    try:
        out=subprocess.check_output(['nvidia-smi','pmon','-s','u','-c','2'],timeout=4,text=True,stderr=subprocess.DEVNULL)
    except (OSError,subprocess.SubprocessError):return {}
    values={}
    for line in out.splitlines():
        parts=line.split()
        if len(parts)>4 and parts[1].isdigit() and parts[3].isdigit():
            values[parts[1]]=max(values.get(parts[1],0),int(parts[3]))
    return values

def process_tree(pid,start):
    pid=int(pid)
    if pid<=1:raise ValueError('Protected PID')
    nodes={}
    for path in Path('/proc').glob('[0-9]*'):
        try:
            name,tail=read(path/'stat').rsplit(')',1)
            parts=tail.split()
            nodes[int(path.name)]=(int(parts[1]),parts[19],name.split('(',1)[1])
        except (OSError,ValueError,IndexError):continue
    if pid not in nodes or nodes[pid][1]!=start:raise ProcessLookupError(pid)
    todo=[pid]
    found=[]
    seen=set()
    while todo:
        current=todo.pop()
        if current in seen:continue
        seen.add(current)
        parent,stamp,name=nodes[current]
        found.append([current,stamp,name,parent])
        todo.extend(k for k,v in nodes.items() if v[0]==current)
    return found

def drm_stats():
    """One entry per DRM client. Driver counters measure cumulative busy ns."""
    clients={}
    for proc in Path('/proc').glob('[0-9]*'):
        try:
            if proc.stat().st_uid!=os.getuid():continue
            for fd in (proc/'fd').iterdir():
                try:
                    if not os.readlink(fd).startswith('/dev/dri/'):continue
                    text=field(proc/'fdinfo'/fd.name)
                    driver=re.search(r'drm-driver:\s+(\S+)',text)
                    client=re.search(r'drm-client-id:\s+(\d+)',text)
                    pci=re.search(r'drm-pdev:\s+(\S+)',text)
                    if not client or not driver or driver[1] not in ('amdgpu','i915','xe'):continue
                    key=(pci[1] if pci else os.readlink(fd))+':'+client[1]
                    if key in clients:continue
                    counters=dict(re.findall(r'(?m)^drm-(engine-[\w-]+|cycles-[\w-]+|total-cycles-[\w-]+):\s+(\d+)',text))
                    if counters:clients[key]=[proc.name,{k:int(v) for k,v in counters.items()}]
                except OSError:continue
        except OSError:continue
    return [time.monotonic(),clients]

def drm_load(before,after):
    result={}
    if not before:return result
    dt=(after[0]-before[0])*1e9
    if dt<=0:return result
    for key,(pid,now) in after[1].items():
        if key not in before[1] or before[1][key][0]!=pid:continue
        old=before[1][key][1]
        values=[]
        for k,v in now.items():
            if k not in old or old[k]>v:continue
            if k.startswith('engine-') and not k.startswith('engine-capacity-'):
                values.append((v-old[k])/dt/max(1,now.get(k.replace('engine-','engine-capacity-'),1)))
            elif k.startswith('cycles-') and 'total-'+k in old and 'total-'+k in now:
                total=now['total-'+k]-old['total-'+k]
                if total>0:values.append((v-old[k])/total)
        if values:result[pid]=min(100,result.get(pid,0)+100*max(values))
    return result

def fps_dir():
    return Path.home()/'.cache/pulsedesk/fps'

def fps_read():
    import csv
    files=[f for f in fps_dir().glob('*.csv') if not f.name.endswith('_summary.csv') and not f.is_symlink()]
    if not files:return ['',[],0]
    path=max(files,key=lambda p:p.stat().st_mtime)
    with path.open(errors='replace') as stream:
        rows=csv.reader(stream)
        for row in rows:
            if row and row[0].strip().lower()=='fps':break
        values=[]
        for row in rows:
            try:
                value=float(row[0])
                if 0<=value<100000:values.append(value)
            except (IndexError,ValueError):pass
            if len(values)>=36000:break
    return [path.stem,values[-600:],int(time.time()-path.stat().st_mtime)]

def fps_launch(command,launch):
    import shlex,shutil
    folder=fps_dir()
    folder.mkdir(mode=0o700,parents=True,exist_ok=True)
    env={'MANGOHUD':'1','MANGOHUD_CONFIG':f'fps_only,log_interval=250,log_duration=30,output_folder={folder}'}
    local=Path.home()/'.local/share/pulsedesk-mango'
    if not shutil.which('mangohud') and local.is_dir():
        env['XDG_DATA_DIRS']=str(local/'share')+':'+os.environ.get('XDG_DATA_DIRS','/usr/local/share:/usr/share')
        env['LD_LIBRARY_PATH']=str(local/'lib')+(':'+os.environ['LD_LIBRARY_PATH'] if os.environ.get('LD_LIBRARY_PATH') else '')
    if launch=='steam':return ' '.join(k+'='+shlex.quote(v) for k,v in env.items())+' %command%'
    args=shlex.split(command)
    if not args:raise ValueError('Vulkan command')
    subprocess.Popen(args,env={**os.environ,**env},start_new_session=True,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
    return True

def shortcut():
    import shutil
    desktop=os.environ.get('XDG_CURRENT_DESKTOP','').lower()
    command=str(Path.home()/'.local/bin/pulsedesk')
    if not Path(command).exists():command=shutil.which('pulsedesk') or 'flatpak run io.github.canek565.PulseDesk'
    if 'kde' in desktop:
        base=['busctl','--user','call','org.kde.kglobalaccel','/kglobalaccel','org.kde.KGlobalAccel']
        action='io.github.canek565.PulseDesk.desktop'
        state=query(base+['getGlobalShortcutsByKey','i','117440512'])
        if action in state:return 'OK'
        if state!='a(ssssssaiai) 0':return '⚠ Ctrl+Shift+Esc · KDE'
        folder=Path.home()/'.local/share/kglobalaccel'
        folder.mkdir(exist_ok=True,parents=True)
        dest=folder/action
        content='[Desktop Entry]\nType=Application\nName=PulseDesk\nIcon=io.github.canek565.PulseDesk\nExec='+command+'\nX-KDE-Shortcuts=Ctrl+Shift+Esc\n'
        if dest.exists() and dest.read_text()!=content:return '⚠ KDE'
        if not dest.exists():
            with dest.open('x') as out:out.write(content)
            dest.chmod(0o755)
        query(['kbuildsycoca6'])
        args=['4',action,'_launch','PulseDesk','PulseDesk']
        state=query(base+['getGlobalShortcutsByKey','i','117440512'])
        if state=='a(ssssssaiai) 0':
            query(base+['doRegister','as']+args)
            query(base+['setShortcut','asaiu']+args+['1','117440512','6'])
        return ('✓ ' if action in query(base+['getGlobalShortcutsByKey','i','117440512']) else '⚠ ')+'KDE · Ctrl+Shift+Esc'
    if 'gnome' in desktop:
        from gi.repository import Gio
        parent=Gio.Settings.new('org.gnome.settings-daemon.plugins.media-keys')
        paths=list(parent.get_strv('custom-keybindings'))
        path='/org/gnome/settings-daemon/plugins/media-keys/custom-keybindings/pulsedesk/'
        key='<Control><Shift>Escape'
        def matches(value):
            return value.lower().replace('<primary>','<control>') in ('<control><shift>escape','<shift><control>escape')
        schema='org.gnome.settings-daemon.plugins.media-keys.custom-keybinding'
        for other in paths:
            b=Gio.Settings.new_with_path(schema,other)
            if matches(b.get_string('binding')):return 'OK' if other==path else '⚠ GNOME'
        for name in ['org.gnome.desktop.wm.keybindings','org.gnome.shell.keybindings','org.gnome.mutter.keybindings','org.gnome.settings-daemon.plugins.media-keys']:
            if not Gio.SettingsSchemaSource.get_default().lookup(name,True):continue
            settings=Gio.Settings.new(name)
            for item in settings.list_keys():
                value=settings.get_value(item)
                if value.get_type_string()=='as' and any(matches(v) for v in value.unpack()):return '⚠ '+item
        b=Gio.Settings.new_with_path(schema,path)
        if path in paths:return '⚠ GNOME'
        b.set_string('name','PulseDesk')
        b.set_string('command',command)
        b.set_string('binding',key)
        parent.set_strv('custom-keybindings',paths+[path])
        Gio.Settings.sync()
        return 'GNOME · Ctrl+Shift+Esc'
    return '⚠ KDE / GNOME'

TASK_QML=r'''import QtQuick
import org.kde.taskmanager as TM
QtObject {
    property list<QtObject> objects: [
    TM.TasksModel { id: tasks; groupMode: TM.TasksModel.GroupDisabled },
    Instantiator {
        id: items
        model: tasks
        delegate: QtObject {
            required property var model
            property var record: model.IsWindow && !model.SkipTaskbar ? [model.AppPid, model.AppId, model.AppName] : null
        }
    },
    Timer {
        property string last: ""
        interval: 700; running: true; repeat: true
        onTriggered: {
            let result = []
            for(let i=0;i<items.count;i++) {
                let obj=items.objectAt(i)
                if(obj && obj.record) result.push(obj.record)
            }
            let data=JSON.stringify(result)
            if(data!==last) {last=data; console.warn("PULSEWINDOWS"+data)}
        }
    }
    ]
}
'''
def window_info(pid,appid,label):
    """Resolve Steam metadata from the running game, without reading window titles."""
    import base64
    title=label or appid
    icon=''
    game=False
    for link in ('exe','cwd'):
        try:path=Path(os.readlink('/proc/%d/%s'%(int(pid),link)))
        except OSError:continue
        if '/steamapps/common/' not in str(path):continue
        root,relative=str(path).split('/steamapps/common/',1)
        folder=relative.split('/')[0]
        for manifest in (Path(root)/'steamapps').glob('appmanifest_*.acf'):
            content=field(manifest)
            if not re.search(r'"installdir"\s+"'+re.escape(folder)+'"',content,re.I):continue
            name=re.search(r'"name"\s+"([^"]+)"',content,re.I)
            if not name:continue
            title=name[1]
            game=True
            num=manifest.stem.split('_')[-1]
            for steam in (Path.home()/'.local/share/Steam',Path.home()/'.var/app/com.valvesoftware.Steam/data/Steam'):
                for item in (steam/'appcache/librarycache'/num).glob('*.jpg'):
                    try:
                        if item.stat().st_size<16000:
                            icon=base64.b64encode(item.read_bytes()).decode()
                            break
                    except OSError:continue
                if icon:break
            launcher=0
            try:
                parent=int(read('/proc/%d/stat'%pid).rsplit(')',1)[1].split()[1])
                if field('/proc/%d/comm'%parent).endswith('.sh') and os.readlink('/proc/%d/cwd'%parent).startswith(root+'/steamapps/common/'+folder+'/'):
                    launcher=parent
            except (OSError,IndexError,ValueError):pass
            return [title,icon,game,launcher]
    return [title,icon,game,0]

def window_stream():
    import tempfile,shutil,select
    qml=shutil.which('qml6') or shutil.which('qml')
    if not qml:return
    with tempfile.TemporaryDirectory() as tmp:
        path=Path(tmp)/'tasks.qml'
        path.write_text(TASK_QML)
        proc=subprocess.Popen([qml,str(path)],stderr=subprocess.PIPE,stdout=subprocess.DEVNULL,
            env={**os.environ,'QT_FORCE_STDERR_LOGGING':'1','QT_LOGGING_RULES':'qml.warning=true','QT_MESSAGE_PATTERN':'%{message}'})
        cache={}
        try:
            while proc.poll() is None:
                ready=select.select([proc.stderr,sys.stdin],[],[],3)[0]
                if sys.stdin in ready:break
                if proc.stderr not in ready:continue
                line=proc.stderr.readline().decode(errors='replace')
                if 'PULSEWINDOWS' not in line:continue
                windows=json.loads(line.split('PULSEWINDOWS',1)[1])
                active={}
                for pid,appid,label in windows:
                    if not pid or pid<1:continue
                    key=(pid,appid,label)
                    if key not in cache:cache[key]=window_info(*key)
                    active[key]=cache[key]
                print(json.dumps([[k[0],k[1],*v] for k,v in active.items()]),flush=True)
                cache=active
        finally:
            proc.terminate()
            proc.wait()

def latest():
    import urllib.request
    request=urllib.request.Request(f'https://github.com/canek565/PulseDesk/releases/latest?check={int(time.time())}',method='HEAD')
    with urllib.request.urlopen(request,timeout=8) as response:
        tag=response.geturl().rsplit('/',1)[-1]
    if not re.fullmatch(r'v\d+\.\d+\.\d+',tag):raise ValueError(tag)
    return tag

def sample():
    cpu=list(map(int,read('/proc/stat').splitlines()[0].split()[1:9]))
    mem={k:int(v.split()[0]) for k,v in (line.split(':') for line in read('/proc/meminfo').splitlines())}
    net=[0,0]
    for line in read('/proc/net/dev').splitlines()[2:]:
        name,values=line.split(':')
        if name.strip()!='lo':
            for i in range(2): net[i]+=int(values.split()[8*i])
    disk=[0,0]
    disks={}
    models={}
    labels={}
    raw=query(['lsblk','-J','-l','-o','KNAME,PKNAME,TYPE,MODEL,LABEL,PARTLABEL,FSTYPE,MOUNTPOINTS'])
    for part in json.loads(raw or '{}').get('blockdevices',[]):
        key=part['kname']
        if part['type']=='disk':
            models[key]=(part['model'] or '').strip()
        elif part['type']=='part':
            key=part['pkname']
        else:continue
        label=part['label'] or (part['partlabel'] if part['fstype'] else None)
        if '/' in (part.get('mountpoints') or []):label='Системный диск'
        if label and label!='ARCHISO_EFI' and label not in labels.setdefault(key,[]):
            labels[key].append(label)
    for line in read('/proc/diskstats').splitlines():
        cols=line.split()
        path=Path('/sys/block',cols[2])
        if (path/'device').exists() and not cols[2].startswith('sr'):
            kind='USB' if '/usb' in str(path.resolve()) else ('HDD' if field(path/'queue/rotational')=='1' else 'SSD')
            disks[cols[2]]=[models.get(cols[2]) or field(path/'device/model') or cols[2],kind,int(field(path/'size','0'))/2**21,int(cols[5])*512,int(cols[9])*512,int(cols[12]),labels.get(cols[2],[])]
            for i in range(2): disk[i]+=int(cols[5+i*4])*512
    rows=[]
    threads=0
    counters={}
    tcp=tcp_counters()
    for p in Path('/proc').iterdir():
        if not p.name.isdigit(): continue
        try:
            name,tail=read(p/'stat').rsplit(')',1)
            s=tail.split()
            uid=p.stat().st_uid
            try: user=pwd.getpwuid(uid).pw_name
            except KeyError: user=str(uid)
            io=field(p/'io')
            disk_bytes=sum(int(v) for v in re.findall(r'^(?:read_bytes|write_bytes): +(\d+)',io,re.M)) if io else None
            sockets=None if tcp is None else tcp.get(p.name,{} if uid==os.getuid() else None)
            counters[p.name+':'+s[19]]=[disk_bytes,sockets]
            threads+=int(s[17])
            rows.append([name.split('(',1)[1],int(p.name),user,int(s[11])+int(s[12]),int(s[21])*os.sysconf('SC_PAGE_SIZE')/1048576,s[0],int(s[16]),s[19]])
        except (OSError,ValueError,IndexError): pass
    fields=[line.split(':',1) for line in read('/proc/cpuinfo').splitlines() if ':' in line]
    model=next((v.strip() for k,v in fields if k.strip()=='model name'),'CPU')
    speeds=[float(v) for k,v in fields if k.strip()=='cpu MHz']
    info=[model,sum(speeds)/max(1,len(speeds))/1000,os.cpu_count(),threads,int(float(read('/proc/uptime').split()[0]))]
    return [time.monotonic(),sum(cpu),sum(cpu[3:5]),mem['MemTotal'],mem['MemAvailable'],net,disk,rows,os.getpid(),os.sysconf('SC_CLK_TCK'),info,disks,graphics(),counters,hardware()]

def control(pid,start,action):
    if pid<=1 or pid==os.getpid(): raise ValueError('Защищённый процесс')
    if read('/proc/%d/stat'%pid).rsplit(')',1)[1].split()[19]!=start:
        raise ValueError('Процесс уже сменился')
    if action=='nice': os.setpriority(os.PRIO_PROCESS,pid,10)
    else: os.kill(pid,getattr(signal,'SIG'+action))

def services():
    return [line.split(None,4) for line in subprocess.check_output(
        ['systemctl','--user','list-units','--type=service','--all','--plain','--no-legend','--no-pager'],text=True).splitlines() if line.strip()]

def startup():
    import configparser
    entries={}
    for folder in [Path('/etc/xdg/autostart'),Path(os.environ.get('XDG_CONFIG_HOME') or Path.home()/'.config')/'autostart']:
        for path in folder.glob('*.desktop'):
            try:
                conf=configparser.ConfigParser(interpolation=None,strict=False)
                conf.read(path)
                item=conf['Desktop Entry']
                entries[path.name]=[item.get('Name[ru]',item.get('Name',path.stem)), 'Отключено' if item.getboolean('Hidden',False) or not item.getboolean('X-GNOME-Autostart-enabled',True) else 'Включено',path.name]
            except (OSError,ValueError,KeyError,configparser.Error): pass
    return list(entries.values())

if __name__=='__main__':
    op,*args=sys.argv[1:]
    if op=='sample': print(json.dumps(sample()))
    elif op in ('drm_stats','fps_read','fps_launch','shortcut'):print(json.dumps(globals()[op](*args)))
    elif op=='smart': print(json.dumps(smart()))
    elif op=='gpu_tasks': print(json.dumps(gpu_tasks()))
    elif op=='process_tree': print(json.dumps(process_tree(*args)))
    elif op=='window_stream':window_stream()
    elif op=='latest':print(json.dumps(latest()))
    elif op=='executable':print(json.dumps(executable(*args)))
    elif op=='toggle_startup':toggle_startup(*args)
    elif op=='startup': print(json.dumps(startup()))
    elif op=='services': print(json.dumps(services()))
    elif op=='control': control(int(args[0]),*args[1:])
    elif op=='service': subprocess.run(['systemctl','--user',args[0],'--',args[1]],check=True)
