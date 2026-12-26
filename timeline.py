import sqlite3
import time
from pathlib import Path

class Timeline:
    """Minute aggregates only. No process names or identifiers."""
    def __init__(self,path):
        Path(path).parent.mkdir(parents=True,exist_ok=True)
        self.db=sqlite3.connect(path,timeout=.2)
        self.db.execute('CREATE TABLE IF NOT EXISTS stats (minute INTEGER PRIMARY KEY,n INTEGER,cpu REAL,ram REAL,net REAL,disk REAL)')
        self.bucket=None
        self.pending=[]
        self.clean()

    def clean(self):
        with self.db:
            self.db.execute('DELETE FROM stats WHERE minute<=?',(int(time.time()/60)-10080,))

    def append(self,values):
        now=int(time.time()/60)
        if self.bucket!=now:
            self.flush()
            self.bucket=now
            self.clean()
        self.pending.append(values)
        if len(self.pending)>=15:self.flush()

    def flush(self):
        if not self.pending:return
        with self.db:
            self.db.execute('''INSERT INTO stats VALUES(?,?,?,?,?,?) ON CONFLICT(minute)
                DO UPDATE SET n=n+excluded.n,cpu=cpu+excluded.cpu,ram=ram+excluded.ram,
                net=net+excluded.net,disk=disk+excluded.disk''',
                (self.bucket,len(self.pending),*map(sum,zip(*self.pending))))
        self.pending=[]

    def series(self,minutes,metric):
        self.flush()
        end=int(time.time()/60)
        step=max(1,minutes//480)
        start=end-minutes+1
        col=('cpu','ram','net','disk')[metric]
        data=self.db.execute(f'SELECT (minute-?)/?,sum({col})/sum(n) FROM stats WHERE minute BETWEEN ? AND ? GROUP BY 1 ORDER BY 1',(start,step,start,end))
        return (minutes//step, list(data))
