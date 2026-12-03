"""
Лабораторна робота № 4
Дисципліна: Прикладна математика
Тема: Анімація
Виконав: Дацишин Володимир, група ІПЗ-23
Варіант: 8

Завдання:
  1. Анімація кривої варіанта 8 (Лаб. 2, завдання 1б):
     y = 2*sin^2(t) + sin(2t),  x = tg(t).
     Крива виїжджає з лівого боку, доходить до правого, не зникає за межею,
     а повертається назад; цикли повторюються. Під час руху крива змінює колір.
  2. «Оживлення» поверхні з альбому (Лаб. 3, варіант 8):
     z = sin(r) / r, r = sqrt(x^2 + y^2) — поверхня «сомбреро».
  3. Анімація кривої варіанта 8 у полярній системі (Лаб. 2, завдання 2):
     rho = (5/3) / (1 - (4/3) * sin(phi)).
     Спочатку крива промальовується, потім починає обертатися навколо полюса.

Запуск:
    python lab4.py          — показати всі три анімації послідовно
    python lab4.py 2        — показати лише анімацію № 2
    python lab4.py 1 --save — зберегти анімацію № 1 у GIF (папка animations/)
"""

import os
import sys

import numpy as np
import matplotlib.pyplot as plt
from matplotlib import cm
from matplotlib.colors import Normalize
from matplotlib.animation import FuncAnimation, PillowWriter

# Папка для збереження GIF-файлів (створюється лише за потреби)
ANIM_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "animations")

# Палітра, якою крива послідовно змінює колір під час руху (більше трьох кольорів)
COLORS = ['#2980b9', '#27ae60', '#f39c12', '#c0392b', '#8e44ad']

# Скільки кадрів крива «тримає» один колір
FRAMES_PER_COLOR = 25


def _save_or_show(anim, fig, filename, save, fps=30):
    """
    Або записує анімацію у GIF-файл, або відкриває інтерактивне вікно.
    anim — об'єкт FuncAnimation (його обов'язково треба тримати у змінній,
           інакше збирач смiття видалить анімацію і вікно буде нерухомим).
    """
    if save:
        os.makedirs(ANIM_DIR, exist_ok=True)
        path = os.path.join(ANIM_DIR, filename)
        anim.save(path, writer=PillowWriter(fps=fps), dpi=100)
        print(f"  Збережено: {path}")
        plt.close(fig)
    else:
        plt.show()


