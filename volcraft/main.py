"""Installation du CSS."""
import os
import gi
gi.require_version("Gtk", "4.0"); gi.require_version("Gdk", "4.0")
from gi.repository import Gdk, Gtk  # noqa: E402


def _install_css() -> None:
    provider = Gtk.CssProvider()
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "style.css")
    try:
        with open(path, "rb") as fh:
            data = fh.read()
        provider.load_from_data(data)
        display = Gdk.Display.get_default()
        if display is not None:
            Gtk.StyleContext.add_provider_for_display(display, provider, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
    except Exception:
        pass
