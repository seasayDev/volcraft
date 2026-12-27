"""VolCraft — contrôle audio système GTK 4."""
from __future__ import annotations

import os
import sys

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Gdk", "4.0")
from gi.repository import Gdk, GLib, Gtk  # noqa: E402

from . import APP_ID, APP_NAME, __version__  # noqa: E402
from .audio import AppStream, list_app_streams, list_sinks, set_app_mute, set_app_volume, set_sink_mute, set_sink_volume  # noqa: E402
from .dsp import BANDS, DSP  # noqa: E402

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def _label(text: str = "", *classes: str, wrap: bool = False, xalign: float = 0.0) -> Gtk.Label:
    lbl = Gtk.Label(label=text)
    for c in classes:
        lbl.add_css_class(c)
    lbl.set_wrap(wrap)
    lbl.set_xalign(xalign)
    return lbl


def _row(*children, spacing: int = 6, hexpand: bool = False) -> Gtk.Box:
    box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=spacing)
    for c in children:
        box.append(c)
    if hexpand:
        box.set_hexpand(True)
    return box


def _page() -> Gtk.Box:
    box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
    box.set_margin_top(12)
    box.set_margin_bottom(8)
    box.set_margin_start(12)
    box.set_margin_end(12)
    return box


def main(argv=None) -> int:
    app = VolCraftApplication()
    return app.run(sys.argv)


class VolCraftApplication(Gtk.Application):
    def __init__(self):
        super().__init__(application_id=APP_ID, flags=0)
        self.win = None

    def do_activate(self):
        if self.win is None:
            from .main import _install_css
            _install_css()
            win = VolCraftWindow(self)
            self.win = win
            win.present()
        else:
            self.win.present()


