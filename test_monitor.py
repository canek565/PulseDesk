import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
import monitor

class MonitorTests(unittest.TestCase):
    def test_autostart(self):
        with tempfile.TemporaryDirectory() as root, patch.dict(os.environ,XDG_CONFIG_HOME=root):
            f=Path(root)/'autostart/pulsedesk-test.desktop'
            f.parent.mkdir()
            f.write_text('[Desktop Entry]\nName=Test\nExec=true\nX-GNOME-Autostart-enabled=true\n[Desktop Action Open]\nName=Open\n')
            for enabled,expected in [('0','Отключено'),('1','Включено')]:
                monitor.toggle_startup(f.name,enabled)
                self.assertEqual(next(x[1] for x in monitor.startup() if x[2]==f.name),expected)
                self.assertIn('Exec=true',f.read_text())
                self.assertIn('[Desktop Action Open]\nName=Open',f.read_text())
            with self.assertRaises(ValueError):monitor.toggle_startup('../test.desktop','1')

    def test_rate(self):
        self.assertEqual(monitor.throughput({'a':[2000000,{'k':1000000}]},{'a':[0,{'k':0}]},2)['a'],[1,4])

    def test_cpu(self):
        self.assertTrue(monitor.hardware()[1])


class GraphicsTests(unittest.TestCase):
    def test_amd_and_intel(self):
        before=[1,{'a':['5',{'engine-gfx':0}],'b':['6',{'cycles-rcs':10,'total-cycles-rcs':100}]}]
        after=[2,{'a':['5',{'engine-gfx':340000000}],'b':['6',{'cycles-rcs':50,'total-cycles-rcs':300}]}]
        self.assertEqual(monitor.drm_load(before,after),{'5':34,'6':20})
        self.assertFalse(monitor.drm_load(None,after))
        after[1]['a'][0]='7'
        self.assertNotIn('7',monitor.drm_load(before,after))

    def test_fps(self):
        with tempfile.TemporaryDirectory() as tmp,patch.object(monitor,'fps_dir',return_value=Path(tmp)):
            (Path(tmp)/'test.csv').write_text('system\nfps,frametime\n60.5,16\n30,33\n')
            (Path(tmp)/'test_summary.csv').write_text('fps\n0')
            self.assertEqual(monitor.fps_read()[1],[60.5,30])
if __name__=='__main__':unittest.main()