# ЗАВДАННЯ 1: КРИВА, ЩО РУХАЄТЬСЯ ЗЛІВА ВПРАВО І НАЗАД
def task1_moving_curve(save=False):
    """
    Крива варіанта 8 (Лаб. 2, завд. 1б) задана параметрично:
        x = tg(t),  y = 2*sin^2(t) + sin(2t),   t з (-pi/2; pi/2).

    Ідея анімації: форму кривої обчислюємо один раз, а в кожному кадрі
    малюємо її зі зсувом dx по горизонталі (і невеликим зсувом dy по вертикалі).
    Зсув dx змінюється за «трикутним» законом: половину циклу зростає
    (рух вправо), половину — спадає (рух назад вліво). Тому крива
    доходить до межі, «дотикається» її та повертається.
    """
    # --- 1. Форма кривої (обчислюється один раз) ---
    t = np.linspace(-np.pi / 2 + 0.02, np.pi / 2 - 0.02, 2000)
    x_curve = np.tan(t)
    y_curve = 2 * np.sin(t) ** 2 + np.sin(2 * t)

    # tg(t) прямує до нескінченності, тому беремо лише видиму частину кривої
    visible = np.abs(x_curve) <= 6.0
    x_curve, y_curve = x_curve[visible], y_curve[visible]

    half_width = 6.0          # півширина кривої
    x_limit = 16.0            # межі вікна по X
    left = -x_limit + half_width    # крайнє ліве положення центра кривої
    right = x_limit - half_width    # крайнє праве положення центра кривої

    period = 240              # кадрів на повний цикл «вправо + назад»
    half = period // 2        # кадрів на один прохід в один бік

    # --- 2. Підготовка вікна ---
    fig, ax = plt.subplots(figsize=(12, 6))
    fig.canvas.manager.set_window_title("Завдання 1. Рух кривої")

    ax.set_xlim(-x_limit, x_limit)
    ax.set_ylim(-4, 6)
    ax.axhline(0, color='black', linewidth=0.8, linestyle='--')
    ax.axvline(0, color='black', linewidth=0.8, linestyle='--')
    ax.grid(True, linestyle=':', alpha=0.6)
    ax.set_xlabel("Вісь X", fontsize=11)
    ax.set_ylabel("Вісь Y", fontsize=11)
    ax.set_title(r"Анімація кривої (Варіант 8): $x = \mathrm{tg}\,t,\ "
                 r"y = 2\sin^2 t + \sin 2t$", fontsize=13, fontweight='bold')

    # Порожня лінія, координати та колір якої оновлюються у кожному кадрі
    line, = ax.plot([], [], linewidth=2.8, color=COLORS[0])
    # Текстова підказка про поточний напрям руху
    info = ax.text(0.02, 0.95, "", transform=ax.transAxes, fontsize=10,
                   va='top', bbox=dict(boxstyle='round', fc='white', alpha=0.8))

    # --- 3. Функція одного кадру ---
    def update(frame):
        phase = frame % period            # номер кадру всередині циклу
        progress = (phase % half) / half  # 0 -> 1 всередині одного проходу

        if phase < half:                  # перша половина циклу — рух вправо
            dx = left + (right - left) * progress
            direction = "Напрямок: вправо -->"
        else:                             # друга половина — рух назад вліво
            dx = right - (right - left) * progress
            direction = "Напрямок: <-- вліво"

        # Невеликий вертикальний рух (дозволений умовою завдання)
        dy = 1.2 * np.sin(2 * np.pi * frame / period)

        line.set_data(x_curve + dx, y_curve + dy)
        # Колір змінюється кожні FRAMES_PER_COLOR кадрів по колу палітри
        line.set_color(COLORS[(frame // FRAMES_PER_COLOR) % len(COLORS)])
        info.set_text(f"{direction}\nзсув X = {dx:+.1f}")
        return line, info

    anim = FuncAnimation(fig, update, frames=period, interval=20, blit=True)
    _save_or_show(anim, fig, "task1_moving_curve.gif", save, fps=40)


# ЗАВДАННЯ 2: «ОЖИВЛЕННЯ» ПОВЕРХНІ З АЛЬБОМУ
def task2_animated_surface(save=False):
    """
    Поверхня варіанта 8 з альбому (Лаб. 3, завд. 3):
        z = sin(r) / r,  r = sqrt(x^2 + y^2),  у точці r = 0 доозначаємо z = 1.

    Оживлення складається з двох одночасних рухів:
      * амплітуда поверхні множиться на cos(phase) — «сомбреро» пульсує,
        хвилі піднімаються і опускаються, проходячи через площину z = 0;
      * камера повільно обертається навколо вертикальної осі (view_init).
    Кожен кадр поверхню треба перемалювати заново, бо plot_surface
    не вміє оновлювати вже побудовану сітку.
    """
    # --- 1. Сітка та стала «форма» поверхні ---
    x = np.linspace(-10, 10, 120)
    y = np.linspace(-10, 10, 120)
    X, Y = np.meshgrid(x, y)
    R = np.sqrt(X ** 2 + Y ** 2)
    with np.errstate(invalid='ignore', divide='ignore'):
        Z0 = np.where(R == 0, 1.0, np.sin(R) / R)   # z = sin(r)/r

    frames = 120                                     # кадрів на повний цикл
    norm = Normalize(vmin=-1.0, vmax=1.0)            # фіксована шкала кольорів

    # --- 2. Підготовка вікна ---
    fig = plt.figure(figsize=(11, 8))
    fig.canvas.manager.set_window_title("Завдання 2. Оживлена поверхня")
    ax = fig.add_subplot(111, projection='3d')

    # Кольорову шкалу створюємо один раз (окремо від поверхні),
    # бо сама поверхня у кожному кадрі видаляється
    mappable = cm.ScalarMappable(norm=norm, cmap=cm.coolwarm)
    fig.colorbar(mappable, ax=ax, shrink=0.6, aspect=15, pad=0.08,
                 label='Значення z')

    def update(frame):
        phase = 2 * np.pi * frame / frames
        Z = Z0 * np.cos(phase)            # пульсація амплітуди

        ax.clear()                        # прибираємо поверхню попереднього кадру
        ax.plot_surface(X, Y, Z, cmap=cm.coolwarm, norm=norm,
                        rstride=2, cstride=2, linewidth=0, antialiased=True)

        # Межі та підписи треба виставляти після кожного clear()
        ax.set_xlim(-10, 10)
        ax.set_ylim(-10, 10)
        ax.set_zlim(-1.1, 1.1)
        ax.set_xlabel("Вісь X", labelpad=8)
        ax.set_ylabel("Вісь Y", labelpad=8)
        ax.set_zlabel("Вісь Z", labelpad=8)
        ax.set_title(r"Оживлена поверхня «сомбреро»: "
                     r"$z = \dfrac{\sin\sqrt{x^2+y^2}}{\sqrt{x^2+y^2}}$"
                     f"\nамплітуда = {np.cos(phase):+.2f}",
                     fontsize=13, fontweight='bold', pad=18)
        # Обертання камери: кут азимуту лінійно зростає від кадру до кадру
        ax.view_init(elev=35, azim=-55 + 3 * frame)
        return ()

    # blit=False, бо 3D-сцена перемальовується повністю
    anim = FuncAnimation(fig, update, frames=frames, interval=50, blit=False)
    _save_or_show(anim, fig, "task2_animated_surface.gif", save, fps=20)


# ЗАВДАННЯ 3: ПОЛЯРНА КРИВА — ПРОМАЛЬОВУВАННЯ, А ПОТІМ ОБЕРТАННЯ
def task3_polar_curve(save=False):
    """
    Крива варіанта 8 у полярній системі координат (Лаб. 2, завд. 2):
        rho = a / (1 + b*sin(phi)),  a = 5/3,  b = -4/3.
    Оскільки ексцентриситет |b| = 4/3 > 1, це гілка гіперболи.
    Крива визначена не всюди: знаменник 1 - (4/3)sin(phi) = 0 при
    sin(phi) = 3/4, тому кути біля асимптотичних напрямків пропускаємо.

    Анімація має дві фази, які циклічно повторюються:
      фаза 1 (промальовування) — у кадрі показуємо перші k точок кривої;
      фаза 2 (рух) — уся крива обертається навколо полюса: до кута phi
                     додаємо наростаючий зсув.
    """
    a, b = 5.0 / 3.0, -4.0 / 3.0

    # --- 1. Точки кривої (одна неперервна гілка, де rho > 0) ---
    phi_asymp = np.arcsin(0.75)                       # sin(phi) = 3/4
    delta = 0.06                                      # відступ від асимптоти
    phi = np.linspace(np.pi - phi_asymp + delta,
                      phi_asymp - delta + 2 * np.pi, 900)
    rho = a / (1 + b * np.sin(phi))

    n = len(phi)
    draw_frames = 90          # кадрів на промальовування
    move_frames = 180         # кадрів на обертання
    total = draw_frames + move_frames

    # --- 2. Підготовка полярного вікна ---
    fig = plt.figure(figsize=(8, 8))
    fig.canvas.manager.set_window_title("Завдання 3. Полярна крива")
    ax = fig.add_subplot(111, projection='polar')
    ax.set_rlim(0, 15)
    ax.grid(True, linestyle=':', alpha=0.7)
    ax.set_title(r"Анімація кривої (Варіант 8): "
                 r"$\rho = \dfrac{5/3}{1 - \frac{4}{3}\sin\varphi}$",
                 fontsize=13, fontweight='bold', pad=20)

    line, = ax.plot([], [], linewidth=2.8, color=COLORS[0])
    head, = ax.plot([], [], 'o', color='#c0392b', markersize=7)  # «вістря» кривої
    info = ax.text(0.02, 0.98, "", transform=ax.transAxes, fontsize=10,
                   va='top', bbox=dict(boxstyle='round', fc='white', alpha=0.8))

    def update(frame):
        step = frame % total

        if step < draw_frames:
            # Фаза 1: показуємо лише початкову частину кривої
            k = max(2, int(n * (step + 1) / draw_frames))
            line.set_data(phi[:k], rho[:k])
            head.set_data([phi[k - 1]], [rho[k - 1]])
            info.set_text(f"фаза 1: промальовування {100 * k // n} %")
        else:
            # Фаза 2: крива готова і обертається навколо полюса
            turn = 2 * np.pi * (step - draw_frames) / move_frames
            line.set_data(phi + turn, rho)
            head.set_data([], [])
            info.set_text(f"фаза 2: обертання на {np.degrees(turn):.0f}°")

        line.set_color(COLORS[(frame // FRAMES_PER_COLOR) % len(COLORS)])
        return line, head, info

    anim = FuncAnimation(fig, update, frames=total, interval=30, blit=True)
    _save_or_show(anim, fig, "task3_polar_curve.gif", save, fps=30)


def main():
    tasks = {
        '1': ("Рух кривої зліва вправо і назад", task1_moving_curve),
        '2': ("Оживлення поверхні «сомбреро»", task2_animated_surface),
        '3': ("Полярна крива: малювання та обертання", task3_polar_curve),
    }

    args = sys.argv[1:]
    save = '--save' in args
    chosen = [a for a in args if a in tasks] or list(tasks)

    print("=" * 60)
    print("  ЛАБОРАТОРНА РОБОТА № 4. Анімація")
    print("  Виконав: Дацишин Володимир, група ІПЗ-23, Варіант: 8")
    print("=" * 60)

    for key in chosen:
        title, func = tasks[key]
        print(f"\n[Завдання {key}] {title}")
        func(save=save)

    print("\nРоботу завершено.")


if __name__ == "__main__":
    main()
