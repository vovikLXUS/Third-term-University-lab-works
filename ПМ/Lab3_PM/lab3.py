import os
import numpy as np
import matplotlib.pyplot as plt
from matplotlib import cm
from mpl_toolkits.mplot3d import Axes3D  # noqa: F401 — реєструє 3D-проєкцію
from mpl_toolkits.mplot3d.art3d import Poly3DCollection, Line3DCollection
from matplotlib.patches import FancyArrowPatch
from mpl_toolkits.mplot3d.proj3d import proj_transform


IMAGES_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "images_lw3")
os.makedirs(IMAGES_DIR, exist_ok=True)


class Arrow3D(FancyArrowPatch):
    """Стрілка у 3D-просторі з коректним перепроєктуванням при обертанні камери."""

    def __init__(self, xs, ys, zs, *args, **kwargs):
        super().__init__((0, 0), (0, 0), *args, **kwargs)
        self._xyz = (xs, ys, zs)

    def do_3d_projection(self, renderer=None):
        xs3d, ys3d, zs3d = self._xyz
        xs, ys, _ = proj_transform(xs3d, ys3d, zs3d, self.axes.M)
        self.set_positions((xs[0], ys[0]), (xs[1], ys[1]))
        return float(np.min(zs3d))


def _add_arrow3d(ax, start, end, color='#1f3a93', lw=2.0, mutation_scale=18, arrowstyle='-|>'):
    xs = [start[0], end[0]]
    ys = [start[1], end[1]]
    zs = [start[2], end[2]]
    arrow = Arrow3D(xs, ys, zs, mutation_scale=mutation_scale, lw=lw, arrowstyle=arrowstyle, color=color)
    ax.add_artist(arrow)
    return arrow


