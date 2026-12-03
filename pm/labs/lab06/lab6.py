"""
Лабораторна робота № 6. Символьний розв'язок диференціальних рівнянь.
Варіант 8.

Завдання:
  1. №3.3.8 (Денисюк, Репета, ч.2, с.258) - загальний розв'язок ЛНДР
     y'' - 3y' + 2y = 2x*e^x.
  2. №3.4.8 (там само, с.258) - задача Коші y'' - 2y' + 2y = 3x - 2,
     y(0) = -2, y'(0) = 2: загальний розв'язок, частковий, графік.
  3. №4.1.8 (там само, с.270) - система x' = 2x + y + t - 2, y' = 3x + 4y + 3.
  4. №1.2.8 (Репета, ч.3, с.137) - подвійний інтеграл від (x^2 + 4y)
     по області, обмеженій лініями x = 2, y = 2x, 2y = x.
  5. №1.3.8 (Репета, ч.3, с.140) - площа області
     x^2 + y^2 + 10x <= 0, sqrt(3)*y <= x, y >= x
     у полярній та декартовій системах координат.

Усі розв'язки символьні (SymPy), графіки - matplotlib.

Запуск:  python lab6.py
Графіки зберігаються в теку plots/.
"""

from pathlib import Path

import matplotlib

matplotlib.use("Agg")  # малюємо у файли, вікна не відкриваємо
import matplotlib.pyplot as plt
import numpy as np
import sympy as sp

# Символи, які використовуються в усій роботі
x, y, t, th = sp.symbols("x y t theta", real=True)
C1, C2 = sp.symbols("C1 C2")

PLOTS = Path(__file__).parent / "plots1"


def save(fig, filename):
    """
    Зберегти matplotlib-фігуру у теку plots/ поруч із цим файлом.
    """
    PLOTS.mkdir(exist_ok=True)
    fig.savefig(PLOTS / filename, dpi=120, bbox_inches="tight")
    plt.close(fig)
    print(f"   графік -> plots/{filename}")


def show(label, expr):
    """
    Надрукувати символьний вираз у звичному математичному записі.
    """
    print(f"   {label} = {sp.simplify(expr)}")


def task_3_3():
    """3.3.8. y'' - 3y' + 2y = 2x*e^x.

    Характеристичне рівняння k^2 - 3k + 2 = 0 має корені k = 1 і k = 2.
    Права частина 2x*e^x має показник 1, що збігається з коренем k = 1,
    тому частковий розв'язок шукається у вигляді x*(Ax + B)*e^x (резонанс).
    """
    print("\n3.3.8. y'' - 3y' + 2y = 2x·e^x")

    f = sp.Function("y")
    eq = sp.Eq(f(x).diff(x, 2) - 3 * f(x).diff(x) + 2 * f(x), 2 * x * sp.exp(x))

    k = sp.symbols("k")
    roots = sp.solve(sp.Eq(k**2 - 3 * k + 2, 0), k)
    print(f"   корені характеристичного рівняння: k = {roots}")

    general = sp.dsolve(eq, f(x))
    show("y(x)", general.rhs)

    particular = general.rhs.subs({C1: 0, C2: 0})
    show("y_частк", particular)

    check = sp.simplify(eq.lhs.subs(f(x), general.rhs).doit() - eq.rhs)
    print(f"   перевірка підстановкою: {check}")
    return general


def task_3_4():
    """3.4.8. y'' - 2y' + 2y = 3x - 2,  y(0) = -2,  y'(0) = 2.

    Корені k = 1 +- i - комплексні, тому однорідний розв'язок
    має вигляд e^x*(C1*cos x + C2*sin x). Права частина - многочлен
    першого степеня, резонансу немає: y_частк = ax + b.
    """
    print("\n3.4.8. y'' - 2y' + 2y = 3x - 2,  y(0) = -2, y'(0) = 2")

    f = sp.Function("y")
    eq = sp.Eq(f(x).diff(x, 2) - 2 * f(x).diff(x) + 2 * f(x), 3 * x - 2)

    general = sp.dsolve(eq, f(x))
    show("а) загальний  y(x)", general.rhs)

    cauchy = sp.dsolve(eq, f(x), ics={f(0): -2, f(x).diff(x).subs(x, 0): 2})
    solution = sp.simplify(cauchy.rhs)
    show("б) частковий  y(x)", solution)

    consts = sp.solve(
        [
            sp.Eq(general.rhs.subs(x, 0), -2),
            sp.Eq(general.rhs.diff(x).subs(x, 0), 2),
        ],
        [C1, C2],
    )
    print(f"   сталі з початкових умов: {consts}")
    print(f"   перевірка умов: y(0) = {solution.subs(x, 0)}, "
          f"y'(0) = {sp.simplify(solution.diff(x).subs(x, 0))}")

    xx = np.linspace(-3, 3, 600)
    yy = sp.lambdify(x, solution, "numpy")(xx)

    fig, ax = plt.subplots(figsize=(8, 5))
    ax.plot(xx, yy, color="tab:blue", linewidth=2, label="y(x) - частковий розв'язок")
    ax.plot(0, -2, "o", color="tab:red", label="початкова умова y(0) = -2")

    ax.plot(xx, -2 + 2 * xx, "--", color="tab:orange", linewidth=1, label="дотична y'(0) = 2")
    ax.set_xlabel("x")
    ax.set_ylabel("y")
    ax.set_ylim(-20, 20)
    ax.set_title("3.4.8  частковий розв'язок задачі Коші")
    ax.axhline(0, color="black", linewidth=0.8)
    ax.axvline(0, color="black", linewidth=0.8)
    ax.legend()
    ax.grid(True, alpha=0.3)
    save(fig, "task_3_4.png")
    return solution


