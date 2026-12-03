"""
Семестрова робота з прикладної математики
Виконав: Дацишин Володимир, група ІПЗ-23
Варіант 1.84

Завдання: зобразити задану картину, підписати, прикрасити, зробити анімацію
певного руху та скласти рівняння.

1.84) еліпса, який проходить через точку A(4; -1) і дотикається до прямої
      x + 4y - 10 = 0, якщо осі збігаються з координатними осями.

Усі невідомі (півосі еліпса, точки дотику, межі графіка) знаходяться
програмно — у коді задано лише те, що дане в умові.

Запуск:
    python steam_project.py          — показати картину й анімацію
    python steam_project.py --save   — додатково зберегти picture.png і animation.gif
"""

import os
import sys

import numpy as np
import sympy as sp
import matplotlib.pyplot as plt
from matplotlib.animation import FuncAnimation, PillowWriter

PX, PY = 4, -1          # точка A(4; -1)
LA, LB, LC = 1, 4, -10  # пряма LA*x + LB*y + LC = 0

OUT_DIR = os.path.dirname(os.path.abspath(__file__))


def solve_ellipses():
    """Повертає список пар (a^2, b^2) для еліпсів x^2/a^2 + y^2/b^2 = 1."""
    u, v = sp.symbols('u v', positive=True)  # u = a^2, v = b^2

    through_point = sp.Eq(PX**2 / u + PY**2 / v, 1)

    tangency = sp.Eq(LA**2 * u + LB**2 * v, LC**2)

    return sp.solve([through_point, tangency], [u, v], dict=True)


def tangency_point(u, v):
    """Точка дотику прямої до еліпса x^2/u + y^2/v = 1."""
    x, y = sp.symbols('x y', real=True)
    sol = sp.solve([sp.Eq(x**2 / u + y**2 / v, 1),
                    sp.Eq(LA * x + LB * y + LC, 0)], [x, y], dict=True)
    return float(sol[0][x]), float(sol[0][y])


def ellipse_xy(a, b, t):
    """Параметричне задання еліпса: x = a*cos(t), y = b*sin(t)."""
    return a * np.cos(t), b * np.sin(t)


def line_xy(x):
    """y прямої LA*x + LB*y + LC = 0."""
    return -(LA * x + LC) / LB


def setup_axes(ax, limit):
    """Оформлення координатної площини (прикрашання картини)."""
    ax.set_xlim(-limit, limit)
    ax.set_ylim(-limit * 0.7, limit * 0.7)
    ax.set_aspect('equal')
    ax.grid(True, linestyle=':', alpha=0.5)
    ax.axhline(0, color='black', linewidth=1.2)
    ax.axvline(0, color='black', linewidth=1.2)
    ax.set_xlabel('x')
    ax.set_ylabel('y')


def build_figure(ellipses):
    """Малює еліпси, пряму, точку A і точки дотику. Повертає (fig, ax)."""
    limit = 1.3 * max(max(e['a'], e['b']) for e in ellipses)
    t = np.linspace(0, 2 * np.pi, 400)

    fig, ax = plt.subplots(figsize=(9, 6))
    setup_axes(ax, limit)

    xs = np.linspace(-limit, limit, 2)
    ax.plot(xs, line_xy(xs), color='#7f8c8d', linewidth=2,
            label=f'пряма  x + {LB}y - {abs(LC)} = 0')

    for e in ellipses:
        x, y = ellipse_xy(e['a'], e['b'], t)
        ax.plot(x, y, color=e['color'], linewidth=2.2, label=e['label'])
        ax.plot(*e['tp'], 'o', color=e['color'], markersize=7)
        ax.annotate(f"T({e['tp'][0]:.2f}; {e['tp'][1]:.2f})", e['tp'],
                    textcoords='offset points', xytext=(8, 8),
                    color=e['color'], fontsize=9)

    ax.plot(PX, PY, 'o', color='#c0392b', markersize=9, zorder=5)
    ax.annotate(f'A({PX}; {PY})', (PX, PY), textcoords='offset points',
                xytext=(10, -16), color='#c0392b', fontsize=11, weight='bold')

    ax.set_title('Варіант 1.84: еліпси через точку A(4; -1),\n'
                 'що дотикаються до прямої x + 4y - 10 = 0', fontsize=13)
    ax.legend(loc='lower left', fontsize=9)
    fig.tight_layout()
    return fig, ax


def animate(fig, ax, ellipses, frames=180):
    """Точка рівномірно рухається по кожному еліпсу, тягнучи радіус-вектор."""
    movers, vectors, traces = [], [], []
    for e in ellipses:
        movers.append(ax.plot([], [], 'o', color=e['color'], markersize=10)[0])
        vectors.append(ax.plot([], [], '--', color=e['color'], linewidth=1)[0])
        traces.append(ax.plot([], [], color=e['color'], linewidth=4, alpha=0.3)[0])

    def update(frame):
        t_end = 2 * np.pi * frame / frames
        tt = np.linspace(0, t_end, max(frame, 2))
        for e, mover, vector, trace in zip(ellipses, movers, vectors, traces):
            x, y = ellipse_xy(e['a'], e['b'], t_end)
            mover.set_data([x], [y])
            vector.set_data([0, x], [0, y])
            trace.set_data(*ellipse_xy(e['a'], e['b'], tt))
        return movers + vectors + traces

    return FuncAnimation(fig, update, frames=frames, interval=30, blit=True)


def main():
    save = '--save' in sys.argv
    colors = ['#2980b9', '#27ae60', '#8e44ad', '#f39c12']

    ellipses = []
    print('Розв\'язки системи рівнянь:')
    for i, sol in enumerate(solve_ellipses()):
        u, v = sol[sp.Symbol('u', positive=True)], sol[sp.Symbol('v', positive=True)]
        fmt = lambda w: str(w) if w.is_Integer else f'({w})'
        eq = f'x^2/{fmt(u)} + y^2/{fmt(v)} = 1'
        print(f'  a^2 = {u},  b^2 = {v}   ->   {eq}')
        ellipses.append({
            'a': float(sp.sqrt(u)), 'b': float(sp.sqrt(v)),
            'tp': tangency_point(u, v),
            'color': colors[i % len(colors)],
            'label': eq,
        })

    fig, ax = build_figure(ellipses)
    if save:
        fig.savefig(os.path.join(OUT_DIR, 'picture.png'), dpi=150)

    anim = animate(fig, ax, ellipses)
    if save:
        anim.save(os.path.join(OUT_DIR, 'animation.gif'), writer=PillowWriter(fps=25))
        print('Збережено picture.png і animation.gif')
    plt.show()


if __name__ == '__main__':
    main()
