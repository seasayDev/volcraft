"""Égaliseur paramétrique et réduction de bruit via GStreamer.

Pipeline : DEFAULT_SINK.monitor → audioconvert → equalizer(10 bandes) → webrtcdsp
(noise suppression) → volume → loopback vers le sink de sortie.

Le monitor du sink par défaut est capté en entrée ; le résultat repart vers le sink
de sortie choisi. Chaque modification de bande EQ / bruit s'applique à chaud via
les propriétés GStreamer sans redémarrer le pipeline.
"""
from __future__ import annotations

import os

import gi

gi.require_version("Gst", "1.0")
from gi.repository import Gst  # noqa: E402

Gst.init(None)

# bandes EQ paramétriques (fréquence, largeur Q, pré-gain max 12 dB)
BANDS = (
    ("29 Hz", 0), ("59 Hz", 1), ("119 Hz", 2), ("237 Hz", 3), ("474 Hz", 4),
    ("947 Hz", 5), ("1889 Hz", 6), ("3770 Hz", 7), ("7523 Hz", 8), ("15011 Hz", 9),
)


class DSP:
    """Moteur EQ + réduction de bruit ; inactif tant qu'aucun pipeline branché."""

    def __init__(self):
        self.pipeline = None
        self.eq = None
        self.webrtc = None
        self.volume = None
        self.running = False
        self.gains = [0.0] * len(BANDS)
        self.noise_reduction = 0.0
        self.output_sink = ""

    # ---------------------------------------------------------------- cycle
    def start(self, capture_monitor: str, output_sink: str) -> bool:
        self.stop()
        try:
            self.output_sink = output_sink
            chain = [
                f"pulsesrc device={capture_monitor}",
                "audioconvert",
                "audioresample",
            ]
            chain.append("equalizer-10bands name=eq10")
            chain.append("webrtcdsp name=webrtc echo-cancel=false high-pass-filter=false "
                          "noise-suppression=true noise-suppression-level=0 gain-control=false")
            chain.append(f"volume name=dspvol volume=1.0")
            chain.append(f"pulsesink name=dspout device={output_sink} sync=false")
            desc = " ! ".join(chain)
            self.pipeline = Gst.parse_launch(desc)
        except Exception:
            self.stop()
            return False
        self.eq = self.pipeline.get_by_name("eq10")
        self.webrtc = self.pipeline.get_by_name("webrtc")
        self.volume = self.pipeline.get_by_name("dspvol")
        ret = self.pipeline.set_state(Gst.State.PLAYING)
        if ret == Gst.StateChangeReturn.FAILURE:
            self.stop()
            return False
        self.running = True
        self._apply_all()
        return True

    def stop(self) -> None:
        if self.pipeline is not None:
            try:
                self.pipeline.set_state(Gst.State.NULL)
            except Exception:
                pass
            self.pipeline = None
        self.eq = None
        self.webrtc = None
        self.volume = None
        self.running = False

    # ---------------------------------------------------------------- EQ
    def set_band(self, index: int, gain_db: float) -> bool:
        if self.eq is None or not 0 <= index < len(BANDS):
            return False
        try:
            self.eq.set_property(f"band{index}", float(gain_db))
            self.gains[index] = float(gain_db)
            return True
        except Exception:
            return False

    def set_all_bands(self, gains: list[float]) -> bool:
        ok = True
        for i, g in enumerate(gains):
            if i < len(BANDS):
                ok = self.set_band(i, g) and ok
        return ok

    def reset_eq(self) -> bool:
        return self.set_all_bands([0.0] * len(BANDS))

    # ---------------------------------------------------------------- bruit
    def set_noise_reduction(self, level: int) -> bool:
        """0 = off, 1 faible … 3 max."""
        if self.webrtc is None:
            return False
        try:
            self.webrtc.set_property("noise-suppression-level", int(level))
            self.noise_reduction = float(level)
            return True
        except Exception:
            return False

    def set_agc(self, enabled: bool) -> bool:
        """AGC numérique WebRTC (gain-control) ; expérimental si nécessaire."""
        if self.webrtc is None:
            return False
        try:
            ok1 = self.webrtc.set_property("gain-control", enabled)
            ok2 = True
            if enabled:
                try:
                    ok2 = self.webrtc.set_property("target-level-dbfs", -18.0)
                except Exception:
                    ok2 = False
            return ok1 and ok2
        except Exception:
            return False

    def _apply_all(self) -> None:
        self.set_all_bands(self.gains)
        self.set_noise_reduction(int(self.noise_reduction))