def task_4_1():
    """4.1.8. x' = 2x + y + t - 2,  y' = 3x + 4y + 3.

    Матриця системи [[2, 1], [3, 4]] має власні числа 1 і 5,
    тому однорідна частина - комбінація e^t і e^(5t).
    Права частина лінійна за t, отже частковий розв'язок теж лінійний.
    """
    print("\n4.1.8. x' = 2x + y + t - 2,  y' = 3x + 4y + 3")

    X, Y = sp.Function("x"), sp.Function("y")
    eqs = [
        sp.Eq(X(t).diff(t), 2 * X(t) + Y(t) + t - 2),
        sp.Eq(Y(t).diff(t), 3 * X(t) + 4 * Y(t) + 3),
    ]

    A = sp.Matrix([[2, 1], [3, 4]])
    print(f"   власні числа матриці системи: {list(A.eigenvals())}")

    solution = sp.dsolve(eqs)
    for eq in solution:
        show(str(eq.lhs), eq.rhs)

    subs = {X(t): solution[0].rhs, Y(t): solution[1].rhs}
    for i, eq in enumerate(eqs, 1):
        residual = sp.simplify((eq.lhs - eq.rhs).subs(subs).doit())
        print(f"   перевірка рівняння {i}: {residual}")
    return solution


def task_1_2():
    """1.2.8. Подвійний інтеграл від (x^2 + 4y) по області D,
    обмеженій лініями x = 2, y = 2x, 2y = x.

    Межі інтегрування не задаються вручну: вершини області знаходяться
    як точки попарного перетину заданих ліній, крайні абсциси вершин
    дають межі зовнішнього інтеграла, а те, яка з кривих y = y(x) є
    нижньою, а яка верхньою, визначається порівнянням їхніх значень
    у внутрішній точці цього проміжку.
    """
    print("\n1.2.8. ∬(x² + 4y)dxdy,  D: x = 2, y = 2x, 2y = x")

    borders = [x - 2, y - 2 * x, 2 * y - x]

    vertices = []
    for i in range(len(borders)):
        for j in range(i + 1, len(borders)):
            for sol in sp.solve([borders[i], borders[j]], [x, y], dict=True):
                point = (sp.nsimplify(sol[x]), sp.nsimplify(sol[y]))
                if point not in vertices:
                    vertices.append(point)
    print(f"   вершини області: {vertices}")

    x1, x2 = min(vx for vx, _ in vertices), max(vx for vx, _ in vertices)

    curves = []
    for border in borders:
        for root in sp.solve(border, y):
            if root not in curves:
                curves.append(root)

    x_mid = sp.Rational(x1 + x2, 2)
    lower, upper = sorted(curves, key=lambda c: c.subs(x, x_mid))
    print(f"   межі інтегрування: {x1} <= x <= {x2},  {lower} <= y <= {upper}")

    inner = sp.integrate(x**2 + 4 * y, (y, lower, upper))
    show("внутрішній інтеграл по y", inner)

    value = sp.integrate(inner, (x, x1, x2))
    print(f"   I = {value} = {float(value)}")

    xx = np.linspace(float(x1), float(x2), 200)
    upper_num = sp.lambdify(x, upper, "numpy")(xx)
    lower_num = sp.lambdify(x, lower, "numpy")(xx)

    fig, ax = plt.subplots(figsize=(7, 6))
    ax.plot(xx, upper_num, color="tab:blue", linewidth=2, label=f"y = {upper}")
    ax.plot(xx, lower_num, color="tab:red", linewidth=2, label=f"y = {lower}")
    ax.axvline(float(x2), color="tab:purple", linewidth=2, label=f"x = {x2}")
    ax.fill_between(xx, lower_num, upper_num, color="tab:green", alpha=0.35,
                    label="область D")

    for px, py in vertices:
        ax.plot(float(px), float(py), "o", color="black")
        ax.annotate(f"({px}; {py})", (float(px), float(py)),
                    textcoords="offset points", xytext=(8, 6))

    ax.set_xlabel("x")
    ax.set_ylabel("y")
    ax.set_title(f"1.2.8  область D,  I = {value}")
    ax.axhline(0, color="black", linewidth=0.8)
    ax.axvline(0, color="black", linewidth=0.8)
    ax.legend(loc="upper left")
    ax.grid(True, alpha=0.3)
    save(fig, "task_1_2.png")
    return value


