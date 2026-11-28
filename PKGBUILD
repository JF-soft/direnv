# Maintainer: direnv-python
pkgname=direnv
pkgver=2.38.2
pkgrel=1
pkgdesc="Compatible direnv clone written in Python (standard library only)"
arch=('any')
url="https://github.com/direnv/direnv"
license=('MIT')
depends=('python>=3.11' 'bash')
source=()
sha256sums=()

package() {
  install -Dm755 "$startdir/bin/direnv" "$pkgdir/usr/bin/direnv"
  install -Dm644 "$startdir/stdlib.sh" "$pkgdir/usr/share/direnv/stdlib.sh"
  install -Dm644 "$startdir/LICENSE" "$pkgdir/usr/share/licenses/$pkgname/LICENSE"
  install -dm755 "$pkgdir/usr/share/direnv/tests"
  install -m644 "$startdir/tests/"*.py "$pkgdir/usr/share/direnv/tests/"
}

check() {
  cd "$startdir"
  python3 -m unittest discover tests -v
}
