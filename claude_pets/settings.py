"""The settings window: everything in ``config.json`` with switches and sliders.

Runs as its own little app (``claude-pets settings``). Every change is saved
and applied at once.
"""

from dataclasses import dataclass

from . import config as config_mod
from . import gtkui


@dataclass
class Item:
    key: str
    label: str
    hint: str = ""
    options: tuple = ()         # ((value, label), ...) makes it a choice
    span: tuple = ()            # (lowest, highest, step) makes it a number
    unit: str = ""
    needs: str = ""             # only of use while this switch is on


SECTIONS = (
    ("APPEARANCE", (
        Item("scale", "Size", span=(0.6, 2.0, 0.1), unit="×"),
        Item("theme", "Colours", "For speech bubbles and the status card.",
             (("auto", "Same as desktop"), ("dark", "Dark"), ("light", "Light"))),
        Item("bubbles", "Speech bubbles", "Important: needs you, done and errors.",
             (("all", "All"), ("important", "Only important"), ("off", "Off"))),
        Item("emoji", "Emoji in bubbles"),
        Item("sticker_rim", "Light outline", "Makes pets stand out on any background."),
        Item("show_prompt", "Show your latest prompt", "Its first words, in the status card. Switch off to share your screen."),
    )),
    ("STAYING OUT OF YOUR WAY", (
        Item("avoid_cursor", "Avoid the pointer", "A pet steps aside when the pointer rests on it."),
        Item("avoid_delay", "Time to click it first", span=(0.3, 10.0, 0.1), unit="seconds", needs="avoid_cursor"),
        Item("fade_typing", "Fade while you type", "In the terminal of a Claude session."),
        Item("click", "Clicking a pet", "", (("terminal", "Goes to its terminal"), ("pet", "Pets it"))),
    )),
    ("SCREEN", (
        Item("screen", "Pets appear on", "Pets you moved to another screen yourself stay there.",
             (("primary", "The primary screen"), ("spread", "All screens"))),
        Item("ground", "Pets live along the", "At the top they hang out below the panel, with their bubbles under them.",
             (("bottom", "Bottom of the screen"), ("top", "Top of the screen"))),
        Item("floor_offset", "Distance from that edge", "To clear a dock, or the title bars of your windows.", span=(0, 600, 1), unit="pixels"),
        Item("max_pets", "Most pets at once", span=(1, 40, 1)),
    )),
    ("BEHAVIOUR", (
        Item("wander", "Stroll around when idle"),
        Item("social", "Visit each other when idle"),
        Item("gravity", "Fall to the floor", "Switch off to leave pets hanging wherever you drop them."),
        Item("sleep_after", "Fall asleep after", span=(30, 7200, 30), unit="idle seconds"),
    )),
    ("SESSIONS", (
        Item("cast", "New projects get", "",
             (("mixed", "Animals and legends"), ("animals", "Animals"), ("legends", "Legends"))),
        Item("headless", "Pets for background sessions", "Such as claude -p."),
        Item("enabled", "Start with Claude Code", "Otherwise only when you run claude-pets start."),
        Item("exit_when_empty", "Quit when no session is open, after", "0 = never.", span=(0, 7200, 30), unit="seconds"),
    )),
)
#: These have a window of their own, and "Restore defaults" leaves them alone.
ELSEWHERE = ("lineup", "disabled")