def task_1_3():
    """1.3.8. Площа області D: x^2 + y^2 + 10x <= 0, sqrt(3)*y <= x, y >= x.

    Перша нерівність - круг (x + 5)^2 + y^2 <= 25 з центром (-5; 0),
    у полярних координатах його межа має рівняння rho = -10*cos(theta).
    Нерівність sqrt(3)*y <= x дає theta <= pi/6 (mod 2pi),
    нерівність y >= x дає theta >= pi/4. Разом із кругом (theta в [pi/2; 3pi/2])
    лишається вузький сектор theta від 7pi/6 до 5pi/4.
    """
    print("\n1.3.8. x² + y² + 10x ≤ 0,  √3·y ≤ x,  y ≥ x")

    rho = -10 * sp.cos(th)
    th1, th2 = 7 * sp.pi / 6, 5 * sp.pi / 4
    print(f"   сектор: θ ∈ [{th1}; {th2}],  ρ ≤ {rho}")

    s_polar = sp.simplify(sp.integrate(rho**2 / 2, (th, th1, th2)))
    print(f"   S(полярна)   = {s_polar} = {float(s_polar)}")

    ray_1 = x / sp.sqrt(3)
    ray_2 = x

    u = sp.symbols("u", real=True)
    arc_area = sp.integrate(sp.sqrt(25 - u**2), (u, -sp.Rational(5, 2), 0))

    s_cart = sp.simplify(
        sp.integrate(ray_1, (x, -sp.Rational(15, 2), -5))
        + arc_area
        + sp.integrate(ray_1 - ray_2, (x, -5, 0))
    )
    print(f"   S(декартова) = {s_cart} = {float(s_cart)}")
    print(f"   різниця відповідей: {sp.simplify(s_polar - s_cart)}")

    tt = np.linspace(float(th1), float(th2), 200)
    rr = sp.lambdify(th, rho, "numpy")(tt)

    bx = np.append(0, rr * np.cos(tt))
    by = np.append(0, rr * np.sin(tt))

    fig = plt.figure(figsize=(13, 6.5))
    fig.suptitle(
        r"1.3.8  область $D$,  $S = \frac{25\pi}{12} + \frac{25(2-\sqrt{3})}{4}"
        rf" \approx {float(s_polar):.4f}$",
        fontsize=14,
        y=0.99,
    )

    ax1 = fig.add_subplot(121)
    full = np.linspace(0, 2 * np.pi, 400)
    ax1.plot(-5 + 5 * np.cos(full), 5 * np.sin(full), color="tab:blue",
             linewidth=2, label="x² + y² + 10x = 0")
    xs = np.linspace(-9, 2, 100)
    ax1.plot(xs, xs / np.sqrt(3), color="tab:red", linewidth=2, label="√3·y = x")
    ax1.plot(xs, xs, color="tab:purple", linewidth=2, label="y = x")
    ax1.fill(bx, by, color="tab:green", alpha=0.45, label="область D")
    ax1.set_xlabel("x")
    ax1.set_ylabel("y")
    ax1.set_title("декартова система")
    ax1.set_aspect("equal")
    ax1.set_xlim(-11, 2)
    ax1.set_ylim(-7, 6)
    ax1.axhline(0, color="black", linewidth=0.8)
    ax1.axvline(0, color="black", linewidth=0.8)
    ax1.legend(loc="upper left", fontsize=9)
    ax1.grid(True, alpha=0.3)

    ax2 = fig.add_subplot(122, projection="polar")
    circle = np.linspace(np.pi / 2, 3 * np.pi / 2, 400)
    ax2.plot(circle, -10 * np.cos(circle), color="tab:blue",
             linewidth=2, label="ρ = -10cos θ")
    radii = np.linspace(0, 10, 2)
    ax2.plot(np.full(2, float(th1)), radii, color="tab:red", linewidth=2, label="θ = 7π/6")
    ax2.plot(np.full(2, float(th2)), radii, color="tab:purple", linewidth=2, label="θ = 5π/4")
    ax2.fill(np.append(tt, float(th1)), np.append(rr, 0),
             color="tab:green", alpha=0.45, label="область D")
    ax2.set_title("полярна система", va="bottom", pad=28)
    ax2.set_rlim(0, 10)
    ax2.legend(loc="upper right", bbox_to_anchor=(1.25, 1.1), fontsize=9)
    ax2.grid(True, alpha=0.4)

    save(fig, "task_1_3.png")
    return s_polar, s_cart


def main():
    print("Лабораторна робота № 6. Варіант 8")
    print("=" * 60)
    print("\nI. ДИФЕРЕНЦІАЛЬНІ РІВНЯННЯ")
    task_3_3()
    task_3_4()
    task_4_1()

    print("\n" + "=" * 60)
    print("\nII. ПОДВІЙНІ ІНТЕГРАЛИ")
    task_1_2()
    task_1_3()

    print("\n" + "=" * 60)
    print("Готово. Усі графіки у теці plots/")


if __name__ == "__main__":
    main()
