"""Composants d'interface réutilisables (cartes, badges, sliders)."""
from __future__ import annotations

import gi
gi.require_version("Gtk", "4.0")
from gi.repository import Gtk  # noqa: E402


def label(text="", *classes, wrap=False, xalign=0.0, selectable=False):
    lbl = Gtk.Label(label=text)
    for c in classes:
        lbl.add_css_class(c)
    lbl.set_wrap(wrap)
    lbl.set_xalign(xalign)
    lbl.set_selectable(selectable)
    return lbl


def row(*children, spacing=6, hexpand=False, vexpand=False):
    box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=spacing)
    for c in children:
        box.append(c)
    if hexpand:
        box.set_hexpand(True)
    if vexpand:
        box.set_vexpand(True)
    return box


def col(*children, spacing=6, hexpand=False, vexpand=False):
    box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=spacing)
    for c in children:
        box.append(c)
    if hexpand:
        box.set_hexpand(True)
    if vexpand:
        box.set_vexpand(True)
    return box


def card(classes=()):
    box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
    box.add_css_class("vc-card")
    for c in classes:
        box.add_css_class(c)
    box.set_margin_top(6)
    box.set_margin_bottom(6)
    return box


def badge(text, css="pill-off"):
    lbl = Gtk.Label(label=text)
    lbl.add_css_class("vc-badge")
    lbl.add_css_class(css)
    return lbl


def page():
    box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=14)
    box.set_margin_top(12)
    box.set_margin_bottom(8)
    box.set_margin_start(14)
    box.set_margin_end(14)
    return box


def section(title):
    b = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
    b.add_css_class("vc-section")
    b.append(label(title.upper(), "vc-section-title"))
    return b
