"""The "Who appears" window: put characters in order for new sessions and switch
off the ones you do not want — the ``lineup`` and ``disabled`` settings, with faces.

Runs as its own little app (``claude-pets lineup``). Every click is saved at once.
"""

from . import cast
from . import config as config_mod
from . import gtkui


class Choice:
    """The two settings and the rules between them (no GTK in here)."""

    def __init__(self, lineup="", disabled=""):
        self.disabled = cast.parse(disabled)[0]
        self.lineup = [who for who in cast.parse(lineup)[0] if who not in self.disabled]

    def toggle_lineup(self, who):
        if who in self.lineup:
            self.lineup.remove(who)
        elif who not in self.disabled:
            self.lineup.append(who)

    def move(self, who, step):
        i = self.lineup.index(who)
        j = max(0, min(len(self.lineup) - 1, i + step))
        self.lineup.insert(j, self.lineup.pop(i))

    def set_enabled(self, who, enabled):
        """False if that would leave nobody."""
        if enabled:
            if who in self.disabled:
                self.disabled.remove(who)
        elif who not in self.disabled:
            if len(self.disabled) >= len(cast.ALL_SPECIES) - 1:
                return False
            self.disabled.append(who)
            if who in self.lineup:
                self.lineup.remove(who)
        return True


def save(choice, path=None):
    config_mod.set_value("lineup", ",".join(choice.lineup), path)
    config_mod.set_value("disabled", ",".join(choice.disabled), path)


