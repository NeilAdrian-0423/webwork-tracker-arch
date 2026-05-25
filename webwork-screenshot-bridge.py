#!/usr/bin/env python3
"""
WebWork Tracker screenshot bridge for wlroots compositors (Hyprland, Sway, etc.)

WebWork's Linux client can only capture screenshots on Wayland by calling the
DBus service that its GNOME Shell extension normally provides:

    bus name : extension.webwork.tracker
    object   : /extension/webwork/tracker
    method   : Screenshot(s path) -> (s)   # saves an image to `path`, returns path

GNOME Shell isn't running under Hyprland, so that service never exists and every
capture fails ("DBus interface not valid"). This program registers the exact same
DBus service and fulfills each Screenshot() call with `grim`, which captures the
real screen on wlroots compositors. Run it inside your Hyprland session.
"""

import os
import subprocess
import sys

import gi
gi.require_version("Gio", "2.0")
gi.require_version("GLib", "2.0")
from gi.repository import Gio, GLib  # noqa: E402

BUS_NAME = "extension.webwork.tracker"
OBJECT_PATH = "/extension/webwork/tracker"
ERROR_NAME = "extension.webwork.tracker.Error"

INTERFACE_XML = """
<node>
  <interface name="extension.webwork.tracker">
    <method name="Screenshot">
      <arg type="s" direction="in" name="path"/>
      <arg type="s" direction="out" name="result"/>
    </method>
  </interface>
</node>
"""


def log(msg):
    print(f"[webwork-bridge] {msg}", flush=True)


def capture(path):
    """Capture the whole screen to `path` with grim. Raises on failure."""
    if not path or path.endswith("/"):
        raise ValueError(f"Invalid file path: {path!r}")

    parent = os.path.dirname(path)
    if parent:
        os.makedirs(parent, exist_ok=True)

    # grim infers the format (png/jpeg) from the file extension. No -o means it
    # captures every output and composites them into one image, matching what the
    # GNOME extension's full-screen capture produced.
    result = subprocess.run(
        ["grim", path],
        capture_output=True,
        text=True,
        timeout=15,
    )
    if result.returncode != 0:
        raise RuntimeError(f"grim failed (exit {result.returncode}): {result.stderr.strip()}")
    if not os.path.exists(path) or os.path.getsize(path) == 0:
        raise RuntimeError(f"grim produced no output at {path}")


def handle_method_call(connection, sender, object_path, interface_name,
                       method_name, parameters, invocation):
    if method_name != "Screenshot":
        invocation.return_dbus_error(ERROR_NAME, f"Unknown method: {method_name}")
        return

    (path,) = parameters.unpack()
    try:
        capture(path)
        log(f"captured -> {path}")
        invocation.return_value(GLib.Variant("(s)", [path]))
    except Exception as e:  # noqa: BLE001 - report any failure back over DBus
        log(f"capture failed for {path}: {e}")
        invocation.return_dbus_error(ERROR_NAME, str(e))


def on_bus_acquired(connection, name):
    node_info = Gio.DBusNodeInfo.new_for_xml(INTERFACE_XML)
    connection.register_object(
        OBJECT_PATH,
        node_info.interfaces[0],
        handle_method_call,
        None,
        None,
    )
    log(f"registered object {OBJECT_PATH}")


def on_name_acquired(connection, name):
    log(f"acquired bus name {name} — ready for WebWork screenshots")


def on_name_lost(connection, name):
    # Most commonly: the real GNOME extension already owns the name, or another
    # copy of this bridge is running.
    log(f"could not own bus name {name} (already taken?) — exiting")
    sys.exit(1)


def main():
    if not GLib.find_program_in_path("grim"):
        log("grim is not installed (sudo pacman -S grim). Exiting.")
        sys.exit(1)

    Gio.bus_own_name(
        Gio.BusType.SESSION,
        BUS_NAME,
        Gio.BusNameOwnerFlags.NONE,
        on_bus_acquired,
        on_name_acquired,
        on_name_lost,
    )
    log("starting…")
    GLib.MainLoop().run()


if __name__ == "__main__":
    main()
