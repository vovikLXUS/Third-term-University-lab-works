from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
from matplotlib.animation import FuncAnimation, PillowWriter

PHI = np.linspace(0, 2 * np.pi, 1000)
R = 1 + np.cos(5 * PHI)
X = R * np.cos(PHI)
Y = R * np.sin(PHI)

DRAW = 80
MOVE = 160
TOTAL = DRAW + MOVE

GIF = Path(__file__).parent / "animation" / "curve.gif"


def setup_axes():
    fig, ax = plt.subplots(figsize=(6, 6))
    ax.set_xlim(-2.2, 2.2)
    ax.set_ylim(-2.2, 2.2)
    ax.set_aspect("equal")
    ax.set_xlabel("x")
    ax.set_ylabel("y")
    ax.set_title("МКР-1, варіант 4:  r = 1 + cos 5φ")
    ax.axhline(0, color="black", linewidth=0.8)
    ax.axvline(0, color="black", linewidth=0.8)
    ax.grid(True, alpha=0.3)

    curve, = ax.plot([], [], color="tab:blue", linewidth=2)
    trail, = ax.plot([], [], color="tab:orange", linewidth=3, alpha=0.7)
    ball, = ax.plot([], [], "o", color="tab:red", markersize=16)
    return fig, curve, trail, ball


def position(frame):
    last = len(PHI) - 1
    if frame < DRAW:
        return int(frame / (DRAW - 1) * last)
    return int((frame - DRAW) / MOVE * last * 2) % last


def update(frame):
    i = position(frame)

    if frame < DRAW:
        curve.set_data(X[:i + 1], Y[:i + 1])
    else:
        curve.set_data(X, Y)

    tail = slice(max(0, i - 40), i + 1)
    trail.set_data(X[tail], Y[tail])

    blink = (frame // 4) % 2 == 0
    ball.set_data([X[i]], [Y[i]])
    ball.set_markersize(18 if blink else 9)
    ball.set_color("tab:red" if blink else "gold")

    return curve, trail, ball


fig, curve, trail, ball = setup_axes()
anim = FuncAnimation(fig, update, frames=TOTAL, interval=40, blit=True)

GIF.parent.mkdir(exist_ok=True)
anim.save(GIF, writer=PillowWriter(fps=25))
print(f"анімація -> animation/{GIF.name}")

plt.show()