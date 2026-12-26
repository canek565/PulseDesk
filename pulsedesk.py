#!/usr/bin/python3
import gi, os, json, subprocess, threading, shlex
from pathlib import Path
from collections import deque, defaultdict
gi.require_version('Gtk','3.0')
from gi.repository import Gtk as G, GLib, Gdk
import monitor

ID='io.github.canek565.PulseDesk'
GLib.set_prgname(ID)
flat=Path('/.flatpak-info').exists()
host=['flatpak-spawn','--host'] if flat else []
def backend(op,*args):
    if not flat: return getattr(monitor,op)(*args)
    out=subprocess.check_output(host+['python3','-c',Path(monitor.__file__).read_text(),op,*map(str,args)],text=True,stderr=subprocess.PIPE)
    if out: return json.loads(out)

def box(vertical=False):
    return G.Box(orientation=int(vertical),spacing=9)
def button(title,fn):
    b=G.Button(label=title)
    b.connect('clicked',lambda _:fn())
    return b
def table(types,labels):
    model=G.ListStore(*types)
    view=G.TreeView(model=model)
    for i,title in enumerate(labels):
        r=G.CellRendererText(ypad=8,xpad=10)
        if i==0: r.set_property('ellipsize',3)
        c=G.TreeViewColumn(title,r,text=i)
        c.set_expand(i==0)
        c.set_resizable(True)
        c.set_sort_column_id(i)
        view.append_column(c)
    scroll=G.ScrolledWindow()
    scroll.add(view)
    return scroll,view,model