def build(cfg, on_change, open_lineup, screens=()):
    """The window's content. ``on_change(key, value)`` is called after every edit."""
    from gi.repository import GLib, Gtk, Pango

    def css(widget, *names):
        for name in names:
            widget.get_style_context().add_class(name)
        return widget

    values = dict(cfg)
    controls, setters, dependents = {}, {}, {}
    state = {"busy": False, "sure": 0}
    waiting = {}                                # sliders: only the value it comes to rest on counts

    def flush(key):
        source = waiting.pop(key, 0)
        if source:
            GLib.source_remove(source)
            on_change(key, values[key])

    def edit(key, value, wait=False):
        if state["busy"] or values[key] == value:
            return
        values[key] = value
        for row in dependents.get(key, ()):
            row.set_sensitive(bool(value))
        if key in waiting:
            GLib.source_remove(waiting.pop(key))
        if wait:
            waiting[key] = GLib.timeout_add(350, lambda: (waiting.pop(key, 0), on_change(key, values[key]), False)[2])
        else:
            on_change(key, value)

    def control(item):
        key = item.key
        default = config_mod.DEFAULTS[key]
        if item.options:
            options = list(item.options)
            if key == "screen":
                options += [(s["name"], "%s (%d × %d)" % (s["name"], s["width"], s["height"])) for s in screens]
                if values[key] not in [value for value, _label in options]:
                    options.append((values[key], "%s (not connected)" % values[key]))
            box = Gtk.ComboBoxText()
            for value, label in options:
                box.append(value, label)
            box.connect("changed", lambda b: edit(key, b.get_active_id()))
            setters[key] = box.set_active_id
            return box
        if isinstance(default, bool):
            switch = Gtk.Switch()
            switch.connect("notify::active", lambda s, _p: edit(key, s.get_active()))
            setters[key] = switch.set_active
            return switch
        low, high, step = item.span
        whole = isinstance(default, int)
        spin = Gtk.SpinButton.new_with_range(low, max(high, values[key]), step)
        spin.set_digits(0 if whole else 1)
        spin.set_width_chars(6)
        spin.connect("value-changed", lambda s: edit(
            key, s.get_value_as_int() if whole else round(s.get_value(), 2), wait=True))
        # The wheel scrolls the page; it should not change a number that happens to pass by.
        spin.connect("scroll-event", lambda s, _e: s.stop_emission_by_name("scroll-event"))
        setters[key] = spin.set_value
        return spin

    def row(item):
        line = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=16)
        text = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=1)
        text.set_valign(Gtk.Align.CENTER)
        text.pack_start(Gtk.Label(label=item.label, xalign=0), False, False, 0)
        if item.hint:
            hint = css(Gtk.Label(label=item.hint, xalign=0), "cp-stat")
            hint.set_line_wrap(True)
            hint.set_line_wrap_mode(Pango.WrapMode.WORD)
            text.pack_start(hint, False, False, 0)
        line.pack_start(text, True, True, 0)
        widget = controls[item.key] = control(item)
        widget.set_valign(Gtk.Align.CENTER)
        widget.get_accessible().set_name(item.label)
        if item.unit:
            line.pack_end(css(Gtk.Label(label=item.unit, xalign=0), "cp-stat"), False, False, 0)
        line.pack_end(widget, False, False, 0)
        if item.needs:
            dependents.setdefault(item.needs, []).append(line)
        return line

    root = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
    root.set_border_width(18)
    root.pack_start(css(Gtk.Label(label="Settings", xalign=0), "cp-title"), False, False, 0)
    root.pack_start(css(Gtk.Label(label="Changes are saved and applied right away.", xalign=0), "cp-subtitle"),
                    False, False, 0)
    page = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
    scroller = Gtk.ScrolledWindow()
    scroller.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
    scroller.add(page)
    root.pack_start(scroller, True, True, 0)
    for title, items in SECTIONS:
        page.pack_start(css(Gtk.Label(label=title, xalign=0), "cp-section"), False, False, 0)
        panel = css(Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12), "cp-panel")
        for item in items:
            panel.pack_start(row(item), False, False, 0)
        page.pack_start(panel, False, False, 0)

    def show(new):
        state["busy"] = True
        for key, setter in setters.items():
            values[key] = new[key]
            setter(new[key])
        for key, rows in dependents.items():
            for line in rows:
                line.set_sensitive(bool(values[key]))
        state["busy"] = False

    foot = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
    lineup = css(Gtk.Button(label="Choose who appears…"), "cp-ghost")
    lineup.connect("clicked", lambda *_a: open_lineup())
    foot.pack_start(lineup, False, False, 0)
    reset = css(Gtk.Button(label="Restore defaults"), "cp-ghost")

    def calm_down():
        state["sure"] = 0
        reset.set_label("Restore defaults")
        return False

    def on_reset(_button):
        if not state["sure"]:                   # the first click only asks
            reset.set_label("Click again to restore")
            state["sure"] = GLib.timeout_add(4000, calm_down)
            return
        GLib.source_remove(state["sure"])
        calm_down()
        before = dict(values)
        for key in list(waiting):
            GLib.source_remove(waiting.pop(key))
        show(config_mod.DEFAULTS)
        changed = [key for key in setters if values[key] != before[key]]
        for key in changed:
            on_change(key, values[key])

    reset.connect("clicked", on_reset)
    foot.pack_end(reset, False, False, 0)
    root.pack_start(foot, False, False, 6)

    def on_destroy(*_a):
        for key in list(waiting):
            flush(key)
        if state["sure"]:
            GLib.source_remove(state["sure"])
            state["sure"] = 0

    root.connect("destroy", on_destroy)
    show(values)
    root.parts = {"controls": controls, "reset": reset, "lineup": lineup, "dependents": dependents}
    return root


def main():
    cfg = config_mod.load()
    if gtkui.start(cfg, "Claude Pets") is None:
        return 1
    import subprocess

    from gi.repository import Gtk

    from .cli import request

    def on_change(key, value):
        config_mod.set_value(key, value)
        request("reload", timeout=1.0)

    def open_lineup():
        subprocess.Popen(gtkui.command("lineup"), stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                         stderr=subprocess.DEVNULL, start_new_session=True)

    screens = (request("screens", timeout=1.0) or {}).get("screens") or ()
    window = gtkui.make_window("Claude Pets — Settings", 620, 860)
    window.add(build(cfg, on_change, open_lineup, screens))
    window.connect("destroy", lambda *_a: Gtk.main_quit())
    window.show_all()
    gtkui.snapshot_when_asked(window)
    Gtk.main()
    return 0
