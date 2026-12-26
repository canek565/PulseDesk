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
    return [time.monotonic(),sum(cpu),sum(cpu[3:5]),mem['MemTotal'],mem['MemAvailable'],net,disk,rows,os.getpid(),os.sysconf('SC_CLK_TCK'),info,disks,graphics(),counters]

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
    for folder in [Path('/etc/xdg/autostart'),Path.home()/'.config/autostart']:
        for path in folder.glob('*.desktop'):
            try:
                conf=configparser.ConfigParser(interpolation=None,strict=False)
                conf.read(path)
                item=conf['Desktop Entry']
                entries[path.name]=[item.get('Name[ru]',item.get('Name',path.stem)), 'Отключено' if item.getboolean('Hidden',False) else 'Включено',path.name]
            except (OSError,ValueError,KeyError,configparser.Error): pass
    return list(entries.values())

if __name__=='__main__':
    op,*args=sys.argv[1:]
    if op=='sample': print(json.dumps(sample()))
    elif op=='startup': print(json.dumps(startup()))
    elif op=='services': print(json.dumps(services()))
    elif op=='control': control(int(args[0]),*args[1:])
    elif op=='service': subprocess.run(['systemctl','--user',args[0],'--',args[1]],check=True)
