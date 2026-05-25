# WebWork Tracker on Arch Linux (Hyprland / Wayland + X11)

WebWork Time Tracker ships only a Debian/Ubuntu `.deb` and is built and tested
against Ubuntu. On Arch (and Arch-based distros like CachyOS, Manjaro,
Archcraft) the stock package **crashes the moment you start the timer** and
**can't take screenshots on Wayland**.

This repo repackages the upstream `.deb` into a proper Arch package with three
fixes baked in, so the app actually works on Arch — on both **Wayland**
(Hyprland, Sway, other wlroots compositors) and **X11** (Openbox, etc.).

> **Unofficial, community-made — purely a compatibility fix for Arch users.**
> Not affiliated with or endorsed by WebWork. This does **not** crack, modify,
> or redistribute their application — the proprietary `.deb` is **not** included
> and you must download it yourself with a valid account. All this does is help
> the official client run on Arch. No harm or disrespect to the original
> company intended; if anything, it lets more people use their product.

---

## TL;DR

```sh
# 1. Download the official Linux .deb from https://www.webwork-tracker.com/download/linux
#    and drop it in this folder, named: webwork-tracker-<version>.deb
#    (adjust pkgver in PKGBUILD if your version differs)

# 2. Build + install
makepkg -si

# 3. One-time: allow activity tracking, then log out / back in
sudo usermod -aG input $USER

# 4. On Wayland you also need grim for screenshots
sudo pacman -S grim
```

Launch **WebWork Tracker** from your application menu. Done.

---

## What was broken, and the root cause of each

All of this was found by tracing the stock app on Arch (Hyprland, GNOME 50, and
a friend's Archcraft/Openbox box). The crash reproduced on every Arch machine
but never on Ubuntu.

### 1. Crash on "Start Time" — `std::bad_alloc`  *(the big one)*

The app would die within ~1 minute of starting the timer, sometimes instantly.
The app installs its own signal/terminate handler that swallows the error, so
nothing useful is printed. Running it under `gdb` with a breakpoint on
`__cxa_throw` revealed the exception and the stack:

```
>>> THROW: std::bad_alloc
#1  qBadAlloc()
#3  QString::append(QChar const*, long long)   <-- the long long is a LENGTH
#4  QString::append(QString const&)
#5  ?? (app)                                     <-- in TimelinesController
#7  QObject::event()
... thread "TimelinesContro" -> std::terminate -> abort (SIGABRT)
```

The timeline thread calls `QString::append` with a **garbage length**, so Qt
tries to allocate gigabytes and throws `bad_alloc`. The length comes from
**uninitialised heap memory** — it happens to land on a small/zero value under
Ubuntu's older glibc allocator, but reads as garbage under Arch's glibc 2.43.
A genuine upstream bug that only surfaces off their test platform.

**Fix:** `zeromalloc.so`, an `LD_PRELOAD` shim that zero-initialises every heap
allocation. The uninitialised length then reads as `0` (append nothing) instead
of garbage. `LD_PRELOAD` is wired into the launcher.

### 2. Also a locale crash — `fil_PH` / thousands separators

A second `std::bad_alloc`/throw path triggered while the timeline code parsed
Unix timestamps (large numbers like `1779748062`). Under locales whose
`LC_NUMERIC`/`LC_TIME` use a thousands separator (e.g. `fil_PH`,
`thousands_sep=","`), the number formatting/parsing breaks and throws.

**Fix:** the launcher exports `LC_ALL=C.UTF-8` (period decimal, no grouping,
still UTF-8 text). Needed on both X11 and Wayland.

### 3. Black / missing screenshots on Wayland

The app's Linux client detects `XDG_SESSION_TYPE`:

* **X11** — captures the screen directly. Works out of the box.
* **Wayland** — its *only* capture path is a DBus service
  (`extension.webwork.tracker`, method `Screenshot(path)`) that its **GNOME
  Shell extension** provides. That extension can't load outside GNOME Shell, so
  on Hyprland/Sway every capture failed with
  `LinuxScreenshotHelper: DBus interface not valid`, and the failure cascaded
  into the crash above.

**Fix:** `webwork-screenshot-bridge.py` registers the *exact* same DBus service
the app expects and fulfils each `Screenshot(path)` call with **`grim`**, which
captures the real screen on any wlroots compositor. The launcher starts it
automatically — **only on Wayland** (on X11 it's skipped, since the app
captures natively).

### 4. System Qt leaked over the bundled Qt

The upstream launcher *appended* system paths to `LD_LIBRARY_PATH` /
`QT_PLUGIN_PATH`, so Arch's Qt 6.11 could load over the bundled Qt 6.8 and
cause ABI mismatches.

**Fix:** the launcher pins those paths to the bundled libraries only.

### Known limitation: active-window title tracking

The app reads the focused window's title via X11 (`XGetWindowProperty`
`_NET_ACTIVE_WINDOW`, `libxdo`). On Wayland this can't work for native Wayland
windows — you'll see harmless `XGetWindowProperty[_NET_ACTIVE_WINDOW] failed`
lines, and the "active app/window" field is blank. Time tracking and
screenshots are unaffected. On X11 it works normally.

---

## How it works per environment

| | X11 (Openbox, …) | Wayland (Hyprland, Sway, …) |
|---|---|---|
| Runs / no crash | ✅ (zeromalloc + locale) | ✅ (zeromalloc + locale) |
| Screenshots | ✅ native capture | ✅ via `grim` bridge (auto-started) |
| Active window title | ✅ | ⚠️ blank (Wayland limitation) |

The **same package file works on both.** The launcher branches on
`XDG_SESSION_TYPE` at runtime.

---

## Files

| File | What it is |
|---|---|
| `PKGBUILD` | Arch package recipe: extracts the `.deb`, compiles the shim, installs everything |
| `WebWorkTracker.sh` | Patched launcher (bundled-lib paths, `LC_ALL`, `LD_PRELOAD`, Wayland bridge autostart) |
| `zeromalloc.c` | `LD_PRELOAD` zero-init malloc shim (the crash fix); compiled during build |
| `webwork-screenshot-bridge.py` | grim-backed DBus screenshot service for Wayland |
| `webwork-tracker.install` | pacman post-install notes |

---

## Manual install (without makepkg)

If you'd rather not build a package, you can apply the fixes by hand to an
existing install — but the package is cleaner and uninstallable with
`pacman -R webwork-tracker`. See the `PKGBUILD` and `WebWorkTracker.sh` for the
exact steps (compile `zeromalloc.c`, drop it in `lib/`, replace the launcher,
install the bridge to `/usr/lib/webwork-tracker/`).

---

## Uninstall

```sh
sudo pacman -R webwork-tracker
```

Per-user data lives in `~/.cache/WebWorkTracker/` and
`~/.config/WebWork Time Tracker/` and is left in place.

---

## Credits

Reverse-engineered and fixed by inspecting the stock binary's behaviour with
`strace`, `gdb`, and the app's own logs. PRs welcome — especially a Wayland
path for active-window-title tracking (e.g. via `hyprctl activewindow`).