def build(theme, choice, on_change):
    """The window's content. ``on_change(choice)`` is called after every edit."""
    from gi.repository import Gtk

    from .render.creature import LEGENDS, SPECIES, SPECIES_ORDER, Pose, default_design, draw_pet

    def css(widget, *names):
        for name in names:
            widget.get_style_context().add_class(name)
        return widget

    def portrait(who, size):
        area = Gtk.DrawingArea()
        area.set_size_request(size, size)
        design = default_design(who)

        def on_draw(widget, cr):
            w, h = widget.get_allocated_width(), widget.get_allocated_height()
            cr.push_group()
            cr.translate(w / 2.0, h - size * 0.08)
            cr.scale(size / 118.0, size / 118.0)
            draw_pet(cr, design, Pose(t=0.4))
            cr.pop_group_to_source()
            cr.paint_with_alpha(0.25 if who in choice.disabled else 1.0)
            return False

        area.connect("draw", on_draw)
        return area

    root = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=16)
    root.set_border_width(18)

    # -- everybody ----------------------------------------------------------
    left = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
    left.pack_start(css(Gtk.Label(label="Who appears", xalign=0), "cp-title"), False, False, 0)
    left.pack_start(css(Gtk.Label(
        label="Click a character to add it to the lineup. Switch off the ones you never want to see.",
        xalign=0), "cp-subtitle"), False, False, 0)
    panel = css(Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6), "cp-panel")
    scroller = Gtk.ScrolledWindow()
    scroller.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
    scroller.add(panel)
    left.pack_start(scroller, True, True, 0)
    root.pack_start(left, True, True, 0)

    cards, switches, badges = {}, {}, {}

    def card(who):
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        button = css(Gtk.Button(), "cp-ghost", "cp-card")
        inner = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        inner.pack_start(portrait(who, 92), False, False, 0)
        inner.pack_start(Gtk.Label(label=SPECIES[who]["label"]), False, False, 0)
        badges[who] = css(Gtk.Label(), "cp-stat")
        inner.pack_start(badges[who], False, False, 0)
        button.add(inner)
        button.connect("clicked", lambda *_a: edit(lambda: choice.toggle_lineup(who)))
        switch = Gtk.Switch()
        switch.set_halign(Gtk.Align.CENTER)
        switch.set_tooltip_text("%s may appear" % SPECIES[who]["label"])
        switch.connect("notify::active", lambda s, _p: state["busy"] or edit(
            lambda: choice.set_enabled(who, s.get_active())))
        box.pack_start(button, True, True, 0)
        box.pack_start(switch, False, False, 0)
        cards[who], switches[who] = button, switch
        return box

    for title, members in (("LEGENDS", LEGENDS), ("ANIMALS & FRIENDS", SPECIES_ORDER)):
        panel.pack_start(css(Gtk.Label(label=title, xalign=0), "cp-section"), False, False, 0)
        flow = Gtk.FlowBox()
        flow.set_selection_mode(Gtk.SelectionMode.NONE)
        flow.set_homogeneous(True)
        flow.set_min_children_per_line(4)
        flow.set_max_children_per_line(6)
        flow.set_row_spacing(10)
        for who in members:
            flow.add(card(who))
        panel.pack_start(flow, False, False, 0)

    # -- the lineup -----------------------------------------------------------
    right = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
    right.set_size_request(390, -1)
    right.pack_start(css(Gtk.Label(label="Lineup", xalign=0), "cp-title"), False, False, 0)
    hint = css(Gtk.Label(xalign=0), "cp-subtitle")
    hint.set_line_wrap(True)
    hint.set_max_width_chars(40)
    right.pack_start(hint, False, False, 0)
    rows = css(Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4), "cp-panel")
    rows_scroller = Gtk.ScrolledWindow()
    rows_scroller.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
    rows_scroller.add(rows)
    right.pack_start(rows_scroller, True, True, 0)
    clear = css(Gtk.Button(label="Clear lineup"), "cp-ghost")
    clear.connect("clicked", lambda *_a: edit(choice.lineup.clear))
    right.pack_start(clear, False, False, 0)
    note = css(Gtk.Label(label="Saved as you click. Applies to new sessions.", xalign=0), "cp-stat")
    right.pack_start(note, False, False, 0)
    root.pack_start(right, False, False, 0)

    state = {"busy": False}

    def row(i, who):
        line = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        line.pack_start(css(Gtk.Label(label="%d." % (i + 1), width_chars=3), "cp-stat"), False, False, 0)
        line.pack_start(portrait(who, 40), False, False, 0)
        name = Gtk.Label(label=SPECIES[who]["label"], xalign=0)
        name.set_ellipsize(3)
        line.pack_start(name, True, True, 0)
        for text, tip, action, usable in (
                ("↑", "Earlier", lambda: choice.move(who, -1), i > 0),
                ("↓", "Later", lambda: choice.move(who, 1), i < len(choice.lineup) - 1),
                ("✕", "Remove from the lineup", lambda: choice.toggle_lineup(who), True)):
            button = css(Gtk.Button(label=text), "cp-ghost", "cp-mini")
            button.set_tooltip_text(tip)
            button.set_sensitive(usable)
            button.set_valign(Gtk.Align.CENTER)
            button.connect("clicked", lambda _b, a=action: edit(a))
            line.pack_start(button, False, False, 0)
        return line

    def refresh():
        state["busy"] = True
        for who, button in cards.items():
            on = who not in choice.disabled
            switches[who].set_active(on)
            button.set_sensitive(on)
            place = choice.lineup.index(who) + 1 if who in choice.lineup else 0
            badges[who].set_text("never" if not on else "No. %d" % place if place else " ")
            ctx = button.get_style_context()
            (ctx.add_class if place else ctx.remove_class)("cp-picked")
            button.queue_draw()
        for child in rows.get_children():
            rows.remove(child)
            child.destroy()
        for i, who in enumerate(choice.lineup):
            rows.pack_start(row(i, who), False, False, 0)
        rows.show_all()
        clear.set_sensitive(bool(choice.lineup))
        hint.set_text("Each new session gets the first one here who is not on screen yet." if choice.lineup else
                      "Empty: every project keeps its own pet. Click characters on the left to set an order.")
        state["busy"] = False

    def edit(action):
        action()
        refresh()
        on_change(choice)

    refresh()
    root.parts = {"cards": cards, "switches": switches, "rows": rows, "clear": clear}
    return root


def main():
    cfg = config_mod.load()
    theme = gtkui.start(cfg, "Claude Pets")
    if theme is None:
        return 1
    from gi.repository import Gtk

    from .cli import request

    def on_change(choice):
        save(choice)
        request("reload", timeout=1.0)

    window = gtkui.make_window("Claude Pets — Who appears", 1180, 780)
    window.add(build(theme, Choice(cfg["lineup"], cfg["disabled"]), on_change))
    window.connect("destroy", lambda *_a: Gtk.main_quit())
    window.show_all()
    gtkui.snapshot_when_asked(window)
    Gtk.main()
    return 0
