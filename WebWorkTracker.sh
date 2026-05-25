#!/bin/sh
# WebWork Tracker launcher (Arch build).
#
# Differences from the upstream .deb launcher, all required to run on Arch:
#   * library/plugin paths are pinned to the *bundled* Qt (no system Qt leak)
#   * LC_ALL=C.UTF-8           -> neutral number/time formatting (upstream throws
#                                 std::bad_alloc parsing timestamps under locales
#                                 that use thousands separators, e.g. fil_PH)
#   * LD_PRELOAD=zeromalloc.so -> zero-initialise the heap so the timeline code's
#                                 uninitialised QString length can't blow up
#   * on Wayland, start the grim screenshot bridge (upstream can only screenshot
#                                 on Wayland via a GNOME-Shell DBus service; the
#                                 bridge supplies that for any wlroots compositor)
BASE_DIR=$(dirname "$(readlink -f "$0")")

export PATH="$BASE_DIR/bin/:$PATH"
export LD_LIBRARY_PATH="$BASE_DIR/lib/:$BASE_DIR"
export QML_IMPORT_PATH="$BASE_DIR/qml/"
export QML2_IMPORT_PATH="$BASE_DIR/qml/"
export QT_PLUGIN_PATH="$BASE_DIR/plugins/"
export QT_QPA_PLATFORM_PLUGIN_PATH="$BASE_DIR/plugins/platforms"
export QTDIR="$BASE_DIR"

export LC_ALL=C.UTF-8
export LD_PRELOAD="$BASE_DIR/lib/zeromalloc.so${LD_PRELOAD:+:$LD_PRELOAD}"

# Wayland screenshot bridge. Not needed on X11, where the app captures the
# screen directly. The bridge exits by itself if it isn't on Wayland or if grim
# is missing, and a second instance exits cleanly, so this is always safe.
if [ "$XDG_SESSION_TYPE" = "wayland" ] && command -v grim >/dev/null 2>&1; then
    if ! pgrep -f webwork-screenshot-bridge >/dev/null 2>&1; then
        setsid python3 /usr/lib/webwork-tracker/webwork-screenshot-bridge.py >/dev/null 2>&1 &
    fi
fi

exec "$BASE_DIR/bin/WebWorkTracker" "$@"
