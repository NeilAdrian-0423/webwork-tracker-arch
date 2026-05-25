# Maintainer: local build — repackaged WebWork Tracker .deb with Arch fixes
# Bundles: crash fix (zero-init malloc shim), locale fix (C.UTF-8), and a
# grim-backed screenshot bridge for Wayland. Works on X11 (Openbox, etc.) and
# Wayland (Hyprland, Sway, other wlroots compositors).
pkgname=webwork-tracker
pkgver=6.15.5
pkgrel=2
pkgdesc="WebWork time tracker (Arch-patched: crash/locale fixes + Wayland screenshot bridge)"
arch=('x86_64')
url="https://www.webwork-tracker.com/"
license=('custom')
depends=('hicolor-icon-theme' 'python-gobject')
optdepends=(
    'grim: screenshot capture on Wayland (Hyprland/Sway/wlroots)'
    'polkit: privilege escalation for the in-app updater'
)
install=webwork-tracker.install
# Don't touch the prebuilt vendor binaries/libraries.
options=('!strip' '!debug' '!lto')
source=(
    "webwork-tracker-${pkgver}.deb"
    "WebWorkTracker.sh"
    "zeromalloc.c"
    "webwork-screenshot-bridge.py"
)
noextract=("webwork-tracker-${pkgver}.deb")
sha256sums=('SKIP' 'SKIP' 'SKIP' 'SKIP')

prepare() {
    cd "$srcdir"
    ar x "webwork-tracker-${pkgver}.deb"
    mkdir -p data
    tar --zstd -xf data.tar.zst -C data
}

build() {
    cd "$srcdir"
    # Zero-initialising malloc shim — neutralises the uninitialised length the
    # upstream timeline code feeds to QString::append (std::bad_alloc on Arch).
    gcc -O2 -fPIC -shared -o zeromalloc.so zeromalloc.c -ldl
}

package() {
    # ---- application payload (/opt) ----
    install -dm755 "$pkgdir/opt"
    cp -a "$srcdir/data/opt/WebWork Tracker" "$pkgdir/opt/WebWork Tracker"

    # Replace upstream launcher with the Arch-fixed one.
    install -m755 "$srcdir/WebWorkTracker.sh" "$pkgdir/opt/WebWork Tracker/WebWorkTracker.sh"

    # Bundle the crash-fix shim alongside the app's own libraries.
    install -m644 "$srcdir/zeromalloc.so" "$pkgdir/opt/WebWork Tracker/lib/zeromalloc.so"

    # Ensure the binaries stay executable.
    chmod 755 "$pkgdir/opt/WebWork Tracker/bin/WebWorkTracker" \
              "$pkgdir/opt/WebWork Tracker/bin/ffmpeg"

    # ---- screenshot bridge ----
    install -Dm755 "$srcdir/webwork-screenshot-bridge.py" \
        "$pkgdir/usr/lib/webwork-tracker/webwork-screenshot-bridge.py"

    # ---- desktop integration ----
    install -Dm644 "$srcdir/data/usr/share/applications/WebWork_Tracker.desktop" \
        "$pkgdir/usr/share/applications/WebWork_Tracker.desktop"

    for size in 16 24 32 48 64 96 128 256 512; do
        install -Dm644 \
            "$srcdir/data/usr/share/icons/hicolor/${size}x${size}/apps/webwork-tracker.png" \
            "$pkgdir/usr/share/icons/hicolor/${size}x${size}/apps/webwork-tracker.png"
    done

    install -Dm644 "$srcdir/data/usr/share/polkit-1/actions/org.webwork-tracker.update.policy" \
        "$pkgdir/usr/share/polkit-1/actions/org.webwork-tracker.update.policy"

    # ---- udev rule: let the tracker read input devices for activity stats ----
    install -dm755 "$pkgdir/usr/lib/udev/rules.d"
    cat > "$pkgdir/usr/lib/udev/rules.d/99-webworktracker-input.rules" <<'EOF'
KERNEL=="event*", MODE="0660", GROUP="input"
KERNEL=="mouse*", MODE="0660", GROUP="input"
EOF
}
