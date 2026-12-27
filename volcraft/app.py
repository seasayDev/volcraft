"""VolCraft — contrôle audio système GTK 4."""
from __future__ import annotations

import math
import os
import sys

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Gdk", "4.0")
from gi.repository import Gdk, GLib, Gtk  # noqa: E402

from . import APP_ID, APP_NAME, __version__  # noqa: E402
from .audio import list_app_streams, list_sinks, set_app_mute, set_app_volume, set_sink_mute, set_sink_volume  # noqa: E402
from .dsp import BANDS, DSP  # noqa: E402
from .ui import badge, card, col, label, page, row, section  # noqa: E402


def db_of(pct: float) -> float:
    if pct <= 0:
        return -99.0
    return 20.0 * math.log10(pct / 100.0)


class VolCraftWindow(Gtk.ApplicationWindow):
    def __init__(self, app):
        super().__init__(application=app)
        self.set_title(f"{APP_NAME} — contrôle audio")
        self.set_default_size(900, 680)
        self.add_css_class("volcraft")

        self.dsp = DSP()
        self.dsp_on = False
        self.poll_id = 0
        self.sink_model = None

        root = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        self.stack = Gtk.Stack()
        self.stack.set_vexpand(True)
        self.stack.set_transition_type(Gtk.StackTransitionType.SLIDE_LEFT_RIGHT)

        header = Gtk.HeaderBar()
        brand = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        logo = Gtk.Label.new("◉")
        logo.add_css_class("brand-accent")
        logo.add_css_class("app-title")
        brand.append(logo)
        bl = Gtk.Label.new("VolCraft")
        bl.add_css_class("app-title")
        brand.append(bl)
        header.set_title_widget(brand)

        self.nav = Gtk.ToggleButton.new_with_label("Système")
        self.nav.set_active(True)
        nav_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=4)
        for t, n in (("Système", "system"), ("Applications", "apps"),
                     ("Égaliseur", "eq"), ("Bruit", "noise")):
            b = Gtk.ToggleButton.new_with_label(t)
            b.set_group(self.nav)
            b.connect("toggled", self._on_nav, n)
            nav_box.append(b)
        header.pack_start(nav_box)
        self.set_titlebar(header)

        root.append(self.stack)
        self.set_child(root)

        self._build_system_page()
        self._build_apps_page()
        self._build_eq_page()
        self._build_noise_page()

        self.refresh()
        self.poll_id = GLib.timeout_add(1500, self.refresh)

    # ------------------------------------------------------------------ nav
    def _on_nav(self, btn, name):
        if btn.get_active():
            self.stack.set_visible_child_name(name)

    # ------------------------------------------------------------------ pages
    def _build_system_page(self):
        page_ = page()
        self.stack.add_titled(page_, "system", "Système")
        sec = section("Sortie principale")
        page_.append(sec)
        self.c_sys = card()
        sec.append(self.c_sys)
        self.lbl_sys_name = label("—", "mid-value")
        self.badge_sys = badge("…")
        self.c_sys.append(row(self.lbl_sys_name, self.badge_sys, spacing=8))
        self.lbl_sys_desc = label("—", "dim")
        self.c_sys.append(self.lbl_sys_desc)
        self.scale_sys = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, 0.0, 500.0, 1.0)
        self.scale_sys.set_draw_value(False)
        self.scale_sys.set_hexpand(True)
        self.lbl_sys_db = label("0 dB", "big-value", xalign=1.0)
        self.lbl_sys_pct = label("100 %", "mid-value", xalign=1.0)
        self.c_sys.append(row(self.scale_sys, col(self.lbl_sys_db, self.lbl_sys_pct, spacing=0), spacing=10))
        self.scale_sys.connect("value-changed", self._on_sys_volume)
        btn_mute = Gtk.Button.new_with_label("Muet")
        btn_mute.add_css_class("destructive")
        btn_mute.connect("clicked", self._on_sys_mute_click)
        btn_reset = Gtk.Button.new_with_label("100 %")
        btn_reset.connect("clicked", lambda *_: self.scale_sys.set_value(100))
        self.c_sys.append(row(btn_mute, btn_reset, spacing=8))

        sec2 = section("Sorties disponibles")
        page_.append(sec2)
        c2 = card()
        sec2.append(c2)
        self.sink_list_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        c2.append(self.sink_list_box)
        self.lbl_sinks_note = label("…", "hint")
        c2.append(self.lbl_sinks_note)

    def _build_apps_page(self):
        page_ = page()
        self.stack.add_titled(page_, "apps", "Applications")
        sec = section("Flux par application")
        page_.append(sec)
        c = card()
        sec.append(c)
        self.apps_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        c.append(self.apps_box)

    def _build_eq_page(self):
        page_ = page()
        self.stack.add_titled(page_, "eq", "Égaliseur")
        sec = section("Égaliseur 10 bandes ±12 dB")
        page_.append(sec)
        c = card()
        sec.append(c)
        grid = Gtk.Grid()
        grid.set_column_spacing(12)
        grid.set_row_spacing(4)
        self.eq_scales = []
        for i, (freq, _) in enumerate(BANDS):
            s = Gtk.Scale.new_with_range(Gtk.Orientation.VERTICAL, -12.0, 12.0, 0.5)
            s.set_draw_value(False)
            s.set_vexpand(True)
            s.set_size_request(34, -1)
            s.connect("value-changed", self._on_eq_changed, i)
            self.eq_scales.append(s)
            box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
            box.append(label(freq, "dim", xalign=0.5))
            box.append(s)
            box.append(label("0", "hint", xalign=0.5))
            grid.attach(box, i, 0, 1, 1)
        c.append(grid)
        self.btn_eq_on = Gtk.ToggleButton.new_with_label("Activer l'égaliseur")
        btn_reset = Gtk.Button.new_with_label("Réinitialiser")
        btn_reset.connect("clicked", self._on_eq_reset)
        c.append(row(btn_reset, self.btn_eq_on, spacing=8))
        self.btn_eq_on.connect("toggled", self._on_eq_toggle)
        self.lbl_eq_status = label("Inactif — le pipeline DSP n'est pas branché", "hint")
        c.append(self.lbl_eq_status)

    def _build_noise_page(self):
        page_ = page()
        self.stack.add_titled(page_, "noise", "Bruit")
        sec = section("Réduction de bruit")
        page_.append(sec)
        c = card()
        sec.append(c)
        self.btn_noise = Gtk.ToggleButton.new_with_label("Réduction de bruit OFF")
        self.btn_noise.connect("toggled", self._on_noise_toggle)
        c.append(self.btn_noise)
        c.append(label("Niveau d'agressivité (1 = léger … 3 = maximum)", "dim"))
        self.scale_ns = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, 0.0, 3.0, 1.0)
        self.scale_ns.set_draw_value(False)
        self.scale_ns.set_sensitive(False)
        self.scale_ns.connect("value-changed", self._on_ns_level)
        c.append(self.scale_ns)
        self.lbl_ns_val = label("0 — désactivé", "mid-value", xalign=1.0)
        c.append(row(_spacer(), self.lbl_ns_val))
        self.btn_agc = Gtk.ToggleButton.new_with_label("Contrôle automatique de gain (AGC)")
        self.btn_agc.connect("toggled", self._on_agc_toggle)
        c.append(self.btn_agc)
        self.lbl_noise_status = label("Désactivé", "hint", wrap=True)
        c.append(self.lbl_noise_status)

    # ------------------------------------------------------------------ système
    def _on_sys_volume(self, scale):
        from .audio import list_sinks, set_sink_volume
        sinks = list_sinks()
        default = next((s for s in sinks if s.default), None)
        if default:
            set_sink_volume(default.name, scale.get_value())
            self._sync_sys_ui(default.name)

    def _sync_sys_ui(self, name):
        from .audio import list_sinks
        sinks = list_sinks()
        s = next((x for x in sinks if x.name == name), None)
        if s:
            self.lbl_sys_db.set_label(f"{db_of(s.volume_pct):+.1f} dB")
            self.lbl_sys_pct.set_label(f"{s.volume_pct:.0f} %")
            if s.muted:
                self.badge_sys.set_label("MUET")
                self.badge_sys.add_css_class("pill-err")
            else:
                self.badge_sys.set_label("ACTIF" if s.default else "")
                self.badge_sys.remove_css_class("pill-err")

    def _on_sys_mute_click(self, btn):
        from .audio import list_sinks, set_sink_mute
        sinks = list_sinks()
        default = next((s for s in sinks if s.default), None)
        if default:
            set_sink_mute(default.name, not default.muted)

    def refresh(self) -> bool:
        try:
            from .audio import list_sinks
            sinks = list_sinks()
            default = next((s for s in sinks if s.default), None)
            if default:
                self.lbl_sys_name.set_label(default.description)
                self.lbl_sys_desc.set_label(default.name)
                if not self.scale_sys.has_focus():
                    self.scale_sys.set_value(default.volume_pct)
                self._sync_sys_ui(default.name)
            else:
                self.lbl_sinks_note.set_label("aucune sortie détectée")
            rows = []
            child = self.sink_list_box.get_first_child()
            while child is not None:
                nxt = child.get_next_sibling()
                self.sink_list_box.remove(child)
                child = nxt
            for s in sinks:
                b = Gtk.ToggleButton.new_with_label(f"{s.description} — {s.volume_pct:.0f} %")
                b.add_css_class("flat")
                b.connect("clicked", lambda _, n=s.name: self._pick_sink(n))
                if s.default:
                    b.add_css_class("pill-ok")
                rows.append(b)
                self.sink_list_box.append(b)
            self.lbl_sinks_note.set_label(f"{len(sinks)} sortie(s) détectée(s)")
            self._refresh_apps()
            self._refresh_eq_hints()
            return True
        except Exception:
            return True

    def _pick_sink(self, name):
        from .audio import set_default_sink
        set_default_sink(name)

    def _refresh_apps(self):
        streams = list_app_streams()
        child = self.apps_box.get_first_child()
        while child is not None:
            nxt = child.get_next_sibling()
            self.apps_box.remove(child)
            child = nxt
        if not streams:
            self.apps_box.append(label("Aucun flux audio d'application.", "hint"))
            return
        for st in streams:
            box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
            box.add_css_class("app-card")
            head = row(spacing=8)
            head.append(label(st.name, "mid-value"))
            head.append(badge(f"pist{sinks_index(st.sink)}" if False else "flux", "pill-off"))
            head.set_hexpand(True)
            box.append(head)
            sc = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, 0.0, 500.0, 1.0)
            sc.set_hexpand(True)
            sc.set_value(st.volume_pct)
            sc.connect("value-changed", lambda s, i=st.index: set_app_volume(i, s.get_value()))
            box.append(sc)
            r2 = row(spacing=8)
            btn_m = Gtk.ToggleButton.new_with_label("M")
            btn_m.set_tooltip_text("Muet cette application")
            btn_m.set_active(st.muted)
            btn_m.connect("toggled", lambda b, i=st.index: set_app_mute(i, b.get_active()))
            r2.append(btn_m)
            r2.append(label(f"{st.volume_pct:.0f} %", "dim", xalign=1.0))
            r2.set_hexpand(True)
            box.append(r2)
            self.apps_box.append(box)

    # ------------------------------------------------------------------ EQ
    def _on_eq_toggle(self, btn):
        self.dsp_on = btn.get_active()
        if not self.dsp_on:
            self.dsp.stop()
        else:
            self._start_dsp()
        self._update_dsp_ui()

    def _start_dsp(self):
        from .audio import list_sinks
        sinks = list_sinks()
        default = next((s for s in sinks if s.default), None)
        if default is None:
            self.btn_eq_on.set_active(False)
            return
        monitor = default.name + ".monitor"
        ok = self.dsp.start(monitor, default.name)
        if ok:
            gains = [s.get_value() for s in self.eq_scales]
            self.dsp.set_all_bands(gains)
            ns = int(self.scale_ns.get_value()) if self.btn_noise.get_active() else 0
            self.dsp.set_noise_reduction(ns)
        else:
            self.btn_eq_on.set_active(False)

    def _on_eq_changed(self, scale, i):
        box = scale.get_parent()
        kids = box.get_children()
        if len(kids) > 2:
            kids[2].set_label(f"{scale.get_value():+.0f}")
        if self.dsp_on and self.dsp.running:
            self.dsp.set_band(i, scale.get_value())

    def _on_eq_reset(self, btn):
        for s in self.eq_scales:
            s.set_value(0.0)
        if self.dsp.running:
            self.dsp.reset_eq()

    def _refresh_eq_hints(self):
        if self.dsp.running:
            self.lbl_eq_status.set_label("Pipeline DSP actif : égaliseur appliqué en direct")
            self.lbl_eq_status.remove_css_class("pill-err")
        else:
            self.lbl_eq_status.set_label("Inactif — activez l'égaliseur pour brancher le pipeline")

    # ------------------------------------------------------------------ bruit
    def _on_noise_toggle(self, btn):
        if btn.get_active():
            if not self.dsp_on:
                self.btn_eq_on.set_active(True)
            self.scale_ns.set_sensitive(True)
            lvl = int(self.scale_ns.get_value()) or 1
            self.scale_ns.set_value(lvl)
            self.dsp.set_noise_reduction(lvl)
            btn.set_label(f"Réduction de bruit ON (niveau {lvl})")
        else:
            self.dsp.set_noise_reduction(0)
            self.scale_ns.set_sensitive(False)
            btn.set_label("Réduction de bruit OFF")
        self._update_noise_ui()

    def _on_ns_level(self, scale):
        lvl = int(scale.get_value())
        self.lbl_ns_val.set_label(f"{lvl} — {'léger' if lvl == 1 else 'modéré' if lvl == 2 else 'maximum' if lvl else 'désactivé'}")
        self.dsp.set_noise_reduction(lvl)
        if self.btn_noise.get_active():
            self.btn_noise.set_label(f"Réduction de bruit ON (niveau {lvl})")

    def _on_agc_toggle(self, btn):
        self.dsp.set_agc(btn.get_active())

    def _update_noise_ui(self):
        lvl = int(self.dsp.noise_reduction)
        self.lbl_noise_status.set_label(
            f"Pipeline {'actif' if self.dsp.running else 'inactif'} · réduction bruit: "
            f"{'ON (' + str(lvl) + ')' if lvl else 'OFF'} · AGC: {'on' if self.btn_agc.get_active() else 'off'}")

    def _update_dsp_ui(self):
        self._refresh_eq_hints()
        self._update_noise_ui()


def sinks_index(name):
    return 0


def _spacer():
    return Gtk.Box(hexpand=True)