class VolCraftWindow(Gtk.ApplicationWindow):
    def __init__(self, app):
        super().__init__(application=app)
        self.set_title(f"{APP_NAME} — contrôle audio")
        self.set_default_size(860, 640)
        self.add_css_class("volcraft")

        self.dsp = DSP()
        self.dsp_on = False
        self.poll_id = 0
        self.app_rows: list[Gtk.Widget] = []
        self.sink_rows: dict[str, Gtk.Widget] = {}

        root = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        self.stack = Gtk.Stack()
        self.stack.set_vexpand(True)

        header = Gtk.HeaderBar()
        brand = Gtk.Label.new("VolCraft")
        brand.add_css_class("app-title")
        header.set_title_widget(brand)
        self.set_titlebar(header)

        nb = Gtk.StackSwitcher()
        nb.set_stack(self.stack)
        header.pack_start(nb)

        root.append(self.stack)
        self.set_child(root)

        self._build_system_page()
        self._build_apps_page()
        self._build_eq_page()
        self._build_noise_page()

        self.refresh()
        self.poll_id = GLib.timeout_add(2000, self.refresh)

    # ------------------------------------------------------------------ pages
    def _build_system_page(self) -> None:
        page = _page()
        self.stack.add_titled(page, "system", "Système")
        page.append(_label("Sortie principale", "dim"))
        self.dd_sink = Gtk.DropDown.new_from_strings(["…"])
        self.dd_sink.connect("notify::selected", self._on_sink_picked)
        page.append(self.dd_sink)
        self.scale_sys = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, 0.0, 500.0, 1.0)
        self.scale_sys.set_draw_value(False)
        self.scale_sys.set_hexpand(True)
        self.scale_sys.connect("value-changed", self._on_sys_volume)
        self.lbl_sys = _label("100 % · +0,0 dB", "mid-value", xalign=1.0)
        page.append(_row(self.scale_sys, self.lbl_sys, hexpand=True))
        self.btn_mute_sys = Gtk.ToggleButton.new_with_label("Muet")
        self.btn_mute_sys.connect("toggled", self._on_sys_mute)
        page.append(self.btn_mute_sys)

    def _build_apps_page(self) -> None:
        page = _page()
        self.stack.add_titled(page, "apps", "Applications")
        page.append(_label("Flux audio par application (sink-inputs)", "dim"))
        self.apps_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        page.append(self.apps_box)

    def _build_eq_page(self) -> None:
        page = _page()
        self.stack.add_titled(page, "eq", "Égaliseur")
        page.append(_label("Égaliseur paramétrique 10 bandes (±12 dB, appliqué au monitor)", "dim"))
        self.eq_scales: list[Gtk.Scale] = []
        grid = Gtk.Grid()
        grid.set_column_spacing(10)
        grid.set_row_spacing(6)
        for i, (freq, _) in enumerate(BANDS):
            s = Gtk.Scale.new_with_range(Gtk.Orientation.VERTICAL, -12.0, 12.0, 0.5)
            s.set_draw_value(False)
            s.set_vexpand(True)
            s.connect("value-changed", self._on_eq_changed, i)
            self.eq_scales.append(s)
            lbl = _label(freq, "dim", xalign=0.5)
            box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
            box.append(lbl)
            box.append(s)
            grid.attach(box, i, 0, 1, 1)
        page.append(grid)
        row = _row(spacing=8)
        btn_reset = Gtk.Button.new_with_label("Réinitialiser EQ")
        btn_reset.connect("clicked", self._on_eq_reset)
        self.btn_eq_on = Gtk.ToggleButton.new_with_label("Activer EQ")
        self.btn_eq_on.connect("toggled", self._on_eq_toggle)
        row.append(btn_reset)
        row.append(self.btn_eq_on)
        page.append(row)

    def _build_noise_page(self) -> None:
        page = _page()
        self.stack.add_titled(page, "noise", "Bruit")
        page.append(_label("Réduction de bruit (Voice Processor WebRTC)", "dim"))
        self.btn_noise = Gtk.ToggleButton.new_with_label("Réduction de bruit OFF")
        self.btn_noise.connect("toggled", self._on_noise_toggle)
        page.append(self.btn_noise)
        self.scale_ns = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, 0.0, 3.0, 1.0)
        self.scale_ns.set_draw_value(False)
        self.scale_ns.set_sensitive(False)
        self.scale_ns.connect("value-changed", self._on_ns_level)
        page.append(_row(_label("Niveau", "dim"), self.scale_ns, hexpand=True))
        self.btn_agc = Gtk.ToggleButton.new_with_label("Contrôle automatique de gain")
        self.btn_agc.connect("toggled", self._on_agc_toggle)
        page.append(self.btn_agc)
        self.lbl_noise_status = _label("Désactivé", "hint", wrap=True)
        page.append(self.lbl_noise_status)

    # ------------------------------------------------------------------ système
    def _on_sink_picked(self, dd, _ps) -> None:
        from .audio import set_default_sink
        sinks = list_sinks()
        idx = dd.get_selected()
        if 0 <= idx < len(sinks):
            set_default_sink(sinks[idx].name)

    def _on_sys_volume(self, scale) -> None:
        from .audio import list_sinks, set_sink_volume
        sinks = list_sinks()
        default = next((s for s in sinks if s.default), None)
        if default:
            set_sink_volume(default.name, scale.get_value())
            self._refresh_sys_label(default.name)

    def _refresh_sys_label(self, name: str) -> None:
        from .audio import list_sinks
        sinks = list_sinks()
        s = next((x for x in sinks if x.name == name), None)
        if s:
            import math
            db = 20.0 * math.log10(max(s.volume_pct / 100.0, 1e-6)) if s.volume_pct > 0 else -99
            self.lbl_sys.set_label(f"{s.volume_pct:.0f} % · {db:+.1f} dB")
            self.btn_mute_sys.set_active(s.muted)

    def _on_sys_mute(self, btn) -> None:
        from .audio import list_sinks, set_sink_mute
        sinks = list_sinks()
        default = next((s for s in sinks if s.default), None)
        if default:
            set_sink_mute(default.name, btn.get_active())

    # ------------------------------------------------------------------ applications
    def refresh(self) -> bool:
        try:
            sinks = list_sinks()
            labels = [s.description for s in sinks]
            model = self.dd_sink.get_model()
            if model is None or model.get_n_items() != len(labels):
                from gi.repository import GLib as _GLib
                self.dd_sink.set_model(_GLib.StringList.new(labels))
            default = next((s for s in sinks if s.default), None)
            if default:
                if not self.scale_sys.has_focus():
                    self.scale_sys.set_value(default.volume_pct)
                self._refresh_sys_label(default.name)
            self._refresh_apps()
            return True
        except Exception:
            return True

    def _refresh_apps(self) -> None:
        streams = list_app_streams()
        child = self.apps_box.get_first_child()
        while child is not None:
            nxt = child.get_next_sibling()
            self.apps_box.remove(child)
            child = nxt
        if not streams:
            self.apps_box.append(_label("Aucun flux audio d'application.", "dim"))
            return
        for st in streams:
            box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
            box.add_css_class("app-card")
            head = _row(spacing=8)
            name = _label(st.name, "mid-value")
            head.append(name)
            btn_mute = Gtk.ToggleButton.new_with_label("M")
            btn_mute.set_tooltip_text("Muet")
            btn_mute.set_active(st.muted)
            btn_mute.connect("toggled", lambda b, i=st.index: set_app_mute(i, b.get_active()))
            head.append(btn_mute)
            box.append(head)
            sc = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, 0.0, 500.0, 1.0)
            sc.set_hexpand(True)
            sc.set_value(st.volume_pct)
            sc.connect("value-changed", lambda s, i=st.index: set_app_volume(i, s.get_value()))
            box.append(sc)
            self.apps_box.append(box)

    # ------------------------------------------------------------------ EQ
    def _on_eq_toggle(self, btn) -> None:
        self._ensure_dsp()
        self.dsp_on = btn.get_active()
        if not self.dsp_on:
            self.dsp.stop()
            self._update_noise_ui()
        else:
            self._start_dsp()

    def _ensure_dsp(self) -> None:
        pass

    def _start_dsp(self) -> None:
        from .audio import list_sinks
        sinks = list_sinks()
        default = next((s for s in sinks if s.default), None)
        if default is None:
            return
        monitor = default.name + ".monitor"
        ok = self.dsp.start(monitor, default.name)
        if ok:
            gains = [s.get_value() for s in self.eq_scales]
            self.dsp.set_all_bands(gains)
        else:
            self.btn_eq_on.set_active(False)

    def _on_eq_changed(self, scale, i) -> None:
        if self.dsp_on and self.dsp.running:
            self.dsp.set_band(i, scale.get_value())

    def _on_eq_reset(self, btn) -> None:
        for s in self.eq_scales:
            s.set_value(0.0)
        if self.dsp.running:
            self.dsp.reset_eq()

    # ------------------------------------------------------------------ bruit
    def _on_noise_toggle(self, btn) -> None:
        if btn.get_active():
            if not self.dsp_on:
                self.btn_eq_on.set_active(True)
            self.scale_ns.set_sensitive(True)
            self.dsp.set_noise_reduction(int(self.scale_ns.get_value()))
            btn.set_label("Réduction de bruit ON")
        else:
            self.dsp.set_noise_reduction(0)
            self.scale_ns.set_sensitive(False)
            btn.set_label("Réduction de bruit OFF")
        self._update_noise_ui()

    def _on_ns_level(self, scale) -> None:
        self.dsp.set_noise_reduction(int(scale.get_value()))
        self._update_noise_ui()

    def _on_agc_toggle(self, btn) -> None:
        self.dsp.set_agc(btn.get_active())

    def _update_noise_ui(self) -> None:
        lvl = int(self.dsp.noise_reduction)
        self.lbl_noise_status.set_label(
            f"Pipeline {'actif' if self.dsp.running else 'inactif'} · "
            f"réduction bruit: {'ON (niveau ' + str(lvl) + ')' if lvl else 'OFF'} · "
            f"AGC: {'on' if self.btn_agc.get_active() else 'off'}")