class Window(G.ApplicationWindow):
    def __init__(self,app):
        super().__init__(application=app,title='PulseDesk — Диспетчер задач')
        self.set_icon_name(ID)
        self.set_default_size(1100,680)
        self.prev=None
        self.busy=False
        self.history=[deque([0]*60,maxlen=60) for _ in range(4)]
        self.totals=defaultdict(float)
        self.config=Path(GLib.get_user_config_dir())/'pulsedesk-theme'
        css=G.CssProvider()
        css.load_from_data(b"""
        window {background:@theme_bg_color;}
        #nav {background:alpha(@theme_fg_color,.045); padding:12px;}
        #nav button {background:transparent;border:0;box-shadow:none;padding:11px;border-radius:8px;}
        #nav button:hover {background:alpha(#478fee,.14);}
        #nav button:checked {background:alpha(#478fee,.25);box-shadow:inset 3px 0 #398aff;}
        #title {font-size:21px;font-weight:bold;}
        treeview {background:@theme_base_color;}
        treeview:selected {background:#236cc0;color:white;}
        scrolledwindow,frame {border-radius:10px;}
        #stats {font-weight:bold;padding:12px;background:alpha(#478fee,.12);border-radius:10px;}
        """)
        G.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(),css,800)
        root=box()
        self.add(root)
        nav=box(True)
        nav.set_name('nav')
        root.add(nav)
        header=G.HeaderBar(show_close_button=True)
        header.pack_start(G.Image.new_from_icon_name(ID,G.IconSize.LARGE_TOOLBAR))
        header.pack_start(G.Label(label='Диспетчер задач'))
        self.set_titlebar(header)
        nav.pack_start(button('☰',lambda:self.collapse(nav)),False,False,0)
        self.compact=False

        body=box(True)
        body.set_border_width(14)
        root.pack_start(body,True,True,0)
        top=box()
        self.titlebar=G.Label(name='title')
        top.add(self.titlebar)
        self.search=G.SearchEntry(placeholder_text='Имя, PID или пользователь')
        self.search.connect('search-changed',lambda *_:self.render())
        top.pack_end(button('＋ Запустить новую задачу',self.launch),False,False,0)
        header.set_custom_title(self.search)
        body.add(top)
        self.stats=G.Label(name='stats',xalign=0)
        body.add(self.stats)
        self.stack=G.Stack(transition_type=G.StackTransitionType.SLIDE_UP_DOWN,transition_duration=240)
        body.pack_start(self.stack,True,True,0)
        self.status=G.Label(xalign=0,ellipsize=3)
        body.add(self.status)
        self.pages=[]
        first=None
        for i,(title,icon) in enumerate(zip(['Процессы','Производительность','Журнал приложений','Автозагрузка приложений','Пользователи','Подробности','Службы','Параметры'],['view-list-symbolic','utilities-system-monitor-symbolic','document-open-recent-symbolic','system-run-symbolic','system-users-symbolic','view-list-details-symbolic','preferences-other-symbolic','preferences-system-symbolic'])):
            b=G.RadioButton.new_from_widget(first)
            if first is None: first=b
            b.set_mode(False)
            line=box()
            line.add(G.Image.new_from_icon_name(icon,G.IconSize.BUTTON))
            line.add(G.Label(label=title))
            b.add(line)
            if i==7:nav.pack_end(b,False,False,0)
            else:nav.add(b)
            b.set_tooltip_text(title)
            page=box(True)
            self.pages.append(page)
            self.stack.add_named(page,str(i))
            b.connect('toggled',self.switch,i,title)
        self.index=0
        self.titlebar.set_text('Процессы')
        self.tables={}
        for i,types,labels in [
            (0,[str,int,str,float,float,str,int,str],['Имя','PID','Пользователь','ЦП, %','МиБ','Статус','Nice']),
            (2,[str,float],['Приложение с момента запуска PulseDesk','Время ЦП, с']),
            (3,[str,str,str],['Имя','Состояние XDG','Файл']),
            (5,[str,int,str,float,float,str,int,str],['Имя','PID','Пользователь','ЦП, %','МиБ','Статус','Nice','Старт, такты']),
            (4,[str,int,float,float],['Пользователь','Процессы','ЦП, %','Память, МиБ']),
            (6,[str,str,str],['Пользовательская служба','Состояние','Подстатус'])]:
            scroll,v,m=table(types,labels)
            self.tables[i]=v,m
            self.pages[i].pack_end(scroll,True,True,0)
            if i==0: m.set_sort_column_id(3,G.SortType.DESCENDING)
        for idx,actions in [(0,[('Приостановить','STOP'),('Продолжить','CONT'),('Снизить приоритет','nice'),('Завершить','TERM'),('Принудительно','KILL')]),(6,[('Запустить','start'),('Остановить','stop'),('Перезапустить','restart')])]:
            bar=box()
            for label,op in actions: bar.add(button(label,lambda a=op,l=label:self.action(a,l)))
            self.pages[idx].add(bar)
        grid=G.Grid(column_spacing=14,row_spacing=14,column_homogeneous=True,row_homogeneous=True)
        self.pages[1].pack_start(grid,True,True,0)
        self.charts=[]
        for i in range(4):
            frame=G.Frame()
            chart=G.DrawingArea()
            chart.connect('draw',self.draw,i)
            frame.add(chart)
            grid.attach(frame,i%2,i//2,1,1)
            self.charts.append((frame,chart))
        theme=G.ComboBoxText()
        for t in ['Системная тема','Светлая тема','Тёмная тема']: theme.append_text(t)
        self.settings=G.Settings.get_default()
        self.original=[self.settings.get_property(k) for k in ['gtk-theme-name','gtk-application-prefer-dark-theme']]
        theme.connect('changed',self.theme)
        theme.set_active(int(self.config.read_text()) if self.config.exists() and self.config.read_text() in ('0','1','2') else 0)
        self.pages[7].add(theme)
        self.pause=G.CheckButton(label='Приостановить мониторинг')
        self.pages[7].add(self.pause)
        anim=G.CheckButton(label='Анимация переходов')
        anim.set_active(True)
        anim.connect('toggled',lambda b:self.stack.set_transition_duration(240 if b.get_active() else 0))
        self.pages[7].add(anim)
        self.pages[7].add(G.Label(label='PulseDesk 1.0.0  ·  Обновление раз в секунду',xalign=0))
        self.startup=[]
        import tray
        tray.register(self,ID)
        self.show_all()
        GLib.timeout_add(1000,self.tick)
        self.tick()

    def collapse(self,nav):
        self.compact=not self.compact
        for b in nav.get_children():
            if isinstance(b,G.RadioButton):b.get_child().get_children()[1].set_visible(not self.compact)

    def theme(self,b):
        i=b.get_active()
        name,dark=self.original if not i else ('Adwaita',i==2)
        self.settings.set_property('gtk-theme-name',name)
        self.settings.set_property('gtk-application-prefer-dark-theme',dark)
        self.config.parent.mkdir(exist_ok=True,parents=True)
        self.config.write_text(str(i))

    def switch(self,b,i,title):
        if b.get_active():
            self.index=i
            self.stack.set_visible_child_name(str(i))
            self.titlebar.set_text(title)
            self.search.set_visible(i in self.tables)
            self.render()
            if i==6:self.tick()

    def tick(self):
        if self.busy or self.pause.get_active(): return True
        self.busy=True
        def worker():
            try:
                if not self.prev:self.startup=backend('startup')
                data=backend('sample')
                services=backend('services') if self.index==6 else []
                GLib.idle_add(self.update_data,data,services)
            except Exception as e: GLib.idle_add(self.error,str(getattr(e,'stderr',None) or e))
        threading.Thread(target=worker,daemon=True).start()
        return True

    def error(self,msg):
        self.busy=False
        self.status.set_text(msg)

    def update_data(self,d,services):
        self.busy=False
        old=self.prev or d
        dt=max(.001,d[0]-old[0])
        ticks=max(1,d[1]-old[1])
        cpu=100*(1-(d[2]-old[2])/ticks) if self.prev else 0
        ram=100*(1-d[4]/d[3])
        rates=[max(0,(sum(d[i])-sum(old[i]))/dt/1048576) for i in (5,6)]
        self.stats.set_text(f'ЦП   {cpu:.1f}%        Память   {ram:.1f}%        Сеть   {rates[0]:.2f} МиБ/с        Диски   {rates[1]:.2f} МиБ/с')
        for i,(title,value) in enumerate(zip(['ЦП','Память','Сеть • приём и передача','Диски • чтение и запись'],[cpu,ram,*rates])):
            self.history[i].append(value)
            frame,chart=self.charts[i]
            frame.set_label(f'  {title}   {value:.2f} '+('%' if i<2 else 'МиБ/с'))
            chart.queue_draw()
        last={(r[1],r[7]):r[3] for r in old[7]}
        users=defaultdict(lambda:[0,0.,0.])
        rows=[]
        for name,pid,user,t,rss,state,nice,start in d[7]:
            if flat and pid==d[8]: continue
            diff=max(0,t-last.get((pid,start),t))
            load=100*diff/ticks
            self.totals[name]+=diff/d[9]
            u=users[user]
            u[0]+=1
            u[1]+=load
            u[2]+=rss
            rows.append([name,pid,user,round(load,2),round(rss,1),dict(R='Работает',S='Ожидание',T='Пауза',Z='Зомби',I='Простой',D='Ввод-вывод').get(state,state),nice,start])
        self.data={0:rows,2:[[k,round(v,2)] for k,v in self.totals.items()],3:self.startup,5:rows,4:[[k,n,round(c,2),round(m,1)] for k,(n,c,m) in users.items()],6:[[r[0],r[2],r[3]] for r in services if len(r)>=4]}
        self.prev=d
        self.status.set_text(f'{len(rows)} процессов    •    Доступно {d[4]/1048576:.1f} из {d[3]/1048576:.1f} ГиБ')
        self.render()

    def render(self):
        if not self.prev or self.index not in self.tables:return
        v,m=self.tables[self.index]
        q=self.search.get_text().casefold()
        key=lambda r:(r[1],r[7]) if self.index in (0,5) else r[2] if self.index==3 else r[0]
        desired={key(r):r for r in self.data[self.index] if q in ' '.join(map(str,r[:3])).casefold()}
        existing=[(key(r),r.iter) for r in m]
        for k,it in existing:
            row=desired.pop(k,None)
            if row is None:m.remove(it)
            elif list(m[it])!=row:m.set(it,list(range(len(row))),row)
        for row in desired.values():m.append(row)

    def draw(self,w,c,i):
        width,height=w.get_allocated_width(),w.get_allocated_height()
        values=self.history[i]
        peak=100 if i<2 else max(.01,max(values))
        color=[(.18,.56,.97),(.62,.36,.95),(.05,.7,.62),(.96,.53,.16)][i]
        c.set_source_rgba(*color,.22)
        c.set_line_width(1)
        for j in range(1,10):
            c.move_to(width*j/10,0);c.line_to(width*j/10,height)
            c.move_to(0,height*j/10);c.line_to(width,height*j/10)
        c.stroke()
        for j,v in enumerate(values):c.line_to(width*j/59,height*(1-v/peak))
        c.set_source_rgb(*color)
        c.set_line_width(2)
        c.stroke_preserve()
        c.line_to(width,height);c.line_to(0,height)
        c.set_source_rgba(*color,.17)
        c.fill()

    def action(self,op,label):
        m,it=self.tables[self.index][0].get_selection().get_selected()
        if it is None:return self.status.set_text('Выберите строку')
        row=list(m[it])
        proc=self.index==0
        target=row[0]+(f' (PID {row[1]})' if proc else '')
        dialog=G.MessageDialog(transient_for=self,modal=True,buttons=G.ButtonsType.OK_CANCEL,text=f'{label} — {target}?')
        ok=dialog.run()==G.ResponseType.OK
        dialog.destroy()
        if ok:
            try:
                if proc:backend('control',row[1],row[7],op)
                else:backend('service',op,row[0])
            except Exception as e:self.alert(e)

    def alert(self,e):
        d=G.MessageDialog(transient_for=self,modal=True,buttons=G.ButtonsType.CLOSE,text=str(getattr(e,'stderr',None) or e))
        d.run()
        d.destroy()

    def launch(self):
        d=G.Dialog(title='Запустить задачу',transient_for=self,modal=True)
        d.add_buttons('Отмена',0,'Запустить',1)
        entry=G.Entry(placeholder_text='Команда и аргументы',width_chars=45)
        d.get_content_area().add(entry)
        d.show_all()
        if d.run()==1:
            try:
                args=shlex.split(entry.get_text())
                if args:subprocess.Popen(host+args,start_new_session=True)
            except Exception as e:self.alert(e)
        d.destroy()

app=G.Application(application_id=ID)
app.connect('activate',lambda a:(a.get_active_window() or Window(a)).present())
if __name__=='__main__':app.run()
