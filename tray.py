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

class WaylandBlur:
    """Optional ext_background_effect_v1 on the existing GTK Wayland surface."""
    def __init__(self,window):
        import ctypes as ct
        from ctypes import c_void_p as ptr,c_uint32 as uint,c_char_p as string,c_int
        self.window=window
        self.ptr=ptr
        self.ct=ct
        class Message(ct.Structure):
            _fields_=[('name',string),('signature',string),('types',ptr)]
        class Interface(ct.Structure):
            _fields_=[('name',string),('version',c_int),('count',c_int),('requests',ct.POINTER(Message)),('events',c_int),('signals',ct.POINTER(Message))]
        self.wl=wl=ct.CDLL('libwayland-client.so.0')
        gdk=ct.CDLL('libgdk-3.so.0')
        def native(lib,name,args,result):
            f=getattr(lib,name)
            f.argtypes=args
            f.restype=result
            return f
        self.marshal=native(wl,'wl_proxy_marshal_flags',[ptr,uint,ptr,uint,uint],ptr)
        self.destroy=native(wl,'wl_proxy_destroy',[ptr],None)
        self.listener=native(wl,'wl_proxy_add_listener',[ptr,ptr,ptr],c_int)
        self.roundtrip=native(wl,'wl_display_roundtrip',[ptr],c_int)
        self.surface=native(gdk,'gdk_wayland_window_get_wl_surface',[ptr],ptr)
        self.display=native(gdk,'gdk_wayland_display_get_wl_display',[ptr],ptr)(hash(window.get_display()))
        self.interfaces={}
        for key in ('wl_registry','wl_compositor','wl_region','wl_surface'):
            self.interfaces[key]=Interface.in_dll(wl,key+'_interface')
        self.effect_type=Interface(b'ext_background_effect_surface_v1',1,2,
            (Message*2)(Message(b'destroy',b'',None),Message(b'set_blur_region',b'?o',None)),0,None)
        self.manager_type=Interface(b'ext_background_effect_manager_v1',1,2,
            (Message*2)(Message(b'destroy',b'',None),Message(b'get_background_effect',b'no',None)),
            1,(Message*1)(Message(b'capabilities',b'u',None)))
        self.interfaces['ext_background_effect_manager_v1']=self.manager_type
        self.objects={}
        self.capability=0
        self.effect=None
        def registry_event(data,registry,name,kind,version):
            key=kind.decode()
            if key in ('wl_compositor','ext_background_effect_manager_v1') and key not in self.objects:
                obj=self.marshal(registry,0,ct.byref(self.interfaces[key]),1,0,uint(name),string(kind),uint(1),ptr())
                self.objects[key]=obj
                if key!='wl_compositor':self.listener(obj,self.events,None)
        def callbacks(*funcs):
            self.refs.extend(funcs)
            return (ptr*len(funcs))(*(ct.cast(f,ptr) for f in funcs))
        self.refs=[]
        self.events=callbacks(ct.CFUNCTYPE(None,ptr,ptr,uint)(lambda d,o,n:setattr(self,'capability',n)))
        self.registry_events=callbacks(ct.CFUNCTYPE(None,ptr,ptr,uint,string,uint)(registry_event),ct.CFUNCTYPE(None,ptr,ptr,uint)(lambda *args:None))
        registry=self.marshal(self.display,1,ct.byref(self.interfaces['wl_registry']),1,0,ptr())
        self.listener(registry,self.registry_events,None)
        self.roundtrip(self.display)
        self.roundtrip(self.display)
        self.destroy(registry)

    def apply(self,on):
        if not self.capability&1:return False
        surface=self.surface(hash(self.window.get_window()))
        if not surface:return False
        if self.effect and surface!=self.last_surface:
            self.marshal(self.effect,0,None,1,1)
            self.effect=None
        if not self.effect:
            self.effect=self.marshal(self.objects['ext_background_effect_manager_v1'],1,self.ct.byref(self.effect_type),1,0,self.ptr(),self.ptr(surface))
            self.last_surface=surface
        region=None
        if on:
            region=self.marshal(self.objects['wl_compositor'],1,self.ct.byref(self.interfaces['wl_region']),1,0,self.ptr())
            self.marshal(region,1,None,1,0,0,0,32768,32768)
        self.marshal(self.effect,1,None,1,0,self.ptr(region))
        if region:self.marshal(region,0,None,1,1)
        self.window.queue_draw()
        return True