def task1_primitives_3d(save=True, show=False):
    """
    Побудова у єдиному 3D-просторі шести різнокольорових фігур:
    півсфери, тривимірної стрілки, піраміди, еліпсоїда,
    паралелепіпеда та конуса.
    """
    fig = plt.figure(figsize=(13, 10))
    ax = fig.add_subplot(111, projection='3d')

    # 1) ПІВСФЕРА
    u = np.linspace(0, 2 * np.pi, 60)
    v = np.linspace(0, np.pi / 2, 30)
    U, V = np.meshgrid(u, v)
    r_h = 1.4
    hx = -5 + r_h * np.cos(U) * np.sin(V)
    hy =  4 + r_h * np.sin(U) * np.sin(V)
    hz =  0 + r_h * np.cos(V)
    ax.plot_surface(hx, hy, hz, color='#e74c3c', alpha=0.75, edgecolor='#922b21', linewidth=0.2)
    ax.text(-5, 4, r_h + 0.3, "Півсфера", color='#922b21', fontsize=10, fontweight='bold', ha='center')

    # 2) ТРИВИМІРНА СТРІЛКА
    _add_arrow3d(ax, start=(0, 0, 0), end=(3.2, 3.2, 3.2),
                 color='#1abc9c', lw=3.0, mutation_scale=25)
    ax.text(3.4, 3.4, 3.5, "Стрілка 3D", color='#117a65', fontsize=10, fontweight='bold')

    # 3) ПІРАМІДА
    base = np.array([[2, -4, 0], [4, -4, 0], [4, -2, 0], [2, -2, 0]])
    apex = np.array([3, -3, 2.5])
    pyramid_faces = [
        [base[0], base[1], base[2], base[3]],              # основа
        [base[0], base[1], apex],                           # бічна 1
        [base[1], base[2], apex],                           # бічна 2
        [base[2], base[3], apex],                           # бічна 3
        [base[3], base[0], apex],                           # бічна 4
    ]
    pyr = Poly3DCollection(pyramid_faces, facecolors='#f39c12', edgecolors='#7d6608',
                           linewidths=1.1, alpha=0.85)
    ax.add_collection3d(pyr)
    ax.text(3, -3, 2.9, "Піраміда", color='#7d6608', fontsize=10, fontweight='bold', ha='center')

    # 4) ЕЛІПСОЇД
    u2 = np.linspace(0, 2 * np.pi, 60)
    v2 = np.linspace(0, np.pi, 30)
    U2, V2 = np.meshgrid(u2, v2)
    a_e, b_e, c_e = 1.8, 1.0, 0.7
    ex =  5 + a_e * np.cos(U2) * np.sin(V2)
    ey =  4 + b_e * np.sin(U2) * np.sin(V2)
    ez =  0 + c_e * np.cos(V2)
    ax.plot_surface(ex, ey, ez, color='#9b59b6', alpha=0.75, edgecolor='#5b2c6f', linewidth=0.2)
    ax.text(5, 4, c_e + 0.3, "Еліпсоїд", color='#5b2c6f', fontsize=10, fontweight='bold', ha='center')

    # 5) ПАРАЛЕЛЕПІПЕД (6 граней)
    px0, py0, pz0 = -5, -4, 0
    dx, dy, dz = 2.0, 1.5, 1.8
    cx = px0 + dx; cy = py0 + dy; cz = pz0 + dz
    v = np.array([
        [px0, py0, pz0], [cx, py0, pz0], [cx, cy, pz0], [px0, cy, pz0],
        [px0, py0, cz],  [cx, py0, cz],  [cx, cy, cz],  [px0, cy, cz],
    ])
    para_faces = [
        [v[0], v[1], v[2], v[3]],  # низ
        [v[4], v[5], v[6], v[7]],  # верх
        [v[0], v[1], v[5], v[4]],
        [v[2], v[3], v[7], v[6]],
        [v[1], v[2], v[6], v[5]],
        [v[0], v[3], v[7], v[4]],
    ]
    para = Poly3DCollection(para_faces, facecolors='#3498db', edgecolors='#1b4f72',
                            linewidths=1.1, alpha=0.80)
    ax.add_collection3d(para)
    ax.text(px0 + dx / 2, py0 + dy / 2, cz + 0.3,
            "Паралелепіпед", color='#1b4f72', fontsize=10, fontweight='bold', ha='center')

    # 6) КОНУС
    th = np.linspace(0, 2 * np.pi, 60)
    h_axis = np.linspace(0, 2.5, 30)
    TH, H = np.meshgrid(th, h_axis)
    R0 = 1.1
    r_h2 = R0 * (1 - H / 2.5)
    cxc =  0 + r_h2 * np.cos(TH)
    cyc = -4 + r_h2 * np.sin(TH)
    czc =  0 + H
    ax.plot_surface(cxc, cyc, czc, color='#2ecc71', alpha=0.80, edgecolor='#196f3d', linewidth=0.2)
    ax.text(0, -4, 2.8, "Конус", color='#196f3d', fontsize=10, fontweight='bold', ha='center')

    ax.set_title("Завдання 1. Шість різнокольорових 3D-примітивів (Варіант 8)",
                 fontsize=13, fontweight='bold', pad=18)
    ax.set_xlabel("Вісь X", fontsize=11, labelpad=8)
    ax.set_ylabel("Вісь Y", fontsize=11, labelpad=8)
    ax.set_zlabel("Вісь Z", fontsize=11, labelpad=8)
    ax.set_xlim(-7, 7)
    ax.set_ylim(-5, 6)
    ax.set_zlim(0, 4)
    ax.view_init(elev=22, azim=-55)

    plt.tight_layout()
    if save:
        plt.savefig(os.path.join(IMAGES_DIR, "task1_primitives_3d.png"), dpi=200, bbox_inches='tight')
    if show:
        plt.show()
    else:
        plt.close(fig)


