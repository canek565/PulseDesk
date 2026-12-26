from pathlib import Path
from gi.repository import GLib,Gio

def register(window,icon):
    bus=Gio.bus_get_sync(Gio.BusType.SESSION,None)
    props={'Category':'SystemServices','Id':icon,'Title':'PulseDesk','Status':'Active','IconName':icon if Path('/.flatpak-info').exists() else 'pulsedesk'}
    from gi.repository import GdkPixbuf
    src=Path(__file__).with_name(icon+'.svg')
    if not src.exists():src=next((base/'icons/hicolor/scalable/apps'/src.name for base in src.parents if (base/'icons/hicolor/scalable/apps'/src.name).exists()),src)
    pixmaps=[]
    for size in (22,32,48):
        img=GdkPixbuf.Pixbuf.new_from_file_at_scale(str(src),size,size,True)
        pixels=img.get_pixels()
        argb=b''.join(pixels[j+3:j+4]+pixels[j:j+3] for j in range(0,len(pixels),4))
        pixmaps.append((size,size,argb))
    xml='<node><interface name="org.kde.StatusNotifierItem">'
    xml+=''.join(f'<property name="{key}" type="s" access="read"/>' for key in props)
    xml+='<property name="IconPixmap" type="a(iiay)" access="read"/>'
    xml+=''.join(f'<method name="{key}"><arg type="i" direction="in"/><arg type="i" direction="in"/></method>' for key in ['Activate','SecondaryActivate','ContextMenu'])
    xml+='<signal name="NewIcon"/><signal name="NewTitle"/>'
    info=Gio.DBusNodeInfo.new_for_xml(xml+'</interface></node>')
    def clicked(conn,sender,path,interface,method,args,reply):
        if window.is_active():window.hide()
        else:window.present()
        reply.return_value(None)
    bus.register_object('/StatusNotifierItem',info.interfaces[0],clicked,lambda *a:GLib.Variant('a(iiay)',pixmaps) if a[-1]=='IconPixmap' else GLib.Variant('s',props[a[-1]]),None)
    def appear(*a):
        bus.call('org.kde.StatusNotifierWatcher','/StatusNotifierWatcher','org.kde.StatusNotifierWatcher','RegisterStatusNotifierItem',GLib.Variant('(s)',('/StatusNotifierItem',)),None,0,-1,None,None)
    Gio.bus_watch_name_on_connection(bus,'org.kde.StatusNotifierWatcher',0,appear,None)
    base=pixmaps.copy()
    def update(load):
        pixmaps.clear()
        props['IconName']='' if load is not None else ('pulsedesk' if not Path('/.flatpak-info').exists() else icon)
        for size,_,raw in base:
            data=bytearray(raw)
            if load is not None:
                for y in range(size*2//3,size*5//6):
                    for x in range(size//8,size*7//8):
                        offset=4*(y*size+x)
                        data[offset:offset+4]=bytes((255,65,245,195) if (x-size//8)<size*.75*load/100 else (255,20,38,73))
            pixmaps.append((size,size,bytes(data)))
        props['Title']='PulseDesk' if load is None else f'PulseDesk · CPU {load:.0f}%'
        for signal in ['NewIcon','NewTitle']:
            bus.emit_signal(None,'/StatusNotifierItem','org.kde.StatusNotifierItem',signal,None)
    window.update_tray=update
