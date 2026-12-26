pkgname=pulsedesk
pkgver=1.0.4
pkgrel=1
pkgdesc='GTK task manager for Linux'
arch=('any')
url='https://github.com/canek565/PulseDesk'
depends=('python-gobject' 'python-cairo' 'gtk3')
package() {
    cd "$startdir"
    DESTDIR="$pkgdir" sh install.sh
}