def task2_prism_with_arrows(save=True, show=False):
    """
    У 3D-просторі побудовано кольорову призму (правильна шестикутна призма).
    Ребра виконані тривимірними стрілочками, усередині фігури — текст.
    """
    fig = plt.figure(figsize=(11, 10))
    ax = fig.add_subplot(111, projection='3d')

    N = 6
    R = 2.0
    H = 3.0
    z_bot, z_top = 0.0, H

    # Координати вершин верхньої та нижньої основ
    angles = np.linspace(0, 2 * np.pi, N, endpoint=False) + (np.pi / N)
    bx = R * np.cos(angles)
    by = R * np.sin(angles)
    bottom = np.column_stack([bx, by, np.full(N, z_bot)])
    top    = np.column_stack([bx, by, np.full(N, z_top)])

    # Бічні грані (прямокутники) + основи — заповнюємо кольором
    faces = []
    for i in range(N):
        j = (i + 1) % N
        faces.append([bottom[i], bottom[j], top[j], top[i]])
    faces.append(list(bottom))
    faces.append(list(top))

    # Різнокольорове заповнення бічних граней + сірі основи
    side_colors = cm.plasma(np.linspace(0.05, 0.95, N))
    face_colors = list(side_colors) + ['#d5dbdb', '#d5dbdb']

    body = Poly3DCollection(faces, facecolors=face_colors,
                            edgecolors='none', alpha=0.72)
    ax.add_collection3d(body)

    def edge_arrow(a, b, color='#1a237e', lw=2.2):
        _add_arrow3d(ax, start=a, end=b, color=color, lw=lw, mutation_scale=15)

    for i in range(N):
        j = (i + 1) % N
        edge_arrow(bottom[i], bottom[j], color='#0b5345', lw=2.0)
        edge_arrow(top[i],    top[j],    color='#0b5345', lw=2.0)
        edge_arrow(bottom[i], top[i],    color='#6c3483', lw=2.4)

    # Підписи вершин
    for i, (p_b, p_t) in enumerate(zip(bottom, top)):
        ax.text(p_b[0] * 1.12, p_b[1] * 1.12, p_b[2] - 0.25,
                f"$B_{i+1}$", color='#0b5345', fontsize=9, fontweight='bold', ha='center')
        ax.text(p_t[0] * 1.12, p_t[1] * 1.12, p_t[2] + 0.20,
                f"$T_{i+1}$", color='#6c3483', fontsize=9, fontweight='bold', ha='center')

    # ТЕКСТ УСЕРЕДИНІ ФІГУРИ (у геометричному центрі)
    ax.text(0, 0, H / 2,
            "Призма\nN = 6\nR = 2.0,  H = 3.0\nВаріант 8",
            color='#1b1464', fontsize=11, fontweight='bold',
            ha='center', va='center',
            bbox=dict(boxstyle='round,pad=0.6', facecolor='white',
                      edgecolor='#1b1464', alpha=0.92))

    ax.set_title("Завдання 2. Шестикутна призма з ребрами-стрілочками та текстом",
                 fontsize=13, fontweight='bold', pad=18)
    ax.set_xlabel("Вісь X", fontsize=11, labelpad=8)
    ax.set_ylabel("Вісь Y", fontsize=11, labelpad=8)
    ax.set_zlabel("Вісь Z", fontsize=11, labelpad=8)
    ax.set_xlim(-2.6, 2.6)
    ax.set_ylim(-2.6, 2.6)
    ax.set_zlim(0, 3.4)
    ax.view_init(elev=18, azim=-55)

    plt.tight_layout()
    if save:
        plt.savefig(os.path.join(IMAGES_DIR, "task2_prism_arrows.png"), dpi=200, bbox_inches='tight')
    if show:
        plt.show()
    else:
        plt.close(fig)


