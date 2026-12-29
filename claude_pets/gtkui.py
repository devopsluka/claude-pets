"""What the settings windows (the studio, the lineup, the settings) share: theme and window setup."""

import os
import sys

from . import paths


def start(cfg, app_name):
    """Initialise GTK and the stylesheet; returns the Theme, or None without a display."""
    import gi

    gi.require_version("Gtk", "3.0")
    gi.require_version("Gdk", "3.0")
    from gi.repository import Gdk, Gio, GLib, Gtk

    from .render.tokens import Theme, gtk_css

    GLib.set_prgname("claude-pets")
    GLib.set_application_name(app_name)
    ready = Gtk.init_check(sys.argv)
    if isinstance(ready, tuple):
        ready = ready[0]
    if not ready:
        print("No display available.", file=sys.stderr)
        return None

    scheme = cfg.get("theme", "auto")
    if scheme == "auto":
        scheme = "dark"
        try:
            source = Gio.SettingsSchemaSource.get_default()
            if source is not None and source.lookup("org.gnome.desktop.interface", True) is not None:
                if Gio.Settings.new("org.gnome.desktop.interface").get_string("color-scheme") != "prefer-dark":
                    scheme = "light"
        except Exception:
            pass
    settings = Gtk.Settings.get_default()
    if settings is not None:
        settings.set_property("gtk-application-prefer-dark-theme", scheme == "dark")
    provider = Gtk.CssProvider()
    provider.load_from_data(gtk_css(scheme).encode("utf-8"))
    Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(), provider,
                                             Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
    return Theme(scheme)


def command(*args):
    """The command line that runs one of our windows as its own process."""
    return [sys.executable, "-I", os.path.join(paths.APP_ROOT, "bin", "claude-pets")] + list(args)


def make_window(title, width, height):
    from gi.repository import GdkPixbuf, GLib, Gtk

    window = Gtk.Window(title=title)
    window.set_default_size(width, height)
    window.get_style_context().add_class("cp-window")
    window.set_wmclass("claude-pets", "claude-pets")
    icon = os.path.join(paths.APP_ROOT, "assets", "icon.svg")
    if os.path.exists(icon):
        try:
            window.set_icon(GdkPixbuf.Pixbuf.new_from_file_at_size(icon, 256, 256))
        except GLib.Error:
            pass
    return window


def snapshot_when_asked(window):
    """Test hook: render one frame to $CLAUDE_PETS_STUDIO_SNAPSHOT and quit."""
    import cairo
    from gi.repository import GLib, Gtk

    target = os.environ.get("CLAUDE_PETS_STUDIO_SNAPSHOT")
    if not target:
        return

    def snap():
        surface = cairo.ImageSurface(cairo.FORMAT_ARGB32, window.get_allocated_width(),
                                     window.get_allocated_height())
        window.draw(cairo.Context(surface))
        surface.write_to_png(target)
        Gtk.main_quit()
        return False

    GLib.timeout_add(1800, snap)
