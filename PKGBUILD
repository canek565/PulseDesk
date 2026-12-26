pkgname=pulsedesk
pkgver=1.3.1
pkgrel=1
pkgdesc='GTK task manager for Linux'
arch=('any')
url='https://github.com/canek565/PulseDesk'
depends=('python-gobject' 'python-cairo' 'gtk3' 'iproute2')
package() {
    cd "$startdir"
    DESTDIR="$pkgdir" sh install.sh
}