def task3_album_surface(save=True, show=False):
    """
    Поверхня варіанта 8: z = sin( r ) / r, де r = sqrt(x^2 + y^2).
    У точці r = 0 функція доозначається: lim_{r->0} sin(r)/r = 1.
    """
    x = np.linspace(-10, 10, 220)
    y = np.linspace(-10, 10, 220)
    X, Y = np.meshgrid(x, y)
    R = np.sqrt(X ** 2 + Y ** 2)
    # Безпечне обчислення (sinc-подібна функція), доозначення R=0 -> 1
    with np.errstate(invalid='ignore', divide='ignore'):
        Z = np.where(R == 0, 1.0, np.sin(R) / R)

    fig = plt.figure(figsize=(12, 9))
    ax = fig.add_subplot(111, projection='3d')
    surf = ax.plot_surface(X, Y, Z, cmap=cm.coolwarm, linewidth=0, antialiased=True,
                           rstride=2, cstride=2)
    fig.colorbar(surf, ax=ax, shrink=0.6, aspect=15, pad=0.08, label='Значення z')

    # Осі координат
    _add_arrow3d(ax, (-11, 0, 0),  (11, 0, 0),   color='#2c3e50', lw=1.8, mutation_scale=16)
    _add_arrow3d(ax, (0, -11, 0),  (0, 11, 0),   color='#2c3e50', lw=1.8, mutation_scale=16)
    _add_arrow3d(ax, (0, 0, -0.3), (0, 0, 1.3),  color='#2c3e50', lw=1.8, mutation_scale=16)
    ax.text(11.8,0,0,'X', fontsize=12, fontweight='bold', color='#2c3e50', ha='center')
    ax.text(0,11.8,0,'Y', fontsize=12, fontweight='bold', color='#2c3e50', ha='center')
    ax.text(0,0,1.45,'Z', fontsize=12, fontweight='bold', color='#2c3e50', ha='center')

    ax.set_title(r"Завдання 3. Поверхня «сомбреро»: $z = \dfrac{\sin\sqrt{x^2 + y^2}}{\sqrt{x^2 + y^2}}$",
                 fontsize=13, fontweight='bold', pad=18)
    ax.set_xlabel("Вісь X", fontsize=11, labelpad=8)
    ax.set_ylabel("Вісь Y", fontsize=11, labelpad=8)
    ax.set_zlabel("Вісь Z", fontsize=11, labelpad=8)
    ax.view_init(elev=35, azim=-55)

    plt.tight_layout()
    if save:
        plt.savefig(os.path.join(IMAGES_DIR, "task3_album_surface.png"), dpi=200, bbox_inches='tight')
    if show:
        plt.show()
    else:
        plt.close(fig)


def task4_colored_surface(save=True, show=False):
    """
    Кольорова поверхня: z = x * y * exp(-(x^2 + y^2)).
    Має 4 локальні екстремуми, симетричні відносно діагоналей.
    """
    x = np.linspace(-2.5, 2.5, 160)
    y = np.linspace(-2.5, 2.5, 160)
    X, Y = np.meshgrid(x, y)
    Z = X * Y * np.exp(-(X ** 2 + Y ** 2))

    fig = plt.figure(figsize=(12, 9))
    ax = fig.add_subplot(111, projection='3d')
    surf = ax.plot_surface(X, Y, Z, cmap=cm.plasma, linewidth=0, antialiased=True,
                           edgecolor='k', rstride=2, cstride=2)
    fig.colorbar(surf, ax=ax, shrink=0.6, aspect=15, pad=0.08, label='Значення z')

    ax.set_title(r"Завдання 4. Кольорова поверхня: $z = x\,y\,e^{-(x^2 + y^2)}$",
                 fontsize=13, fontweight='bold', pad=18)
    ax.set_xlabel("Вісь X", fontsize=11, labelpad=8)
    ax.set_ylabel("Вісь Y", fontsize=11, labelpad=8)
    ax.set_zlabel("Вісь Z", fontsize=11, labelpad=8)
    ax.view_init(elev=28, azim=-60)

    plt.tight_layout()
    if save:
        plt.savefig(os.path.join(IMAGES_DIR, "task4_colored_surface.png"), dpi=200, bbox_inches='tight')
    if show:
        plt.show()
    else:
        plt.close(fig)


