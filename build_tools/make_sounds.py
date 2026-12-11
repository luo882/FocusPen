"""Generate loopable ambient WAVs: rain and pen scratch."""
from __future__ import annotations

import wave
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "assets" / "sounds"
OUT.mkdir(parents=True, exist_ok=True)
SR = 44100
SECONDS = 8.0


def lowpass(x: np.ndarray, alpha: float) -> np.ndarray:
    y = np.empty_like(x)
    acc = 0.0
    for i, v in enumerate(x):
        acc += alpha * (v - acc)
        y[i] = acc
    return y


def loopify(x: np.ndarray, fade: int = 4000) -> np.ndarray:
    if len(x) <= fade * 2:
        return x
    head = x[:fade]
    tail = x[-fade:]
    ramp = np.linspace(0.0, 1.0, fade)
    x[:fade] = head * ramp + tail * (1.0 - ramp)
    return x[: len(x) - fade]


def write(name: str, data: np.ndarray) -> None:
    data = np.clip(data, -1.0, 1.0)
    pcm = (data * 32767).astype(np.int16)
    path = OUT / name
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(pcm.tobytes())
    print(path.name, path.stat().st_size)


def rain() -> None:
    rng = np.random.default_rng(7)
    n = int(SR * SECONDS)
    base = rng.normal(0, 0.22, n)
    body = lowpass(base, 0.06)
    hiss = lowpass(rng.normal(0, 0.05, n), 0.5)
    mod = 0.72 + 0.28 * np.sin(np.linspace(0, np.pi * 6, n))
    x = (body * 0.55 + hiss * 0.18) * mod
    write("rain.wav", loopify(x) * 0.6)


def pen() -> None:
    rng = np.random.default_rng(21)
    n = int(SR * SECONDS)
    x = np.zeros(n)
    t = 0
    while t < n - SR // 2:
        length = int(SR * rng.uniform(0.05, 0.18))
        burst = rng.normal(0, 1.0, length)
        burst = lowpass(burst, 0.35) - lowpass(burst, 0.08) * 0.5
        env = np.sin(np.linspace(0, np.pi, length)) ** 1.6
        x[t : t + length] += burst * env * rng.uniform(0.10, 0.26)
        t += length + int(SR * rng.uniform(0.04, 0.30))
    write("pen.wav", loopify(x) * 0.8)


if __name__ == "__main__":
    rain()
    pen()
