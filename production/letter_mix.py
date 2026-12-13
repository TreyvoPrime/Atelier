"""Build 20-second review mix from approved voice takes and local ambience."""

import json
import os
from pathlib import Path

import numpy as np

from audio.core import apply_fade, load_pcm, measure_audio, save_audio
from production.letter_audio import LINES, OUT


def mix():
    sr = 48000
    root = Path(
        os.environ.get("EVEN_ROSES_ASSETS", Path.home() / "Desktop/Even Roses Die")
    )
    mix = np.zeros((20 * sr, 2), np.float32)

    def insert(samples, t, peak):
        first = round(t * sr)
        pcm = samples[: len(mix) - first]
        mix[first : first + len(pcm)] += pcm * (
            peak / max(0.00001, float(np.max(abs(pcm))))
        )

    for i, (t, role, text) in enumerate(LINES):
        pcm, _ = load_pcm(OUT / f"line{i}.wav")
        insert(pcm, round(t * 24) / 24, 0.75)
    for n, level in [
        ("market_crowd", 0.064),
        ("mountain_wind", 0.033),
        ("footsteps_stone", 0.105),
    ]:
        path = root / "Audio" / "SFX" / f"sfx_{n}.wav"
        pcm, _ = load_pcm(path)
        length = round(3.68 * sr) if n.startswith("foot") else len(mix)
        pcm = np.tile(pcm, (1 + length // len(pcm), 1))[:length]
        insert(apply_fade(pcm, sr, 0.14, 0.32), 0, level)
    rng = np.random.default_rng(114)
    for t, duration, hz, peak in [
        (3.68, 0.53, 113, 0.057),
        (5.8, 0.17, 0, 0.056),
        (20 - 0.15, 0.12, 0, 0.004),
    ]:
        time = np.arange(round(sr * duration)) / sr
        noise = rng.normal(size=len(time))
        samples = np.convolve(noise, np.ones(19 if hz else 4), mode="same") * 0.18
        if hz:
            samples += np.sin(2 * np.pi * (hz + 48 * time) * time)
        samples *= np.sin(time * np.pi / duration) ** 2
        insert(np.column_stack((samples, samples)), t, peak)
    save_audio(mix, sr, OUT / "mix.wav")
    (OUT / "mix.json").write_text(
        json.dumps(measure_audio(mix, sr), indent=2, default=str)
    )


if __name__ == "__main__":
    mix()