def task5_bar3d(save=True, show=False):
    """
    Побудова трьох 3D-стовпчастих діаграм (по 12 стовпчиків):
      1) у площині x = 0  (жовтогарячі);
      2) у площині x = 2  (бірюзові);
      3) з основами, що змінюються від y = 0.05 до 1 (пурпурові).
    """
    n = 8 + 4  # 12 стовпчиків
    np.random.seed(8)

    y_pos = np.arange(1, n + 1, dtype=float)
    dx_width = 0.6
    dy_depth = 0.6

    heights1 = np.random.uniform(1.0, 5.0, size=n)
    heights2 = np.random.uniform(1.0, 5.0, size=n)
    heights3 = np.random.uniform(1.0, 5.0, size=n)

    fig = plt.figure(figsize=(13, 10))
    ax = fig.add_subplot(111, projection='3d')

    # Діаграма 1: x = 0
    xs1 = np.full(n, 0.0)
    ax.bar3d(xs1, y_pos, np.zeros(n), dx_width, dy_depth, heights1,
             color='#f39c12', alpha=0.85, edgecolor='#7d6608', shade=True,
             label='Діаграма 1 (x = 0)')

    # Діаграма 2: x = 2
    xs2 = np.full(n, 2.0)
    ax.bar3d(xs2, y_pos, np.zeros(n), dx_width, dy_depth, heights2,
             color='#1abc9c', alpha=0.85, edgecolor='#117a65', shade=True,
             label='Діаграма 2 (x = 2)')

    # Діаграма 3: основи стовпчиків лінійно пробігають y з [0.05 .. 1]
    xs3 = np.full(n, 4.0)
    y3  = np.linspace(0.05, 1.0, n)   # змінні основи
    ax.bar3d(xs3, y3, np.zeros(n), dx_width, dy_depth * 0.6, heights3,
             color='#9b59b6', alpha=0.85, edgecolor='#5b2c6f', shade=True,
             label='Діаграма 3 (y ∈ [0.05, 1])')

    ax.set_title("Завдання 5. Три 3D-діаграми по 12 стовпчиків (Варіант 8)",
                 fontsize=13, fontweight='bold', pad=18)
    ax.set_xlabel("Вісь X (площина діаграми)", fontsize=11, labelpad=8)
    ax.set_ylabel("Вісь Y (номер стовпчика)", fontsize=11, labelpad=8)
    ax.set_zlabel("Висота Z", fontsize=11, labelpad=8)

    # Легенда — через проксі-патчі (bar3d не повертає handle)
    import matplotlib.patches as mp
    proxies = [
        mp.Patch(color='#f39c12', label='Діаграма 1 (x = 0)'),
        mp.Patch(color='#1abc9c', label='Діаграма 2 (x = 2)'),
        mp.Patch(color='#9b59b6', label='Діаграма 3 (y ∈ [0.05; 1])'),
    ]
    ax.legend(handles=proxies, loc='upper left', bbox_to_anchor=(0.02, 0.95), frameon=True)
    ax.view_init(elev=28, azim=-60)

    plt.tight_layout()
    if save:
        plt.savefig(os.path.join(IMAGES_DIR, "task5_bar3d.png"), dpi=200, bbox_inches='tight')
    if show:
        plt.show()
    else:
        plt.close(fig)


def task6_custom_surface(save=True, show=False):
    """
    Нестандартна поверхня: тороїдальний вузол (3, 2) із заливкою «трубкою».
    """
    p, q = 3, 2            # параметри вузла (p, q)
    R = 2.0                # більший радіус
    r_tube = 0.45          # радіус трубки
    n_u = 300              # кількість точок уздовж вузла
    n_v = 24               # кількість точок навколо трубки

    u = np.linspace(0, 2 * np.pi, n_u)
    v = np.linspace(0, 2 * np.pi, n_v)
    U, V = np.meshgrid(u, v)

    # Крива вузла
    cx = (R + np.cos(q * U)) * np.cos(p * U)
    cy = (R + np.cos(q * U)) * np.sin(p * U)
    cz =  np.sin(q * U)

    # Нормалі (приблизно): дотична dC/du та її перпендикуляри
    dx = np.gradient(cx, axis=1)
    dy = np.gradient(cy, axis=1)
    dz = np.gradient(cz, axis=1)
    norm = np.sqrt(dx ** 2 + dy ** 2 + dz ** 2) + 1e-12
    tx, ty, tz = dx / norm, dy / norm, dz / norm

    # Побудова ортогональних векторів N та B (простий спосіб: перпендикуляр до T + «вгору»)
    helper = np.array([0.0, 0.0, 1.0])
    nx = ty * helper[2] - tz * helper[1]
    ny = tz * helper[0] - tx * helper[2]
    nz = tx * helper[1] - ty * helper[0]
    nn = np.sqrt(nx ** 2 + ny ** 2 + nz ** 2) + 1e-12
    nx, ny, nz = nx / nn, ny / nn, nz / nn

    bx = ty * nz - tz * ny
    by = tz * nx - tx * nz
    bz = tx * ny - ty * nx

    # Трубка навколо кривої
    X = cx + r_tube * (np.cos(V) * nx + np.sin(V) * bx)
    Y = cy + r_tube * (np.cos(V) * ny + np.sin(V) * by)
    Z = cz + r_tube * (np.cos(V) * nz + np.sin(V) * bz)

    # Заливка кольоровою картою уздовж параметра u
    colors = cm.turbo((U - U.min()) / (U.max() - U.min()))

    fig = plt.figure(figsize=(12, 10))
    ax = fig.add_subplot(111, projection='3d')
    ax.plot_surface(X, Y, Z, facecolors=colors, linewidth=0,
                    antialiased=True, shade=False)

    ax.set_title("Завдання 6. Нестандартна поверхня: торовий вузол (3, 2) з заливкою",
                 fontsize=13, fontweight='bold', pad=18)
    ax.set_xlabel("Вісь X", fontsize=11, labelpad=8)
    ax.set_ylabel("Вісь Y", fontsize=11, labelpad=8)
    ax.set_zlabel("Вісь Z", fontsize=11, labelpad=8)
    ax.set_box_aspect([1, 1, 0.6])
    ax.view_init(elev=35, azim=-45)

    plt.tight_layout()
    if save:
        plt.savefig(os.path.join(IMAGES_DIR, "task6_custom_surface.png"), dpi=200, bbox_inches='tight')
    if show:
        plt.show()
    else:
        plt.close(fig)


