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

if __name__=='__main__':unittest.main()
