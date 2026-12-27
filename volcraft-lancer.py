#!/usr/bin/python3
"""VolCraft — lanceur (utilise /usr/bin/python3 avec PyGObject)."""
import os
import sys

HERE = os.path.dirname(os.path.realpath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

try:
    from volcraft.app import main
except ImportError as exc:
    sys.stderr.write(
        "VolCraft : impossible de charger les dépendances (%s).\n"
        "Installez python3-gobject, gtk4, gstreamer1-plugins-base et pulseaudio-utils.\n" % exc
    )
    raise SystemExit(1)

if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
EOF_MARKER_UNUSED