def task7_three_areas(save=True, show=False):
    """
    Три області в одному вікні, розташовані мозаїкою:
      - верхня ліва: каркас (wireframe) поверхні z = sin(r)/r;
      - верхня права: scatter 3D-точок цієї ж поверхні;
      - нижня (на всю ширину): полярний контурний графік, накладений
        на залитий контурний графік polar-функції r(φ) = p/(1 − e·sin φ)
        (крива з лабораторної № 2, варіант 8).
    """
    fig = plt.figure(figsize=(15, 11))

    # Розкладка «мозаїкою»: 2x2, але нижня область — на всю ширину
    gs = fig.add_gridspec(2, 2, height_ratios=[1.1, 1.0], hspace=0.25, wspace=0.18)
    ax1 = fig.add_subplot(gs[0, 0], projection='3d')
    ax2 = fig.add_subplot(gs[0, 1], projection='3d')
    ax3 = fig.add_subplot(gs[1, :])

    # КАРКАС поверхні z = sin(r) / r
    x = np.linspace(-10, 10, 110)
    y = np.linspace(-10, 10, 110)
    X, Y = np.meshgrid(x, y)
    R = np.sqrt(X ** 2 + Y ** 2)
    with np.errstate(invalid='ignore', divide='ignore'):
        Z = np.where(R == 0, 1.0, np.sin(R) / R)

    ax1.plot_wireframe(X, Y, Z, color='#2980b9', linewidth=0.5, rstride=4, cstride=4)
    ax1.set_title(r"Область 1. Каркас: $z=\dfrac{\sin\sqrt{x^2+y^2}}{\sqrt{x^2+y^2}}$",
                  fontsize=11, fontweight='bold', pad=12)
    ax1.set_xlabel("X"); ax1.set_ylabel("Y"); ax1.set_zlabel("Z")
    ax1.view_init(elev=30, azim=-55)

    # SCATTER тієї ж поверхні
    rng = np.random.default_rng(8)
    N = 1500
    xs = rng.uniform(-10, 10, N)
    ys = rng.uniform(-10, 10, N)
    rs = np.sqrt(xs ** 2 + ys ** 2)
    zs = np.where(rs == 0, 1.0, np.sin(rs) / rs)
    sc = ax2.scatter(xs, ys, zs, c=zs, cmap=cm.coolwarm, s=10, alpha=0.9)
    fig.colorbar(sc, ax=ax2, shrink=0.6, pad=0.1, label='z')
    ax2.set_title("Область 2. Розсіяний графік (1500 випадкових точок поверхні)",
                  fontsize=11, fontweight='bold', pad=12)
    ax2.set_xlabel("X"); ax2.set_ylabel("Y"); ax2.set_zlabel("Z")
    ax2.view_init(elev=30, azim=-55)

    # ПОЛЯРНИЙ контур на залитому контурі
    #   функція: r(φ) = (5/3) / (1 − (4/3) sin φ)
    #   для контурної карти F(φ, r) = r · (1 − (4/3) sin φ) − 5/3
    ax3.remove()
    ax3 = fig.add_subplot(gs[1, :], projection='polar')

    phi = np.linspace(0, 2 * np.pi, 361)
    rg  = np.linspace(0.01, 12, 220)
    PHI, RR = np.meshgrid(phi, rg)
    F = RR * (1 - (4.0 / 3.0) * np.sin(PHI)) - (5.0 / 3.0)

    # Залитий контур (base), прозорий
    filled = ax3.contourf(PHI, RR, F, levels=18, cmap=cm.viridis, alpha=0.85)
    fig.colorbar(filled, ax=ax3, shrink=0.6, pad=0.1, label='F(φ, r)')
    # Контурні лінії зверху
    ax3.contour(PHI, RR, F, levels=12, colors='k', linewidths=0.6, alpha=0.85)
    # Виділена нульова ізолінія — це сама крива ρ(φ)
    ax3.contour(PHI, RR, F, levels=[0], colors='#e74c3c', linewidths=2.5)

    ax3.set_title(r"Область 3. Полярний контур над залитим контуром: $\rho=\dfrac{5/3}{1 - \frac{4}{3}\sin\varphi}$",
                  fontsize=12, fontweight='bold', pad=18)
    ax3.set_rlim(0, 12)
    ax3.grid(True, linestyle=':', alpha=0.6)

    fig.suptitle("Завдання 7. Три області: каркас, розсіяний графік та полярний контурний графік (Варіант 8)",
                 fontsize=14, fontweight='bold', y=0.995)

    if save:
        plt.savefig(os.path.join(IMAGES_DIR, "task7_three_areas.png"), dpi=200, bbox_inches='tight')
    if show:
        plt.show()
    else:
        plt.close(fig)


