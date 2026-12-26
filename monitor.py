import os, pwd, time, json, sys, subprocess, signal
from pathlib import Path

def read(path):
    return Path(path).read_text(errors='replace')

def sample():
    cpu=list(map(int,read('/proc/stat').splitlines()[0].split()[1:9]))
    mem={k:int(v.split()[0]) for k,v in (line.split(':') for line in read('/proc/meminfo').splitlines())}
    net=[0,0]
    for line in read('/proc/net/dev').splitlines()[2:]:
        name,values=line.split(':')
        if name.strip()!='lo':
            for i in range(2): net[i]+=int(values.split()[8*i])
    disk=[0,0]
    for line in read('/proc/diskstats').splitlines():
        cols=line.split()
        if Path('/sys/block',cols[2]).exists() and not cols[2].startswith(('loop','dm-')):
            for i in range(2): disk[i]+=int(cols[5+i*4])*512
    rows=[]
    threads=0
    for p in Path('/proc').iterdir():
        if not p.name.isdigit(): continue
        try:
            name,tail=read(p/'stat').rsplit(')',1)
            s=tail.split()
            uid=p.stat().st_uid
            try: user=pwd.getpwuid(uid).pw_name
            except KeyError: user=str(uid)
            threads+=int(s[17])
            rows.append([name.split('(',1)[1],int(p.name),user,int(s[11])+int(s[12]),int(s[21])*os.sysconf('SC_PAGE_SIZE')/1048576,s[0],int(s[16]),s[19]])
        except (OSError,ValueError,IndexError): pass
    fields=[line.split(':',1) for line in read('/proc/cpuinfo').splitlines() if ':' in line]
    model=next((v.strip() for k,v in fields if k.strip()=='model name'),'CPU')
    speeds=[float(v) for k,v in fields if k.strip()=='cpu MHz']
    info=[model,sum(speeds)/max(1,len(speeds))/1000,os.cpu_count(),threads,int(float(read('/proc/uptime').split()[0]))]
    return [time.monotonic(),sum(cpu),sum(cpu[3:5]),mem['MemTotal'],mem['MemAvailable'],net,disk,rows,os.getpid(),os.sysconf('SC_CLK_TCK'),info]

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
