# VolCraft

**Control your system audio like a studio** — desktop-wide volume up to **+500 %**, per-application mixing, a 10-band equalizer and noise reduction, in one GTK 4 app.

[![GTK 4](https://img.shields.io/badge/UI-GTK%204-ea4c89)](https://gtk.org/)
[![PipeWire](https://img.shields.io/badge/audio-PulseAudio%2FPipeWire-6f4e9c)](https://pipewire.org/)
[![License: MIT](https://img.shields.io/badge/license-MIT-yellow)](LICENSE)

## Features

- **System volume up to +500 %** (+41,94 dB) — PulseAudio/PipeWire accepts it natively; the slider goes far beyond GNOME's 100 % for quiet sources
- **Per-application volume** (sink-inputs): every playing app is listed with its own slider, mute and (coming: move to another output)
- **10-band parametric equalizer** (±12 dB, 29 Hz → 15 kHz) applied live to the default monitor, toggleable
- **Noise reduction** (WebRTC Voice Processor): suppression level 0–3, high-pass, AGC toggle — live, toggleable
- Live refresh every 2 s; language follows your system (French on `fr_*`, English otherwise)

## How it works

VolCraft drives **PulseAudio/PipeWire directly** through `pactl` for mixing, and a small **GStreamer pipeline** for the DSP:

```
DEFAULT_SINK.monitor → audioconvert → equalizer-10bands → webrtcdsp
(noise suppression + AGC) → volume → pulsesink DEFAULT_SINK
```

Everything applies live, without restarting the pipeline.

## Requirements

- Linux with GTK ≥ 4.10, GStreamer ≥ 1.22 (`equalizer-10bands`, `webrtcdsp`), `pulseaudio-utils` (`pactl`), Python ≥ 3.10 with PyGObject.

```bash
sudo dnf install python3-gobject-base gtk4 gstreamer1-plugins-base pulseaudio-utils
```

## Usage

```bash
./volcraft-lancer.py
```

Tabs: **System** (default output, volume ≤ 500 %, mute), **Applications** (per-app sliders), **Égaliseur** (10 bands ±12 dB, toggle), **Bruit** (noise reduction level 0–3, AGC).

## Known limits

- The DSP loopback re-injects the processed monitor into the same sink: enable it only when you need EQ/noise reduction, and mind feedback if your microphone monitors the same sink.
- Volume > 100 % amplifies digitally: a loud source may clip (the slider goes to +500 %, use with care).
- Per-app move-to-output and recording are not yet implemented.