def main():
    print("=" * 66)
    print("  ВИКОНАННЯ ЛАБОРАТОРНОЇ РОБОТИ № 3 З ПРИКЛАДНОЇ МАТЕМАТИКИ")
    print("  Виконав: Дацишин Володимир, група ІПЗ-23, Варіант: 8")
    print("=" * 66)

    print("\n--- Завдання 1: 3D-примітиви (6 фігур) ---")
    task1_primitives_3d(save=False, show=False)
    print("  [OK] Збережено: images_lw2/task1_primitives_3d.png")

    print("\n--- Завдання 2: Шестикутна призма зі стрілочок + текст ---")
    task2_prism_with_arrows(save=False, show=False)
    print("  [OK] Збережено: images_lw2/task2_prism_arrows.png")

    print("\n--- Завдання 3: Поверхня з альбому (sinc / сомбреро) ---")
    task3_album_surface(save=True, show=True)
    print("  [OK] Збережено: images_lw2/task3_album_surface.png")

    print("\n--- Завдання 4: Кольорова поверхня z = xy·exp(−(x²+y²)) ---")
    task4_colored_surface(save=False, show=False)
    print("  [OK] Збережено: images_lw2/task4_colored_surface.png")

    print("\n--- Завдання 5: Три просторові діаграми (12 стовпчиків) ---")
    task5_bar3d(save=False, show=False)
    print("  [OK] Збережено: images_lw2/task5_bar3d.png")

    print("\n--- Завдання 6: Нестандартна поверхня (торовий вузол) ---")
    task6_custom_surface(save=False, show=False)
    print("  [OK] Збережено: images_lw2/task6_custom_surface.png")

    print("\n--- Завдання 7: Три області (каркас + scatter + полярний контур) ---")
    task7_three_areas(save=False, show=False)
    print("  [OK] Збережено: images_lw2/task7_three_areas.png")

    print("\n" + "=" * 66)
    print("  ВСІ ЗАВДАННЯ ЛАБОРАТОРНОЇ РОБОТИ № 3 УСПІШНО ВИКОНАНО!")
    print(f"  Усі графіки збережено у папку: {IMAGES_DIR}")
    print("=" * 66)


if __name__ == "__main__":
    main()
