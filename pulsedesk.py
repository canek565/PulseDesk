#!/usr/bin/python3
import gi, os, json, subprocess, threading, shlex
from pathlib import Path
from collections import deque, defaultdict
gi.require_version('Gtk','3.0')
from gi.repository import Gtk as G, GLib, Gdk
import monitor, languages, time, updater, timeline
from languages import tr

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
        visual=self.get_screen().get_rgba_visual()
        if visual:self.set_visual(visual)
        self.set_icon_name(ID if flat else "pulsedesk")
        png=Path(__file__).parent.parent/"icons/hicolor/128x128/apps"/(ID+".png")
        if updater.supported():png=updater.ROOT.parent/"icons/hicolor/128x128/apps"/(ID+".png")
        if png.exists():self.set_icon_from_file(str(png))
        self.set_default_size(1240,700)
        self.prev=None
        self.busy=False
        self.history=[deque([0]*60,maxlen=60) for _ in range(4)]
        self.totals=defaultdict(float)
        self.config=Path(GLib.get_user_config_dir())/'pulsedesk-theme'
        css=G.CssProvider()
        css.load_from_data(b"""
        window {background:@theme_bg_color;}
        #heading {font-size:30px;}
        #nav {background:alpha(@theme_fg_color,.045); padding:5px;}
        #nav button {background:transparent;border:0;box-shadow:none;padding:8px;border-radius:8px;}
        #nav button:hover {background:alpha(#478fee,.14);}
        #nav button:checked {background:alpha(#478fee,.25);box-shadow:inset 3px 0 #398aff;}
        #title {font-size:15px;font-weight:bold;}
        treeview {background:@theme_base_color;}
        treeview:selected {background:#236cc0;color:white;}
        scrolledwindow,frame {border-radius:10px;}
        #stats {font-weight:bold;padding:5px;background:alpha(#478fee,.12);border-radius:10px;}
        """)
        G.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(),css,800)
        root=box()
        self.add(root)
        nav=box(True)
        nav.set_name('nav')
        root.add(nav)
        header=G.HeaderBar(show_close_button=True)
        from gi.repository import GdkPixbuf
        logo=png if png.exists() else Path(__file__).parent/'icons/32.png'
        header.pack_start(G.Image.new_from_pixbuf(GdkPixbuf.Pixbuf.new_from_file_at_scale(str(logo),20,20,True)))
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
        self.search.set_size_request(400,-1)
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
            if i==1:
                glyph=G.DrawingArea()
                glyph.set_size_request(18,18)
                glyph.connect('draw',self.graph_icon)
                line.add(glyph)
            else:line.add(G.Image.new_from_icon_name(icon,G.IconSize.BUTTON))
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
            scroll,v,m=self.process_table() if i==0 else table(types,labels)
            self.tables[i]=v,m
            self.pages[i].pack_end(scroll,True,True,0)

        for idx,actions in [(0,[('Приостановить','STOP'),('Продолжить','CONT'),('Снизить приоритет','nice'),('Завершить','TERM'),('Принудительно','KILL')]),(6,[('Запустить','start'),('Остановить','stop'),('Перезапустить','restart')])]:
            bar=box()
            for label,op in actions:
                bar.add(button(label,lambda a=op,l=label:self.action(a,tr(l))))
            self.pages[idx].add(bar)
        self.performance()
        self.language=G.ComboBoxText()
        for lang in languages.languages:self.language.append_text(lang)
        self.language.set_active(languages.current)
        self.pages[7].add(G.Label(label='Язык',xalign=0))
        self.pages[7].add(self.language)
        self.pages[7].add(G.Label(label='Оформление',xalign=0))
        self.palette=G.CssProvider()
        G.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(),self.palette,810)
        self.themes=['Системная тема','Светлая тема','Тёмная тема','Океан','Лес','Слива','Графит','Песок','Лёд','Сакура','Закат','Контраст']
        self.settings=G.Settings.get_default()
        self.original=[self.settings.get_property(k) for k in ['gtk-theme-name','gtk-application-prefer-dark-theme']]
        self.pages[7].add(self.gallery())
        self.pause=G.CheckButton(label='Приостановить мониторинг')
        self.pages[7].add(self.pause)
        anim=G.CheckButton(label='Анимация переходов')
        anim.set_active(True)
        anim.connect('toggled',lambda b:self.stack.set_transition_duration(240 if b.get_active() else 0))
        self.pages[7].add(anim)
        self.pages[7].add(G.Label(label='PulseDesk 1.3.1  ·  Обновление раз в секунду',xalign=0))
        self.setup_features(top)
        settings_page=self.pages[7]
        self.stack.remove(settings_page)
        viewport=G.ScrolledWindow()
        viewport.set_policy(G.PolicyType.NEVER,G.PolicyType.AUTOMATIC)
        settings_page.set_border_width(10)
        viewport.add(settings_page)
        self.stack.add_named(viewport,'7')
        self.startup=[]
        import tray
        tray.register(self,ID)
        self.bindings=[]
        def collect(widget):
            if isinstance(widget,G.ComboBox):return
            if isinstance(widget,G.Label):
                self.bindings.append((widget.set_text,widget.get_text()))
            if isinstance(widget,G.TreeView):
                for col in widget.get_columns():self.bindings.append((col.set_title,col.get_title()))
            if isinstance(widget,G.RadioButton) and widget.get_tooltip_text():
                self.bindings.append((widget.set_tooltip_text,widget.get_tooltip_text()))
            if isinstance(widget,G.Container):
                for child in widget.get_children():collect(child)
        collect(root)
        collect(header)
        self.bindings.extend([(self.set_title,self.get_title()),(self.search.set_placeholder_text,self.search.get_placeholder_text())])
        self.change_language(self.language)
        self.language.connect('changed',self.change_language)
        self.show_all()
        self.stats.hide()
        GLib.timeout_add(1000,self.tick)
        self.tick()

    def process_table(self):
        from gi.repository import Gio
        self.icons={'pulsedesk':Gio.ThemedIcon.new(ID)}
        scores={'pulsedesk':100}
        for app in sorted(Gio.AppInfo.get_all(),key=lambda a:a.get_id() or ''):
            if not (app.get_icon() and app.get_executable() and app.should_show()):
                continue
            desktop=(app.get_id() or '').lower()
            stem=desktop[:-8] if desktop.endswith('.desktop') else desktop
            exe=Path(app.get_executable()).name.lower()
            # Game shortcuts can share the launcher's executable.
            candidates=[(exe,1),(app.get_name().lower(),2),(stem.split('.')[-1],3),(stem,4)]
            for name,score in candidates:
                if not name or name in ('env','flatpak','python3','sh','bash'):
                    continue
                key=name[:15]
                if score>scores.get(key,0):
                    self.icons[key]=app.get_icon()
                    scores[key]=score
        self.app_names={'chrome':'Google Chrome','youtify-linux-x':'Youtify',
                        'steam':'Steam','steamwebhelper':'Steam'}
        for title,icon in [('Google Chrome','google-chrome'),('Youtify','youtify-linux'),('Steam','steam')]:
            self.icons[title.lower()]=self.icons.get(icon) or self.icons.get(title.lower()) or Gio.ThemedIcon.new(icon)
        self.fallback=Gio.ThemedIcon.new('application-x-executable')
        self.model=G.TreeStore(str,int,str,float,float,str,int,str,float,float,float,Gio.Icon)
        v=G.TreeView(model=self.model)
        self.groups=[self.model.append(None,[title,0,'',0.,0.,'',0,'',-1.,-1.,-1.,None]) for title in [tr('Приложения'),tr('Фоновые процессы')]]
        self.buckets={}
        self.watch_panel()
        for i,title in [(0,'Имя'),(5,'Состояние'),(3,'ЦП'),(4,'Память'),(8,'Диск'),(9,'Сеть'),(10,'GPU'),(1,'PID'),(2,'Пользователь')]:
            col=G.TreeViewColumn(title)
            col.set_expand(i in (0,3,4,8,9,2))
            col.set_resizable(True)
            col.set_min_width(250 if i==0 else (62 if i in (1,3,10) else 92))
            if i==0:
                pic=G.CellRendererPixbuf(xpad=5)
                col.pack_start(pic,False)
                col.add_attribute(pic,'gicon',11)
            r=G.CellRendererText(ypad=6,xpad=8,xalign=1 if i in (3,4,1,8,9,10) else 0)
            if i==0:r.set_property('ellipsize',3)
            col.pack_start(r,True)
            col.set_cell_data_func(r,self.cell,i)
            col.set_sort_column_id(i)
            v.append_column(col)
        v.set_grid_lines(G.TreeViewGridLines.VERTICAL)
        scroll=G.ScrolledWindow()
        scroll.add(v)
        return scroll,v,self.model

    def cell(self,col,r,m,it,i):
        row=m[it]
        group=m.iter_depth(it)==0
        val=row[i]
        text=str(val)
        if (group and i) or (i==1 and not row[1]):text=''
        elif i==10:text='—' if val<0 else f'{val:.0f} %'
        elif i==3:text=f'{val:.1f} %'
        elif i==4:text=tr(f'{val:.1f} МБ')
        elif i in (8,9):
            unit=tr('МБ/с') if i==8 else tr('Мбит/с')
            text='—' if val<0 else ('<0.01' if 0<val<.01 else f'{val:.2f}')+' '+unit
        r.set_property('text',text)
        r.set_property('foreground','#3486cc' if group else None)
        if not group and i in (3,4,8,9,10) and val>=0:
            power=min(1,val/{3:15,4:1000,8:25,9:50,10:50}[i])
            dark=self.settings.get_property('gtk-application-prefer-dark-theme') or 'dark' in self.settings.get_property('gtk-theme-name').lower()
            r.set_property('cell-background',('#%02x4918'%int(82+power*75)) if dark else '#ff%02x%02x'%(int(245-power*32),int(199-power*112)))
        else:r.set_property('cell-background-set',False)

    def watch_panel(self):
        self.windows=None
        self.task_icons={}
        self.task_names={}
        self.visible_apps=set()
        self.panel_proc=None
        if not flat and 'kde' not in os.environ.get('XDG_CURRENT_DESKTOP','').lower():return
        args=host+['python3','-c',Path(monitor.__file__).read_text(),'window_stream']
        try:
            proc=subprocess.Popen(args,stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True)
        except OSError:return
        self.panel_proc=proc
        self.connect('destroy',lambda *_:proc.stdin.close())
        def read_windows():
            for line in proc.stdout:
                try:self.windows=json.loads(line)
                except ValueError:continue
            self.windows=None
        threading.Thread(target=read_windows,daemon=True).start()

    def map_windows(self,rows):
        import base64
        from gi.repository import Gio
        snapshot=self.windows
        self.task_names={}
        self.visible_apps=set()
        self.panel_ready=snapshot is not None
        if not self.panel_ready:return
        processes={r[1]:r for r in rows}
        aliases={}
        for pid,appid,title,raw,game,launcher in snapshot:
            if pid not in processes:continue
            comm,_,user=processes[pid][:3]
            key=comm.lower()
            if appid==ID:title='PulseDesk'
            if not game:title=self.app_names.get(key,title or comm)
            self.visible_apps.add((title,user))
            self.task_names[pid]=title
            if key not in ('python','python3','bash','sh','java','electron','wine','wine64','env'):
                aliases[(key,user)]=title
            if game and launcher in processes and processes[launcher][2]==user and processes[launcher][0].endswith('.sh'):
                self.task_names[launcher]=title
            if title not in self.task_icons:
                if raw:
                    icon=Gio.BytesIcon.new(GLib.Bytes.new(base64.b64decode(raw)))
                else:
                    icon=self.icons.get(title.lower()) or self.icons.get(key) or Gio.ThemedIcon.new_with_default_fallbacks(appid or 'application-x-executable')
                self.task_icons[title]=icon
        for r in rows:
            lookup=(r[0].lower(),r[2])
            if lookup in aliases:self.task_names.setdefault(r[1],aliases[lookup])

    def process_title(self,row):
        return self.task_names.get(row[1],self.app_names.get(row[0].lower(),row[0]))

    def processes(self,v,desired):
        m=self.model
        grouped=defaultdict(dict)
        for key,row in desired.items():
            title=self.process_title(row)
            grouped[(title,row[2])][key]=row
        for name in self.buckets.keys()-grouped.keys():
            parent,_=self.buckets.pop(name)
            m.remove(parent)
        counts=[0,0]
        def update(it,row):
            if list(m[it])[:11]!=row:
                m.set(it,list(range(11)),row)
        for ident,children in grouped.items():
            name,user=ident
            icon=self.task_icons.get(name) or self.icons.get(name.lower())
            category=int(ident not in self.visible_apps) if self.panel_ready else int(icon is None)
            if ident in self.buckets:
                existing=self.buckets[ident][0]
                if m.get_path(existing).get_indices()[0]!=m.get_path(self.groups[category]).get_indices()[0]:
                    m.remove(existing)
                    del self.buckets[ident]
            counts[category]+=1
            icon=icon or self.fallback
            row=next(iter(children.values())).copy()
            row[0]=name
            if len(children)>1:
                cpu=sum(r[3] for r in children.values())
                rss=sum(r[4] for r in children.values())
                row=[f'{name} ({len(children)})',0,user,cpu,rss,'',0,'']
                for idx in (8,9,10):
                    values=[r[idx] for r in children.values() if r[idx]>=0]
                    row.append((min(100,sum(values)) if idx==10 else sum(values)) if values else -1.)
            if ident not in self.buckets:
                self.buckets[ident]=(m.append(self.groups[category],row+[icon]),{})
            parent,items=self.buckets[ident]
            update(parent,row)
            leaves=children if len(children)>1 else {}
            for key in items.keys()-leaves.keys():
                m.remove(items.pop(key))
            for key,child in leaves.items():
                if key in items:update(items[key],child)
                else:items[key]=m.append(parent,child+[icon])
        for i,title in enumerate([tr('Приложения'),tr('Фоновые процессы')]):
            m.set_value(self.groups[i],0,f'{title} ({counts[i]})')
            if not counts[i]:getattr(self,'opened',set()).discard(i)
            if counts[i] and i not in getattr(self,'opened',set()):
                v.expand_row(m.get_path(self.groups[i]),False)
                self.opened=getattr(self,'opened',set())|{i}

    def performance(self):
        pane=box()
        self.pages[1].pack_start(pane,True,True,0)
        self.side=box(True)
        scroll=G.ScrolledWindow()
        scroll.set_policy(G.PolicyType.NEVER,G.PolicyType.AUTOMATIC)
        scroll.set_size_request(282,180)
        scroll.add(self.side)
        pane.add(scroll)
        self.names=['ЦП','Память','Ethernet / сеть','Диски']
        self.extra={}
        self.cards([])
        detail=box(True)
        detail.set_border_width(12)
        pane.pack_start(detail,True,True,0)
        self.heading=G.Label(xalign=0,name='heading')
        self.modelname=G.Label(xalign=1,ellipsize=3)
        row=box()
        row.add(self.heading)
        row.pack_end(self.modelname,True,True,0)
        detail.add(row)
        self.scale=G.Label(xalign=0)
        detail.add(self.scale)
        self.large=G.DrawingArea()
        self.large.connect('draw',lambda w,c:self.draw(w,c,self.metric))
        detail.pack_start(self.large,True,True,0)
        foot=box()
        foot.add(G.Label(label='60 секунд'))
        foot.pack_end(G.Label(label='0'),False,False,0)
        detail.add(foot)
        self.details=G.Label(xalign=0,selectable=True)
        detail.add(self.details)

    def cards(self,keys):
        self.keys=keys
        for widget in self.side.get_children():widget.destroy()
        self.charts=[]
        self.metric=0
        first=None
        for i in [0,1,*range(4,4+len(keys)),2]:
            b=G.RadioButton.new_from_widget(first)
            if first is None:first=b
            b.set_mode(False)
            line=box()
            chart=G.DrawingArea()
            chart.set_size_request(62,48)
            chart.connect('draw',self.draw,i)
            line.add(chart)
            label=G.Label(xalign=0,ellipsize=3,max_width_chars=26)
            line.pack_start(label,True,True,0)
            b.add(line)
            self.side.add(b)
            b.connect('toggled',self.choose,i)
            self.charts.append((i,label,chart))
        self.side.show_all()

    def devices(self,d,old,dt):
        disks,gpus=d[11:13]
        keys=list(disks)+list(gpus)
        if keys!=self.keys:
            self.history=self.history[:4]+[deque([0]*60,maxlen=60) for _ in keys]
            self.cards(keys)
        self.extra={}
        for j,(key,record) in enumerate(disks.items()):
            name,kind,size,rd,wr,ms,labels=record
            labels=[tr(x) if x=='Системный диск' else x for x in labels]
            prev=old[11].get(key,record)
            busy=min(100,max(0,(ms-prev[5])/(10*dt)))
            speeds=[max(0,(record[n]-prev[n])/dt/2**20) for n in (3,4)]
            info=tr(f'Активное время   {busy:.1f} %       Ёмкость   {size:.1f} ГиБ\n\nЧтение   {speeds[0]:.2f} МиБ/с       Запись   {speeds[1]:.2f} МиБ/с')
            if key in self.smart:
                temp,hours,failed,stamp=self.smart[key]
                state={'true':'⚠ FAIL','false':'OK'}.get(failed,'—')
                when=time.strftime('%H:%M',time.localtime(stamp))
                info+=f'\nSMART   {state}     {hours} h     {when}'
                if temp is not None:
                    kind+=f'  {temp}°C'
                    info+=f'    {temp} °C'
            self.extra[4+j]=(tr(f'Диск {j} ({key})'),name,busy,'%',info,kind,labels)
        for j,(key,(name,val,unit,info)) in enumerate(gpus.items()):
            self.extra[4+len(disks)+j]=(tr(f'ГП {j}'),name,val,tr(unit),tr(info),name.replace('NVIDIA GeForce ','').replace('Intel UHD Graphics ','Intel UHD '),[])
        for i,record in self.extra.items():self.history[i].append(record[2] or 0)

    def graph_icon(self,w,c):
        color=w.get_style_context().get_color(w.get_state_flags())
        c.set_source_rgba(color.red,color.green,color.blue,1)
        c.translate(0,(w.get_allocated_height()-18)/2)
        c.set_line_width(1.4)
        c.rectangle(1,2,16,14)
        c.stroke()
        for x,y in [(2,11),(5,11),(7,6),(10,13),(12,9),(16,9)]:c.line_to(x,y)
        c.stroke()

    def choose(self,b,i):
        if b.get_active():
            self.metric=i
            if self.prev:self.refresh()

    def refresh(self):
        d=self.prev
        model,ghz,cores,threads,up=d[10]
        for i,label,chart in self.charts:
            if i>=4:
                title,name,val,unit,info,short,labels=self.extra[i]
                text=(f'{val:.1f} {unit}' if title.startswith(tr('Диск')) else f'{val:.0f} {unit}') if val is not None else tr('нет данных')
                caption='\n'.join(labels) or name
                label.set_text(f'{title}\n{short}\n{text}' if unit!='%' or title.startswith(tr('ГП')) else f'{caption}\n{title}   {short}   {text}')
                label.set_tooltip_text(name)
                chart.queue_draw()
                continue
            value=self.history[i][-1]
            label.set_text(self.names[i]+'\n'+(f'{value:.0f} %' if i<2 else tr(f'{value:.2f} МиБ/с'))+(tr(f'  {ghz:.2f} ГГц') if i==0 else ''))
            chart.queue_draw()
        i=self.metric
        if i>=4:
            title,name,val,unit,info,short,labels=self.extra[i]
            if labels:info=tr('Тома   ')+', '.join(labels)+'\n'+info
            self.heading.set_text(title)
            self.modelname.set_text(name)
            self.modelname.set_tooltip_text(name)
            self.scale.set_text((tr('Активное время') if title.startswith(tr('Диск')) else tr('Загрузка ГП'))+'   ·   0–100 %' if unit=='%' else tr(f'Частота   ·   0–{max(1,max(self.history[i])):.0f} МГц'))
            self.details.set_text((f'{val:.1f} {unit}' if val is not None else tr('Нет данных'))+'\n'+info)
            self.large.queue_draw()
            return
        self.modelname.set_tooltip_text(None)
        self.heading.set_text(self.names[i])
        self.modelname.set_text([model,tr(f'{d[3]/1048576:.1f} ГиБ'),tr('Все сетевые интерфейсы'),tr('Блочные устройства')][i])
        self.scale.set_text(tr('Использование, %                                     100%') if i<2 else tr(f'МиБ/с     максимум шкалы {max(.01,max(self.history[i])):.2f}'))
        self.large.queue_draw()
        self.details.set_text([tr(f'Использование      Скорость         Логических процессоров    {cores}\n{self.history[0][-1]:.1f} %                        {ghz:.2f} ГГц\n\nПроцессы    Потоки       Время работы\n{len(d[7])}                  {threads}             {up//86400}:{up//3600%24:02}:{up//60%60:02}:{up%60:02}'),tr(f'Используется   {(d[3]-d[4])/1048576:.2f} ГиБ           Доступно   {d[4]/1048576:.2f} ГиБ'),tr(f'Получено   {d[5][0]/2**30:.2f} ГиБ       Отправлено   {d[5][1]/2**30:.2f} ГиБ'),tr(f'Прочитано   {d[6][0]/2**30:.2f} ГиБ       Записано   {d[6][1]/2**30:.2f} ГиБ')][i])

    def collapse(self,nav):
        self.compact=not self.compact
        for b in nav.get_children():
            if isinstance(b,G.RadioButton):b.get_child().get_children()[1].set_visible(not self.compact)

    def change_language(self,combo):
        i=combo.get_active()
        if i!=languages.current:
            languages.config.parent.mkdir(exist_ok=True,parents=True)
            languages.config.write_text(languages.codes[i])
            languages.current=i
        for setter,text in self.bindings:
            if text:setter(tr(text))
        for n,mark in enumerate(self.marks):mark.set_text('✓' if self.tiles[n].get_active() else ' ')
        self.titlebar.set_text(tr(['Процессы','Производительность','Журнал приложений','Автозагрузка приложений','Пользователи','Подробности','Службы','Параметры'][self.index]))
        self.names=list(map(tr,['ЦП','Память','Ethernet / сеть','Диски']))
        if self.prev:
            saved=[h.copy() for h in self.history[4:]]
            self.devices(self.prev,self.prev,1)
            self.history[4:]=saved
            self.refresh()
            self.status.set_text('')

    palettes=[
        ('#e4eaf0','#ffffff','#3477db'),('#f5f6fa','#ffffff','#246bc1'),
        ('#1d2025','#30343c','#62afff'),('#102337','#152f48','#39c5ff'),
        ('#102920','#19392e','#5cdf9b'),('#2b1932','#412647','#e99cfa'),
        ('#18191b','#282a30','#bdc9de'),('#fff4e2','#ffe6c2','#934800'),
        ('#edf9fc','#d2edf4','#07637b'),('#fff1f5','#ffdde8','#af235b'),
        ('#241614','#432825','#ff9266'),('#000000','#151515','#fcdb51')]

    def gallery(self):
        grid=G.Grid(column_spacing=10,row_spacing=10,column_homogeneous=True)
        self.tiles=[]
        self.marks=[]
        first=None
        for i,title in enumerate(self.themes):
            tile=G.RadioButton.new_from_widget(first)
            if first is None:first=tile
            tile.set_mode(False)
            tile.set_name('theme-tile')
            content=box(True)
            preview=G.DrawingArea()
            preview.set_size_request(142,54)
            preview.connect('draw',self.preview,i)
            content.add(preview)
            line=box()
            line.add(G.Label(label=title,xalign=0))
            mark=G.Label(label=' ')
            line.pack_end(mark,False,False,0)
            content.add(line)
            tile.add(content)
            tile.connect('toggled',self.theme,i)
            self.tiles.append(tile)
            self.marks.append(mark)
            grid.attach(tile,i%3,i//3,1,1)
        saved=self.config.read_text().strip() if self.config.exists() else '0'
        i=int(saved) if saved in list(map(str,range(len(self.tiles)))) else 0
        if i:self.tiles[i].set_active(True)
        else:self.theme(first,0)
        return grid

    def preview(self,w,c,i):
        width=w.get_allocated_width()
        base,panel,accent=self.palettes[i]
        def color(hexcode,alpha=1):
            c.set_source_rgba(*(int(hexcode[k:k+2],16)/255 for k in (1,3,5)),alpha)
        def rect(x,y,width,height,shade,alpha=1):
            color(shade,alpha)
            c.rectangle(x,y,width,height)
            c.fill()
        rect(0,0,width,54,base)
        side=int(width*.26)
        rect(0,0,side,54,panel)
        rect(6,8,side-12,7,accent,.32)
        rect(6,8,3,7,accent)
        for y in [22,31,40]:rect(9,y,side-19,3,accent,.48)
        rect(side+7,7,width-side-14,40,panel)
        for j in range(1,5):rect(side+7,7+j*8,width-side-14,1,accent,.13)
        for j,v in enumerate([8,12,9,24,16,20,12,14,30,23,28,19,22]):
            c.line_to(side+10+j*(width-side-20)/12,44-v)
        color(accent)
        c.set_line_width(2)
        c.stroke_preserve()
        c.line_to(width-10,45)
        c.line_to(side+10,45)
        color(accent,.18)
        c.fill()
        if i==0:
            rect(0,0,width/2,54,'#102337',.55)
        if self.tiles[i].get_active():
            color(accent)
            c.rectangle(1,1,width-2,52)
            c.stroke()

    def theme(self,b,i):
        if not b.get_active():return
        for n,mark in enumerate(self.marks):
            mark.set_text('✓' if n==i else ' ')
            self.tiles[n].queue_draw()
        name,dark=self.original if not i else ('Adwaita',i>=2 and i not in (7,8,9))
        self.settings.set_property('gtk-theme-name',name)
        self.settings.set_property('gtk-application-prefer-dark-theme',dark)
        style=''
        if i>=3:
            base,panel,accent=self.palettes[i]
            fg='#f3f6fa' if dark else '#16232d'
            style=f'''
            window,treeview,viewport {{background-color:{base};color:{fg};}}
            headerbar,#nav,button,entry,treeview header button {{background-image:none;background-color:{panel};color:{fg};}}
            #nav button:checked,button:hover,treeview:selected {{background-color:mix({panel},{accent},0.26);color:{fg};}}
            #nav button:checked {{box-shadow:inset 3px 0 {accent};}}
            #title,#heading {{color:{accent};}}
            '''
        accent=self.palettes[i][2]
        style+=f'''#theme-tile {{padding:8px;border-radius:9px;}}
        #theme-tile:checked {{box-shadow:inset 0 0 0 2px {accent};}}'''
        self.palette.load_from_data(style.encode())
        self.config.parent.mkdir(exist_ok=True,parents=True)
        self.config.write_text(str(i))

    def switch(self,b,i,title):
        if b.get_active():
            self.status.set_visible(i!=1)
            self.index=i
            self.stack.set_visible_child_name(str(i))
            self.titlebar.set_text(tr(title))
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
        self.status.show()
        self.status.set_text(msg)

    def update_data(self,d,services):
        self.busy=False
        old=self.prev or d
        dt=max(.001,d[0]-old[0])
        ticks=max(1,d[1]-old[1])
        cpu=100*(1-(d[2]-old[2])/ticks) if self.prev else 0
        ram=100*(1-d[4]/d[3])
        rates=[max(0,(sum(d[i])-sum(old[i]))/dt/1048576) for i in (5,6)]
        self.stats.set_text(tr(f'ЦП   {cpu:.1f}%        Память   {ram:.1f}%        Сеть   {rates[0]:.2f} МиБ/с        Диски   {rates[1]:.2f} МиБ/с'))
        for i,(title,value) in enumerate(zip([tr('ЦП'),tr('Память'),tr('Сеть • приём и передача'),tr('Диски • чтение и запись')],[cpu,ram,*rates])):
            self.history[i].append(value)
        self.devices(d,old,dt)
        procview=self.tables[0][0]
        procview.get_column(2).set_title(tr(f'{cpu:.0f}%\nЦП'))
        procview.get_column(3).set_title(tr(f'{ram:.0f}%\nПамять'))
        procview.get_column(4).set_title(tr(f'{rates[1]*1.048576:.1f} МБ/с\nДиск'))
        procview.get_column(5).set_title(tr(f'{rates[0]*8.388608:.1f} Мбит/с\nСеть'))
        speeds=monitor.throughput(d[13],old[13] if self.prev else {},dt)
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
            if not flat and pid==os.getpid():name="PulseDesk"
            rows.append([name,pid,user,round(load,2),round(rss,1),dict(R=tr('Работает'),S=tr('Ожидание'),T=tr('Пауза'),Z=tr('Зомби'),I=tr('Простой'),D=tr('Ввод-вывод')).get(state,state),nice,start])
        self.map_windows(rows)
        self.data={0:[r+speeds[f"{r[1]}:{r[7]}"]+[float(max(self.gpu.get(str(r[1]),-1),self.drm_gpu.get(str(r[1]),-1)))] for r in rows],2:[[k,round(v,2)] for k,v in self.totals.items()],3:[[a,tr(b),c] for a,b,c in self.startup],5:rows,4:[[k,n,round(c,2),round(m,1)] for k,(n,c,m) in users.items()],6:[[r[0],r[2],r[3]] for r in services if len(r)>=4]}
        self.prev=d
        self.refresh()
        self.update_hardware(d,old)
        self.record(cpu,ram,rates)
        self.sample_time=time.monotonic()
        self.status.set_text(tr(f'{len(rows)} процессов    •    Доступно {d[4]/1048576:.1f} из {d[3]/1048576:.1f} ГиБ'))
        self.render()

    def render(self):
        if not self.prev or self.index not in self.tables:return
        v,m=self.tables[self.index]
        q=self.search.get_text().casefold()
        key=lambda r:(r[1],r[7]) if self.index in (0,5) else r[2] if self.index==3 else r[0]
        desired={key(r):r for r in self.data[self.index] if q in ' '.join(map(str,r[:3])).casefold() or (self.index==0 and q in self.process_title(r).casefold())}
        if self.index==0:return self.processes(v,desired)
        existing=[(key(r),r.iter) for r in m]
        for k,it in existing:
            row=desired.pop(k,None)
            if row is None:m.remove(it)
            elif list(m[it])!=row:m.set(it,list(range(len(row))),row)
        for row in desired.values():m.append(row)

    def draw(self,w,c,i):
        width,height=w.get_allocated_width(),w.get_allocated_height()
        values=self.history[i]
        peak=100 if i<2 or (i>=4 and self.extra[i][3]=='%') else max(1 if i>=4 else .01,max(values))
        color=[(.04,.58,.78),(.16,.45,.98),(.85,.1,.35),(.42,.58,.06)][i] if i<4 else ((.65,.36,.92) if self.extra[i][0].startswith(tr("ГП")) else (.42,.66,.08))
        c.set_source_rgba(*color,.22)
        c.set_line_width(1)
        c.rectangle(.5,.5,width-1,height-1)
        c.stroke()
        for j in range(1,10):
            c.move_to(width*j/10,0);c.line_to(width*j/10,height)
            c.move_to(0,height*j/10);c.line_to(width,height*j/10)
        c.stroke()
        shift=max(0,1-(time.monotonic()-self.sample_time)) if self.options.get('smooth',True) and not self.pause.get_active() else 0
        for j,v in enumerate(values):c.line_to(width*(j+shift)/59,height*(1-v/peak))
        c.set_source_rgb(*color)
        c.set_line_width(1.1)
        c.stroke_preserve()
        c.line_to(width,height);c.line_to(0,height)
        c.set_source_rgba(*color,.24)
        c.fill()

    def install_version(self,tag):
        if getattr(self,'installing',False):return
        self.installing=True
        dialog=G.Dialog(title='PulseDesk '+tag,transient_for=self,modal=True)
        dialog.set_deletable(False)
        bar=G.ProgressBar(show_text=True)
        bar.set_size_request(360,32)
        dialog.get_content_area().add(bar)
        dialog.show_all()
        def done(error):
            dialog.destroy()
            self.installing=False
            if error:self.alert(error)
            else:
                import sys
                os.execv(sys.executable,[sys.executable,str(updater.ROOT/'current/pulsedesk.py')])
        def worker():
            try:
                updater.install(tag,lambda p:GLib.idle_add(bar.set_fraction,p))
                GLib.idle_add(done,None)
            except Exception as e:GLib.idle_add(done,str(e))
        threading.Thread(target=worker,daemon=True).start()

    def end_tree(self,row):
        try:
            nodes=backend('process_tree',row[1],row[7])
            d=G.Dialog(title=tr('Завершить дерево'),transient_for=self,modal=True)
            d.add_buttons(tr('Отмена'),0,tr('Завершить'),1)
            scroll=G.ScrolledWindow()
            scroll.set_size_request(420,280)
            scroll.add(G.Label(label='\n'.join(f'{pid}   {name}   ← {ppid}' for pid,_,name,ppid in nodes),xalign=0,yalign=0))
            d.get_content_area().add(scroll)
            d.show_all()
            ok=d.run()==1
            d.destroy()
            if ok:
                failed=[]
                for pid,stamp,name,_ in reversed(nodes):
                    try:backend('control',pid,stamp,'TERM')
                    except Exception:failed.append(str(pid))
                if failed:self.alert('SIGTERM · '+', '.join(failed))
        except Exception as e:self.alert(e)

    def diagnostics(self):
        if not self.diagnostic_busy:
            self.diagnostic_busy=True
            def worker():
                try:
                    if time.monotonic()>=self.next_smart:
                        self.smart=backend('smart')
                        self.next_smart=time.monotonic()+60
                    snapshot=backend('drm_stats')
                    self.drm_gpu=monitor.drm_load(self.drm_previous,snapshot)
                    self.drm_previous=snapshot
                    if self.prev and any('NVIDIA' in g[0] for g in self.prev[12].values()):
                        self.gpu=backend('gpu_tasks')
                except Exception:self.gpu={}
                finally:self.diagnostic_busy=False
            threading.Thread(target=worker,daemon=True).start()
        return True

    def record(self,cpu,ram,rates):
        if self.timeline:
            try:self.timeline.append([cpu,ram,*rates])
            except Exception as e:
                self.timeline=None
                self.alert(e)
        if self.options.get('live',False):self.update_tray(cpu)
        elif self.tray_live:self.update_tray(None)
        self.tray_live=self.options.get('live',False)
        if not self.options.get('alerts',False):
            self.high={}
            return
        temps=[v for k,v in self.prev[14][0].items() if 'coretemp' in k or 'k10temp' in k]
        for title,val,key,default,unit in [('CPU',cpu,'load',95,'%'),('RAM',ram,'ram',95,'%'),('CPU °C',max(temps or [0]),'temp',90,'°C')]:
            now=time.monotonic()
            if val<self.options.get(key,default):
                self.high.pop(key,None)
            elif now-self.high.setdefault(key,now)>=10 and now-self.notified.get(key,-1000)>=300:
                from gi.repository import Gio
                note=Gio.Notification.new('PulseDesk')
                note.set_body(f'{title}   {val:.1f} {unit}')
                self.get_application().send_notification(key,note)
                self.notified[key]=now

    def desktop_controls(self):
        self.blur=None
        self.glass=G.CssProvider()
        G.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(),self.glass,850)
        self.connect('map-event',lambda *_:GLib.idle_add(self.set_glass) and False)
        self.connect('unmap-event',self.release_effect)
        self.pages[7].add(button('Ctrl+Shift+Esc  ·  KDE / GNOME',self.assign_shortcut))
        self.pages[7].add(button('Прозрачность и размытие',self.effects))
        self.drm_previous=None
        self.drm_gpu={}

    def release_effect(self,*args):
        if self.blur and self.blur.effect:
            self.blur.marshal(self.blur.effect,0,None,1,1)
            self.blur.effect=None
        return False

    def assign_shortcut(self):
        try:self.alert(backend('shortcut'))
        except Exception as e:self.alert(e)

    def set_glass(self):
        level=self.options.get('transparent',0)
        blur=self.options.get('blur',False)
        self.glass.load_from_data(('window.background, #nav, treeview.view, viewport {background-color:alpha(@theme_bg_color,%.2f);}'%(1-level/100) if level else '').encode())
        self.set_opacity(1-level/400)
        if self.get_mapped() and (self.blur or blur):
            try:
                if self.blur is None and 'wayland' in type(self.get_display()).__name__.lower():
                    import tray
                    self.blur=tray.WaylandBlur(self)
                self.blur_active=bool(self.blur and self.blur.apply(blur))
            except Exception:self.blur_active=False
        return False

    def effects(self):
        d=G.Dialog(title=tr('Прозрачность и размытие'),transient_for=self,modal=True)
        area=d.get_content_area()
        area.set_spacing(12)
        area.set_border_width(18)
        scale=G.Scale.new_with_range(G.Orientation.HORIZONTAL,0,40,1)
        scale.set_size_request(360,-1)
        scale.set_value(self.options.get('transparent',0))
        toggle=G.CheckButton(label=tr('Размытие')+' · Wayland')
        toggle.set_active(self.options.get('blur',False))
        note=G.Label()
        def update(*args):
            self.options['blur']=toggle.get_active()
            if toggle.get_active() and not scale.get_value() and args and args[0]==toggle:
                scale.set_value(20)
            self.save_option('transparent',int(scale.get_value()))
            self.set_glass()
            note.set_text('ext_background_effect_v1 · '+tr('Нет данных') if toggle.get_active() and not getattr(self,'blur_active',False) else '')
        scale.connect('value-changed',update)
        toggle.connect('toggled',update)
        for item in (G.Label(label=tr('Прозрачность')+' %',xalign=0),scale,toggle,note):area.add(item)
        d.add_button('OK',1)
        d.show_all()
        d.run()
        d.destroy()

    def fps_window(self):
        w=G.Window(title='PulseDesk · FPS',transient_for=self,destroy_with_parent=True)
        w.set_default_size(630,370)
        content=box(True)
        content.set_border_width(18)
        w.add(content)
        info=G.Label(xalign=0,ellipsize=3)
        info.set_name('title')
        content.add(info)
        chart=G.DrawingArea()
        chart.set_size_request(400,145)
        content.pack_start(chart,True,True,0)
        summary=G.Label(xalign=0)
        content.add(summary)
        content.add(G.Label(label='Vulkan · MangoHud     Shift + F2   →   30 s      ~/.cache/pulsedesk/fps',xalign=0))
        line=box()
        entry=G.Entry(placeholder_text=tr('Команда и аргументы'))
        line.pack_start(entry,True,True,0)
        def launch(mode):
            try:
                result=backend('fps_launch',entry.get_text(),mode)
                if mode=='steam':
                    G.Clipboard.get(Gdk.SELECTION_CLIPBOARD).set_text(result,-1)
                    steam.set_label('✓ Steam')
            except Exception as e:self.alert(e)
        line.add(button(tr('Запустить'),lambda:launch('game')))
        steam=button(tr('Копировать для Steam'),lambda:launch('steam'))
        line.add(steam)
        content.add(line)
        values=[]
        def plot(area,c):
            width,height=area.get_allocated_width(),area.get_allocated_height()
            peak=max([60]+values)
            c.set_source_rgba(.2,.55,.9,.22)
            for j in range(11):
                c.move_to(0,height*j/10)
                c.line_to(width,height*j/10)
            c.stroke()
            c.set_line_width(2)
            c.set_source_rgb(.1,.68,.68)
            for j,v in enumerate(values):
                c.line_to(width*j/max(1,len(values)-1),height*(1-v/peak))
            c.stroke()
        chart.connect('draw',plot)
        def refresh():
            if not w.get_visible():return False
            try:
                name,frames,age=backend('fps_read')
                values[:]=frames
                info.set_text(name or tr('Нет данных'))
                if values:
                    summary.set_text(f'{values[-1]:.1f} FPS    ·    min {min(values):.1f}    ·    Ø {sum(values)/len(values):.1f}    ·    max {max(values):.1f}    ·    {age} s')
                chart.queue_draw()
            except Exception as e:info.set_text(str(e))
            return True
        w.show_all()
        refresh()
        GLib.timeout_add(1000,refresh)

    def preferences(self):
        d=G.Dialog(title=tr('Уведомления и графики'),transient_for=self,modal=True)
        area=d.get_content_area()
        area.set_spacing(10)
        area.set_border_width(18)
        for key,title,default in [('live','ЦП в лотке',False),('smooth','Плавные графики',True),('alerts','Уведомления',False)]:
            b=G.CheckButton(label=tr(title))
            b.set_active(self.options.get(key,default))
            b.connect('toggled',lambda widget,k=key:self.save_option(k,widget.get_active()))
            area.add(b)
        for key,title,default in [('load','CPU %',95),('ram','RAM %',95),('temp','CPU °C',90)]:
            line=box()
            line.add(G.Label(label=title))
            spin=G.SpinButton.new_with_range(1,110 if key=='temp' else 100,1)
            spin.set_value(self.options.get(key,default))
            spin.connect('value-changed',lambda widget,k=key:self.save_option(k,widget.get_value_as_int()))
            line.pack_end(spin,False,False,0)
            area.add(line)
        d.add_button('OK',1)
        d.show_all()
        d.run()
        d.destroy()

    def animate(self):
        if self.index==1 and self.is_visible() and self.options.get('smooth',True):
            self.large.queue_draw()
            for _,_,chart in self.charts:chart.queue_draw()
        return True

    def timeline_window(self):
        if not self.timeline:return self.alert(tr('Нет данных'))
        w=G.Window(title=tr('История нагрузки'),transient_for=self,destroy_with_parent=True)
        w.set_default_size(700,380)
        body=box(True)
        body.set_border_width(18)
        w.add(body)
        line=box()
        body.add(line)
        chart=G.DrawingArea()
        body.pack_start(chart,True,True,0)
        summary=G.Label(xalign=0)
        body.add(summary)
        period,metric=G.ComboBoxText(),G.ComboBoxText()
        def refresh(*args):
            if not w.get_visible() and not args:return False
            chart.queue_draw()
            return True
        for b,labels in [(period,['1 h','24 h','7 d']),(metric,self.names)]:
            for title in labels:b.append_text(title)
            b.set_active(0)
            b.connect('changed',refresh)
            line.add(b)
        def plot(widget,c):
            i=metric.get_active()
            minutes=[60,1440,10080][period.get_active()]
            count,points=self.timeline.series(minutes,i)
            width,height=widget.get_allocated_width(),widget.get_allocated_height()
            vals=[x[1] for x in points]
            if not vals:return
            unit='%' if i<2 else tr('МиБ/с')
            peak=100 if i<2 else max(.01,max(vals))
            c.set_source_rgba(.2,.54,.9,.22)
            for j in range(11):
                c.move_to(0,height*j/10);c.line_to(width,height*j/10)
            c.stroke()
            c.set_source_rgb(.15,.55,.92)
            for j,val in points:
                h=max(2,height*val/peak)
                c.rectangle(j*width/count,height-h,max(1,width/count-.5),h)
            c.fill()
            left=time.strftime('%d.%m %H:%M',time.localtime(time.time()-minutes*60))
            right=time.strftime('%d.%m %H:%M')
            summary.set_text(f'{left}   —   {right}       min {min(vals):.2f}    max {max(vals):.2f} {unit}')
        chart.connect('draw',plot)
        w.show_all()
        GLib.timeout_add_seconds(30,refresh)

    def setup_features(self,top):
        self.smart={}
        self.gpu={}
        self.next_smart=0
        self.diagnostic_busy=self.tray_live=False
        self.notified={}
        self.high={}
        self.sample_time=time.monotonic()
        try:self.timeline=timeline.Timeline(self.config.parent/'pulsedesk/history.sqlite')
        except Exception:self.timeline=None
        self.connect('destroy',lambda *_:self.timeline.flush() if self.timeline else None)
        GLib.timeout_add(3000,self.diagnostics)
        GLib.timeout_add(60,self.animate)
        self.cores={}
        self.panels={}
        self.pref_file=self.config.with_name('pulsedesk-options.json')
        try:self.options=json.loads(self.pref_file.read_text())
        except (OSError,ValueError):self.options={}
        self.tables[0][0].connect('button-press-event',self.context)
        self.tables[5][0].connect('button-press-event',self.context)
        self.connect('key-press-event',self.hotkey)
        self.action_menu=G.Button(label='•••')
        self.action_menu.connect('clicked',self.tools_menu)
        top.pack_end(self.action_menu,False,False,0)
        bar=box()
        for title,flag in [('Включить','1'),('Отключить','0')]:
            bar.add(button(title,lambda f=flag:self.toggle_entry(f)))
        self.pages[3].add(bar)
        controls=box()
        controls.add(button('Оборудование и датчики',lambda:self.panel('hardware')))
        controls.add(button('История нагрузки',self.timeline_window))
        controls.add(button('FPS',self.fps_window))
        self.pages[1].add(controls)
        self.desktop_controls()
        self.pages[7].add(button('Уведомления и графики',self.preferences))
        self.updates=G.CheckButton(label='Проверять обновления при запуске')
        self.updates.set_active(self.options.get('updates',False))
        self.updates.connect('toggled',lambda b:self.save_option('updates',b.get_active()))
        self.pages[7].add(self.updates)
        self.pages[7].add(button('Проверить обновления',lambda:self.check_update(False)))
        if 'gpu_column' not in self.options:
            for old in (7,6):
                if str(old) in self.options:self.options[str(old+1)]=self.options.pop(str(old))
            self.save_option('gpu_column',True)
        for i,col in enumerate(self.tables[0][0].get_columns()):
            if i:col.set_visible(self.options.get(str(i),True))
        if self.updates.get_active():GLib.timeout_add_seconds(4,self.check_update,True)

    def save_option(self,key,value):
        self.options[key]=value
        self.pref_file.write_text(json.dumps(self.options))

    def hotkey(self,w,e):
        if e.state & Gdk.ModifierType.CONTROL_MASK:
            key=Gdk.keyval_to_lower(e.keyval)
            if key==Gdk.KEY_f and self.search.get_visible():self.search.grab_focus()
            elif key==Gdk.KEY_m:self.panel('mini')
            elif key==Gdk.KEY_h:self.panel('hardware')
            elif key==Gdk.KEY_n:self.launch()
            else:return False
            return True
        return False

    def tools_menu(self,b):
        menu=G.Menu()
        for title,mode in [('Мини-монитор  ·  Ctrl+M','mini'),('Оборудование и датчики  ·  Ctrl+H','hardware')]:
            item=G.MenuItem(label=tr(title))
            item.connect('activate',lambda _,m=mode:self.panel(m))
            menu.append(item)
        menu.append(G.SeparatorMenuItem())
        for i,col in enumerate(self.tables[0][0].get_columns()):
            if not i:continue
            item=G.CheckMenuItem(label=col.get_title().splitlines()[-1])
            item.set_active(col.get_visible())
            def changed(it,c=col,k=i):
                c.set_visible(it.get_active())
                self.save_option(str(k),it.get_active())
            item.connect('toggled',changed)
            menu.append(item)
        self.popup=menu
        menu.show_all()
        menu.popup_at_widget(b,Gdk.Gravity.SOUTH_EAST,Gdk.Gravity.NORTH_EAST,None)

    def context(self,v,event):
        if event.button!=3:return False
        hit=v.get_path_at_pos(int(event.x),int(event.y))
        if not hit:return False
        path=hit[0]
        v.set_cursor(path)
        row=list(v.get_model()[path])
        if not row[1]:
            if v.row_expanded(path):v.collapse_row(path)
            else:v.expand_row(path,False)
            return True
        menu=G.Menu()
        for title,op in [('Завершить дерево','tree'),('Копировать PID','pid'),('Открыть папку','folder'),('Приостановить','STOP'),('Продолжить','CONT'),('Снизить приоритет','nice'),('Завершить','TERM'),('Принудительно','KILL')]:
            item=G.MenuItem(label=tr(title))
            item.connect('activate',lambda _,o=op,l=title:self.process_command(row,o,tr(l)))
            menu.append(item)
        self.popup=menu
        menu.show_all()
        menu.popup_at_pointer(event)
        return True

    def process_command(self,row,op,label):
        if op=='tree':return self.end_tree(row)
        if op=='pid':
            G.Clipboard.get(Gdk.SELECTION_CLIPBOARD).set_text(str(row[1]),-1)
        elif op=='folder':
            try:
                path=backend('executable',row[1],row[7])
                subprocess.Popen(host+['xdg-open',str(Path(path).parent)])
            except Exception as e:self.alert(e)
        else:self.action(op,label,row)

    def toggle_entry(self,flag):
        m,it=self.tables[3][0].get_selection().get_selected()
        if it is None:return self.status.set_text(tr('Выберите строку'))
        name=m[it][2]
        title=tr('Включить' if flag=='1' else 'Отключить')
        dialog=G.MessageDialog(transient_for=self,modal=True,buttons=G.ButtonsType.OK_CANCEL,text=f'{title} — {name}?')
        ok=dialog.run()==G.ResponseType.OK
        dialog.destroy()
        if ok:
            try:
                backend('toggle_startup',name,flag)
                self.startup=backend('startup')
                self.data[3]=[[a,tr(b),c] for a,b,c in self.startup]
                self.render()
            except Exception as e:self.alert(e)

    def check_update(self,automatic):
        def done(tag,error):
            if error:
                if not automatic:self.alert(error)
                return
            newer=tuple(map(int,tag[1:].split('.')))>updater.version("v"+updater.VERSION)
            if not newer:
                if not automatic:self.alert(tr('Установлена последняя версия'))
                return
            dialog=G.MessageDialog(transient_for=self,modal=True,buttons=G.ButtonsType.CANCEL,text='PulseDesk '+tag)
            dialog.add_button(tr('Открыть релиз'),1)
            if updater.supported():dialog.add_button(tr('Установить и перезапустить'),2)
            result=dialog.run()
            if result==2:GLib.idle_add(self.install_version,tag)
            if result==1:
                G.show_uri_on_window(self,'https://github.com/canek565/PulseDesk/releases/tag/'+tag,Gdk.CURRENT_TIME)
            dialog.destroy()
        def worker():
            try:GLib.idle_add(done,backend('latest'),None)
            except Exception as e:GLib.idle_add(done,None,str(e))
        threading.Thread(target=worker,daemon=True).start()
        return False

    def panel(self,mode):
        if mode in self.panels:
            self.panels[mode][0].present()
            return
        mini=mode=='mini'
        w=G.Window(title='PulseDesk · '+tr('Мини-монитор' if mini else 'Оборудование и датчики'),transient_for=self,destroy_with_parent=True)
        w.set_keep_above(mini)
        w.set_default_size(325 if mini else 740,175 if mini else 590)
        content=box(True)
        content.set_border_width(14)
        info=G.Label(xalign=0,selectable=True)
        content.add(info)
        graph=G.DrawingArea()
        graph.set_size_request(280,90 if mini else 245)
        graph.connect('draw',lambda area,c:self.draw(area,c,0) if mini else self.draw_cores(area,c))
        content.pack_start(graph,True,True,0)
        sensors=G.Label(xalign=0,selectable=True)
        if not mini:
            scroll=G.ScrolledWindow()
            scroll.set_size_request(-1,145)
            scroll.add(sensors)
            content.pack_start(scroll,True,True,0)
        w.add(content)
        self.panels[mode]=(w,info,graph,sensors)
        w.connect('destroy',lambda *_:self.panels.pop(mode,None))
        self.refresh_panels()
        w.show_all()

    def draw_cores(self,area,c):
        import math
        if not self.cores:return
        cols=math.ceil(math.sqrt(len(self.cores)*1.6))
        width=area.get_allocated_width()/cols
        height=area.get_allocated_height()/math.ceil(len(self.cores)/cols)
        for j,(name,values) in enumerate(self.cores.items()):
            c.save()
            c.translate((j%cols)*width,(j//cols)*height)
            c.rectangle(1,1,width-3,height-3)
            c.clip()
            c.set_source_rgba(.18,.57,.88,.13)
            c.paint()
            c.set_source_rgb(.2,.55,.92)
            c.set_line_width(1.5)
            for k,val in enumerate(values):c.line_to(k*width/59,height-3-val*(height-5)/100)
            c.stroke()
            color=area.get_style_context().get_color(area.get_state_flags())
            c.set_source_rgb(color.red,color.green,color.blue)
            c.move_to(5,15)
            c.set_font_size(11)
            c.show_text(f'{name}   {values[-1]:.0f}%')
            c.restore()

    def refresh_panels(self):
        if not self.prev:return
        d=self.prev
        temps,_,specs,kernel=d[14]
        for mode,(_,info,graph,sensors) in self.panels.items():
            if mode=='mini':
                info.set_text(tr(f'ЦП   {self.history[0][-1]:.1f}%       Память   {self.history[1][-1]:.1f}%\nДиск   {self.history[3][-1]:.2f} МиБ/с     Сеть   {self.history[2][-1]:.2f} МиБ/с'))
            else:
                info.set_text(f'{d[10][0]}  ·  {d[3]/1048576:.1f} GiB\n{specs[0]}\nBIOS   {specs[1]}\nLinux   {kernel}')
                lines=[f'{name}     {temp:.1f} °C' for name,temp in temps.items()]
                lines.extend(f'{gpu[0]}    {tr(gpu[3])}' for gpu in d[12].values())
                sensors.set_text('\n'.join(lines) or tr('Нет данных'))
            graph.queue_draw()

    def update_hardware(self,d,old):
        for name,(total,idle) in d[14][1].items():
            t,i=old[14][1].get(name,(total,idle))
            value=100*(1-(idle-i)/(total-t)) if total>t else 0
            self.cores.setdefault(name,deque([0]*60,maxlen=60)).append(max(0,min(100,value)))
        self.refresh_panels()
        temps=d[14][0]
        cpu=[v for k,v in temps.items() if 'Package id' in k or 'Tctl' in k]
        if cpu:
            self.charts[0][1].set_text(self.charts[0][1].get_text()+f'\n{max(cpu):.0f} °C')

    def action(self,op,label,row=None):
        proc=row is not None or self.index==0
        if row is None:
            m,it=self.tables[self.index][0].get_selection().get_selected()
            if it is None:return self.status.set_text(tr('Выберите строку'))
            row=list(m[it])
        if proc and not row[1]:
            self.tables[0][0].expand_row(m.get_path(it),False)
            self.status.set_text(tr('Выберите отдельный процесс внутри группы'))
            return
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
        d=G.Dialog(title=tr('Запустить задачу'),transient_for=self,modal=True)
        d.add_buttons(tr('Отмена'),0,tr('Запустить'),1)
        entry=G.Entry(placeholder_text=tr('Команда и аргументы'),width_chars=45)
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
