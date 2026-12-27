"""Contrôle audio système : sinks, sink-inputs, volumes > 100 % (via pactl)."""
from __future__ import annotations

import json
import os
import re
import subprocess
from dataclasses import dataclass, field

PACTL = os.environ.get("VOLCRAFT_PACTL", "/usr/bin/pactl")
MAX_PCT = 500.0  # +500 % demandé


@dataclass
class Sink:
    name: str
    description: str
    volume_pct: float = 100.0
    muted: bool = False
    default: bool = False
    channels: int = 2


@dataclass
class AppStream:
    index: int
    name: str          # application.node.name / media.name
    sink: str
    volume_pct: float
    muted: bool
    pid: int | None = None


def _run(args: list[str]) -> str:
    try:
        r = subprocess.run([PACTL] + args, capture_output=True, text=True, timeout=5)
        return r.stdout or ""
    except Exception:
        return ""


def _parse_vol(text: str) -> float:
    m = re.search(r"Volume:\s*(.*)", text)
    if not m:
        return 100.0
    vals = re.findall(r"(\d+)%", m.group(1))
    if not vals:
        return 100.0
    pcts = [float(v) for v in vals]
    return sum(pcts) / len(pcts)


def list_sinks() -> list[Sink]:
    out = _run(["list", "sinks"])
    sinks: list[Sink] = []
    blocks = out.split("\n\n")
    default = _run(["get-default-sink"]).strip()
    for block in blocks:
        m = re.search(r"Name:\s*(\S+)", block)
        if not m:
            continue
        d = re.search(r"Description:\s*(.*)", block)
        vol = _parse_vol(block)
        muted = "Mute: yes" in block
        sinks.append(Sink(name=m.group(1), description=(d.group(1).strip() if d else m.group(1)),
                          volume_pct=vol, muted=muted, default=(m.group(1) == default)))
    return sinks


def list_app_streams() -> list[AppStream]:
    out = _run(["list", "sink-inputs"])
    streams: list[AppStream] = []
    blocks = out.split("\n\n")
    for block in blocks:
        m = re.search(r"Sink Input #(\d+)", block)
        if not m:
            continue
        idx = int(m.group(1))
        sink = re.search(r"Sink:\s*(\S+)", block)
        name = "?"
        for pat in (r"application.name\s*=\s*\"([^\"]+)\"", r"media.name\s*=\s*\"([^\"]+)\"",
                    r"node.name\s*=\s*\"([^\"]+)\""):
            nm = re.search(pat, block)
            if nm:
                name = nm.group(1)
                break
        vol = _parse_vol(block)
        muted = "Mute: yes" in block
        pid = None
        pm = re.search(r"application.process.id\s*=\s*\"(\d+)\"", block)
        if pm:
            pid = int(pm.group(1))
        streams.append(AppStream(index=idx, name=name, sink=(sink.group(1) if sink else ""),
                                 volume_pct=vol, muted=muted, pid=pid))
    return streams


def set_sink_volume(name: str, pct: float) -> bool:
    pct = max(0.0, min(MAX_PCT, pct))
    r = subprocess.run([PACTL, "set-sink-volume", name, f"{pct:g}%"],
                       capture_output=True, text=True, timeout=5)
    return r.returncode == 0


def set_sink_mute(name: str, muted: bool) -> bool:
    r = subprocess.run([PACTL, "set-sink-mute", name, "yes" if muted else "no"],
                       capture_output=True, text=True, timeout=5)
    return r.returncode == 0


def set_app_volume(idx: int, pct: float) -> bool:
    pct = max(0.0, min(MAX_PCT, pct))
    r = subprocess.run([PACTL, "set-sink-input-volume", str(idx), f"{pct:g}%"],
                       capture_output=True, text=True, timeout=5)
    return r.returncode == 0


def set_app_mute(idx: int, muted: bool) -> bool:
    r = subprocess.run([PACTL, "set-sink-input-mute", str(idx), "yes" if muted else "no"],
                       capture_output=True, text=True, timeout=5)
    return r.returncode == 0


def set_default_sink(name: str) -> bool:
    r = subprocess.run([PACTL, "set-default-sink", name], capture_output=True, text=True, timeout=5)
    return r.returncode == 0


def move_app(idx: int, sink: str) -> bool:
    r = subprocess.run([PACTL, "move-sink-input", str(idx), sink], capture_output=True, text=True, timeout=5)
    return r.returncode == 0
