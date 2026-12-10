"""One-off colour-blind check for the street ramp. Not part of the app."""

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.patches import Rectangle

PROTAN = np.array(
    [
        [0.152286, 1.052583, -0.204868],
        [0.114503, 0.786281, 0.099216],
        [-0.003882, -0.048116, 1.051998],
    ]
)
DEUTAN = np.array(
    [
        [0.367322, 0.860646, -0.227968],
        [0.280085, 0.672501, 0.047413],
        [-0.011820, 0.042940, 0.968881],
    ]
)


def srgb_to_linear(channel: np.ndarray) -> np.ndarray:
    c = channel / 255.0
    return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)


def linear_to_srgb(channel: np.ndarray) -> np.ndarray:
    c = np.clip(channel, 0, 1)
    return np.where(c <= 0.0031308, c * 12.92, 1.055 * np.power(c, 1 / 2.4) - 0.055)


def hex_to_rgb(value: str) -> np.ndarray:
    value = value.lstrip("#")
    return np.array([int(value[i : i + 2], 16) for i in (0, 2, 4)], dtype=float)


def rgb_to_hex(rgb: np.ndarray) -> str:
    values = np.clip(np.round(np.clip(rgb, 0, 1) * 255), 0, 255).astype(int)
    return "#{:02x}{:02x}{:02x}".format(*values)


def simulate(stops: list[str], matrix: np.ndarray) -> list[str]:
    out = []
    for stop in stops:
        linear = srgb_to_linear(hex_to_rgb(stop))
        out.append(rgb_to_hex(linear_to_srgb(matrix @ linear)))
    return out


PLANNED = ["#7dcfb6", "#e6c35c", "#f08a3e", "#e23d2b"]
ALTERNATIVE = ["#fef0d9", "#fdcc8a", "#fc8d59", "#d7301f"]
MINUTES = ["0 min", "10 min", "20 min", "40 min"]
ROWS = [
    ("Planned, as seen", PLANNED),
    ("Planned, deuteranopia", simulate(PLANNED, DEUTAN)),
    ("Planned, protanopia", simulate(PLANNED, PROTAN)),
    ("Alternative, as seen", ALTERNATIVE),
    ("Alternative, deuteranopia", simulate(ALTERNATIVE, DEUTAN)),
    ("Alternative, protanopia", simulate(ALTERNATIVE, PROTAN)),
]


def main() -> None:
    figure, axis = plt.subplots(figsize=(11.2, 7.4), dpi=140)
    figure.patch.set_facecolor("#0c0c0c")
    axis.set_facecolor("#0c0c0c")
    axis.set_xlim(-3.35, 4.15)
    axis.set_ylim(-0.55, len(ROWS) + 0.85)
    axis.axis("off")

    for column, minute in enumerate(MINUTES):
        axis.text(column + 0.42, len(ROWS) + 0.35, minute, color="#f2f2f2", fontsize=11, ha="center", va="bottom")

    for row, (title, stops) in enumerate(ROWS):
        y = len(ROWS) - 1 - row
        axis.text(-0.25, y + 0.38, title, color="#f2f2f2", fontsize=11, ha="right", va="center")
        for column, colour in enumerate(stops):
            axis.add_patch(Rectangle((column, y + 0.08), 0.84, 0.62, facecolor=colour, edgecolor="none"))
            axis.plot(
                [column + 0.08, column + 0.76],
                [y - 0.08, y - 0.08],
                color=colour,
                linewidth=2.2,
                solid_capstyle="round",
            )

    figure.tight_layout(pad=0.6)
    path = Path(__file__).with_name("color-ramps.png")
    figure.savefig(path, facecolor=figure.get_facecolor())
    print(path)


if __name__ == "__main__":
    main()
