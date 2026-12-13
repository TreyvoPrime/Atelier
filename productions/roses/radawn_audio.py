from pathlib import Path
import numpy as np
from audio.core import save_audio
from audio.ambience import synthesize_ambience_bed

folder = Path("build/radawn-opening")
sr = 48000
t = np.arange(30 * sr) / sr
rng = np.random.default_rng(732)
score = np.zeros_like(t)
for start, end, notes in [
    (0, 9, (55, 82.407, 110, 130.813)),
    (7, 16, (43.654, 65.406, 87.307, 130.813)),
    (14, 24, (48.999, 73.416, 97.999, 146.832)),
    (21, 30, (41.203, 61.735, 82.407, 110)),
]:
    x = t[int(start * sr) : int(end * sr)] - start
    env = np.sin(np.pi * x / (end - start)) ** 1.6
    for i, f in enumerate(notes):
        osc = sum(
            np.sin(
                2 * np.pi * f * h * x + 0.22 * np.sin(2 * np.pi * (0.32 + i * 0.09) * x)
            )
            / (h * h)
            for h in (1, 2, 3, 4)
        )
        score[int(start * sr) : int(end * sr)] += osc * env * 0.019
save_audio(np.column_stack((score, score)), sr, folder / "score.wav", fmt="wav")
synthesize_ambience_bed("forest", 30, folder / "ambience.wav", intensity=0.15)
fx = np.zeros_like(t)
for when, amp, fs in [
    (8.5, 0.042, (220, 331, 552)),
    (12, 0.029, (220, 331, 552)),
    (25.4, 0.07, (1060, 2187, 3178)),
    (25.66, 0.065, (998, 1951, 3029)),
]:
    x = t[int(when * sr) :] - when
    fx[int(when * sr) :] += (
        amp
        * np.exp(-x * (3 if when < 20 else 23))
        * sum(np.sin(2 * np.pi * f * x) for f in fs)
        / 3
    )
x = t - 23.5
fx += (
    np.exp(-3 * x * x)
    * (0.05 * np.sin(2 * np.pi * 62 * x) + 0.025 * np.sin(2 * np.pi * 96 * x))
    * np.sin(2 * np.pi * 8 * x) ** 2
)
save_audio(np.column_stack((fx, fx)), sr, folder / "effects.wav", fmt="wav")
