#!/usr/bin/python3
"""Takes the README screenshots. No controller, no engine, and your own settings stay untouched.

    xvfb-run -a tools/screenshots.py            # docs/buttons.png, desk.png and lights.png
    xvfb-run -a tools/screenshots.py --all /tmp/shots   # every tab and two dialogs, to look things over

It runs the real window with made-up settings in a throwaway home folder, and a fake engine
that says a Bluetooth pad is connected at 85%. Run it inside xvfb-run so nothing pops up.
"""
import argparse, atexit, os, shutil, sys, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
ap = argparse.ArgumentParser(description="Take the README screenshots.")
ap.add_argument("out", nargs="?", default=os.path.join(ROOT, "docs"), help="where the pictures go (default: docs/)")
ap.add_argument("--all", action="store_true", help="every tab and two dialogs, not just the README three")
ap.add_argument("--scale", type=int, default=2, help="pixels per point, 2 looks sharp on GitHub (default: 2)")
ap.add_argument("--font", default="Inter 10", help="falls back to the desktop's font if you don't have it")
args = ap.parse_args()

# all of this has to happen before GTK and hubcore load
home = tempfile.mkdtemp(prefix="ds4hub-shots-")
atexit.register(shutil.rmtree, home, True)   # gone afterwards, even if something below blows up
os.environ["HOME"] = home
os.environ["XDG_RUNTIME_DIR"] = home
os.environ["GDK_SCALE"] = str(args.scale)
os.environ["GDK_BACKEND"] = "x11"
sys.path.insert(0, os.path.join(ROOT, "ds4hub"))

import hub                                   # noqa: E402  (needs HOME set first)
from hub import Gdk, Gio, GLib, Gtk          # noqa: E402
core = hub.core

STATUS = {"connected": True, "bt": True, "battery": 85, "charging": False, "light": "#40c040",
          "desk": "Working", "saver": "Watching", "phones": "", "rivals": [],
          "notes": [["12:00:00", "PS + △ → Say a random ghost line"]]}
core.ask = lambda what, **_: STATUS if what == "status" else {}

# (name, window height). Width stays the same so the pictures line up.
PAGES = [("buttons", 700), ("desk", 1110), ("lights", 860)]
if args.all:
    PAGES += [("events", 520), ("sounds", 900), ("ghost", 900), ("dialog:0", 0), ("dialog:2", 0)]
WIDTH = 980


def settings():
    """The defaults, plus a few things switched on so the pictures have something to show."""
    cfg = core.load_config()
    cfg["desk"]["on"] = True
    cfg["light"].update(mode="battery", bright=60)
    cfg["saver"]["on"] = True
    cfg["tray_told"] = True
    core.save_json(core.CONFIG, cfg)


def snap(win, path):
    gw = win.get_window()
    Gdk.pixbuf_get_from_window(gw, 0, 0, gw.get_width(), gw.get_height()).savev(path, "png", [], [])
    print("wrote", path)


class Shots(Gtk.Application):
    def __init__(self):
        # not the hub's own id, so a hub that's already running can't answer instead
        super().__init__(application_id=None, flags=Gio.ApplicationFlags.NON_UNIQUE)

    def do_activate(self):
        gs = Gtk.Settings.get_default()
        gs.set_property("gtk-application-prefer-dark-theme", True)
        gs.set_property("gtk-font-name", args.font)
        css = Gtk.CssProvider()
        css.load_from_data(hub.CSS)
        Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(), css, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
        settings()
        self.win = hub.Hub(self)
        self.win.present()
        self.todo, self.now = list(PAGES), None
        GLib.timeout_add(700, self.step)

    def step(self):
        """One picture per tick: give each page time to draw before taking it."""
        if self.now:
            name, dlg = self.now
            snap(dlg or self.win, os.path.join(args.out, name.replace(":", "-") + ".png"))
            if dlg:
                dlg.destroy()
        if not self.todo:
            self.quit()
            return False
        name, height = self.todo.pop(0)
        if name.startswith("dialog:"):
            rule = self.win.cfg["rules"][int(name[7:])]
            self.now = (name, hub.RuleDialog(self.win, hub.copy.deepcopy(rule)))
        else:
            self.win.set_focus(None)         # or GTK hands focus to the new page and highlights a text box
            self.win.resize(WIDTH, height)
            self.win.stack.set_visible_child_name(name)
            self.now = (name, None)
        return True


if __name__ == "__main__":
    if not os.environ.get("DISPLAY"):
        sys.exit("No display. Run it as: xvfb-run -a tools/screenshots.py")
    os.makedirs(args.out, exist_ok=True)
    Shots().run([])
