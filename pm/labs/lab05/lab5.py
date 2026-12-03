"""
Лабораторна робота № 5. Основні поняття математичного аналізу.
Варіант 8.

Розділи:
  I.   Застосування визначеного інтеграла (Репета, ч.2, с.194, №8.1-8.5).
  II.  Комплексні числа (Репета, ч.2, с.74, №1.3.8).
  III. Ряди (Репета, ч.3): №3.1.8 - ряд Фур'є, №1.1.8 - сума ряду.

Усі обчислення зроблені символьно засобами SymPy,
графіки будуються модулем sympy.plotting, заливка області -
через matplotlib-вісь готового графіка (plot.ax).

Запуск:  python lab5.py
Графіки зберігаються в теку plots/.
"""

from pathlib import Path

import matplotlib

matplotlib.use("Agg")  # малюємо у файли, вікна не відкриваємо
import matplotlib.pyplot as plt
import numpy as np
import sympy as sp

# Символи, які використовуються в усій роботі
x, y, t, phi = sp.symbols("x y t phi", real=True)
z = sp.symbols("z")  # комплексна змінна
n = sp.symbols("n", integer=True, positive=True)

PLOTS = Path(__file__).parent / "plots"


def axes(plot):
    """SymPy створює matplotlib-фігуру лише на вимогу.

    Після process_series() у графіка з'являються звичайні plot.fig і plot.ax,
    на яких уже можна домальовувати заливку області.
    """
    plot.process_series()
    return plot.ax


def save(plot, filename):
    """Зберегти графік SymPy у файл (plot.fig - звичайна matplotlib-фігура)."""
    PLOTS.mkdir(exist_ok=True)
    plot.fig.savefig(PLOTS / filename, dpi=120, bbox_inches="tight")
    plt.close(plot.fig)
    print(f"   графік -> plots/{filename}")


def save_fig(fig, filename):
    """Те саме, але для фігури, створеної напряму в matplotlib."""
    PLOTS.mkdir(exist_ok=True)
    fig.savefig(PLOTS / filename, dpi=120, bbox_inches="tight")
    plt.close(fig)
    print(f"   графік -> plots/{filename}")


# I. Застосування визначеного інтеграла
def task_8_1():
    """8.1.8. Площа фігури, обмеженої параболою x = y^2 - 2y - 2 і прямою y = -x.

    Інтегруємо по змінній y: пряма y = -x - це те саме, що x = -y.
    """
    print("\n8.1.8. x = y^2 - 2y - 2,  y = -x")

    parabola = y**2 - 2 * y - 2  # x як функція від y
    line = -y  # x як функція від y

    y1, y2 = sorted(sp.solve(sp.Eq(parabola, line), y))
    print(f"   точки перетину: y = {y1}, y = {y2}")

    area = sp.integrate(line - parabola, (y, y1, y2))
    print(f"   S = {area} = {float(area)}")

    p = sp.plot_parametric(
        (parabola, y, (y, y1 - 1, y2 + 1)),
        (line, y, (y, y1 - 1, y2 + 1)),
        show=False,
        xlabel="x",
        ylabel="y",
        title="8.1.8  x = y² - 2y - 2  та  y = -x",
    )
    p[0].line_color = "tab:blue"
    p[1].line_color = "tab:red"

    yy = np.linspace(float(y1), float(y2), 400)
    left = sp.lambdify(y, parabola, "numpy")(yy)
    right = sp.lambdify(y, line, "numpy")(yy)
    ax = axes(p)
    ax.fill_betweenx(yy, left, right, color="tab:green", alpha=0.35)
    ax.grid(True, alpha=0.3)
    save(p, "task_8_1.png")
    return area


def task_8_2():
    """8.2.8. Площа фігури, обмеженої кривою rho = 2 + cos(2*phi).

    Формула площі в полярних координатах: S = 1/2 * integral(rho^2 dphi).
    Крива замкнена і проходиться за phi від 0 до 2*pi.

    Графік будується у полярній системі координат (projection="polar"),
    тобто так само, як задана сама умова, - без переходу до декартових x, y.
    """
    print("\n8.2.8. rho = 2 + cos(2*phi)")

    rho = 2 + sp.cos(2 * phi)
    area = sp.Rational(1, 2) * sp.integrate(rho**2, (phi, 0, 2 * sp.pi))
    print(f"   S = {area} = {float(area)}")

    # --- графік у полярній системі координат ---
    # projection="polar" дає полярну вісь: перший аргумент plot - кут phi,
    # другий - радіус rho. Переходити до декартових координат не потрібно.
    pp = np.linspace(0, 2 * np.pi, 600)
    rr = sp.lambdify(phi, rho, "numpy")(pp)

    fig = plt.figure(figsize=(7, 7))
    ax = fig.add_subplot(111, projection="polar")
    ax.plot(pp, rr, color="tab:blue", linewidth=2, label="ρ = 2 + cos 2φ")
    ax.fill(pp, rr, color="tab:green", alpha=0.35)  # заливка сектора S = 1/2*int(rho^2)

    ax.set_rlim(0, 3.2)  # rho змінюється від 1 до 3
    ax.set_rticks([1, 2, 3])
    ax.set_rlabel_position(112.5)  # підписи радіуса - у "порожній" зоні кривої
    ax.set_title(f"8.2.8  ρ = 2 + cos 2φ,  S = 9π/2 ≈ {float(area):.4f}", va="bottom", pad=18)
    ax.grid(True, alpha=0.4)
    ax.legend(loc="lower right", bbox_to_anchor=(1.1, -0.05), fontsize=9)
    save_fig(fig, "task_8_2.png")
    return area


def task_8_3():
    """8.3.8. Площа фігури: x = 8*sqrt(2)*cos^3(t), y = sqrt(2)*sin^3(t), x <= 4.

    Пряма x = 4 відтинає від астроїди праву "шапочку".
    Площу рахуємо формулою Гріна  S = 1/2 * contour_integral(x dy - y dx)
    по замкненому контуру: дуга астроїди + хорда x = 4.
    """
    print("\n8.3.8. x = 8√2·cos³t, y = √2·sin³t,  x ≤ 4")

    a, b = 8 * sp.sqrt(2), sp.sqrt(2)
    X, Y = a * sp.cos(t) ** 3, b * sp.sin(t) ** 3

    t1, t2 = sorted(sp.solve(sp.Eq(X, 4), t))
    y_top, y_bot = Y.subs(t, t1), Y.subs(t, t2)
    print(f"   пряма x = 4 перетинає криву при t = {t1} і t = {t2} (y = ±{y_top})")

    # 1) дуга астроїди від t1 до t2 (та, що проходить через ліву частину)
    arc = sp.Rational(1, 2) * sp.integrate(
        sp.simplify(X * sp.diff(Y, t) - Y * sp.diff(X, t)), (t, t1, t2)
    )
    # 2) хорда x = 4 знизу вгору: dx = 0, тому лишається 1/2 * integral(x dy)
    chord = sp.Rational(1, 2) * 4 * (y_top - y_bot)

    area = sp.simplify(arc + chord)
    full = sp.Rational(3, 8) * sp.pi * a * b  # уся астроїда, для перевірки
    print(f"   S = {area} = {float(area)}   (уся астроїда: {sp.simplify(full)})")

    # --- графік ---
    p = sp.plot_parametric(
        (X, Y, (t, 0, 2 * sp.pi)),
        show=False,
        xlabel="x",
        ylabel="y",
        title="8.3.8  астроїда, частина x ≤ 4",
        line_color="tab:blue",
        label="астроїда",
    )

    tt = np.linspace(float(t1), float(t2), 600)
    xs = float(a) * np.cos(tt) ** 3
    ys = float(b) * np.sin(tt) ** 3
    # замикаємо контур хордою x = 4
    ax = axes(p)
    ax.fill(np.append(xs, 4), np.append(ys, float(y_top)), color="tab:green", alpha=0.35)
    ax.axvline(4, color="tab:red", linestyle="--", label="x = 4")
    ax.legend()
    ax.grid(True, alpha=0.3)
    save(p, "task_8_3.png")
    return area


def task_8_4():
    """8.4.8. Довжина лінії y = (e^(2x) + e^(-2x))/2 = ch(2x) на [0; 2].

    L = integral(sqrt(1 + y'^2) dx).
    Тут підінтегральна функція sqrt(1 + 4*sh^2(2x)) не має елементарної
    первісної, тому значення знаходимо чисельно.
    """
    print("\n8.4.8. y = (e^{2x} + e^{-2x})/2,  x ∈ [0; 2]")

    f = (sp.exp(2 * x) + sp.exp(-2 * x)) / 2
    integrand = sp.sqrt(1 + sp.diff(f, x) ** 2)
    print(f"   підінтегральна функція: {sp.simplify(integrand)}")

    length = sp.Integral(integrand, (x, 0, 2))
    value = sp.N(length, 10)
    print(f"   L = {value}")

    # --- графік ---
    p = sp.plot(
        f,
        (x, 0, 2),
        show=False,
        xlabel="x",
        ylabel="y",
        title=f"8.4.8  y = ch 2x,  L ≈ {float(value):.4f}",
        line_color="tab:blue",
    )
    xx = np.linspace(0, 2, 400)
    ax = axes(p)
    ax.fill_between(xx, 0, sp.lambdify(x, f, "numpy")(xx), color="tab:green", alpha=0.20)
    ax.grid(True, alpha=0.3)
    save(p, "task_8_4.png")
    return value


def task_8_5():
    """8.5.8. Довжина кривої, заданої параметрично:
         x = ln(1 + sin t) - ln cos t,
         y = ln(1 - cos t) - ln sin t,      t ∈ [π/6; π/3].

    L = integral(sqrt(x'^2 + y'^2) dt).
    """
    print("\n8.5.8. x = ln(1+sin t) - ln cos t,  y = ln(1-cos t) - ln sin t")

    X = sp.log(1 + sp.sin(t)) - sp.log(sp.cos(t))
    Y = sp.log(1 - sp.cos(t)) - sp.log(sp.sin(t))

    dx, dy = sp.simplify(sp.diff(X, t)), sp.simplify(sp.diff(Y, t))
    print(f"   x'(t) = {dx},  y'(t) = {dy}")

    # sqrt(1/cos^2 + 1/sin^2) = 1/(sin t * cos t) на (0; pi/2)
    integrand = 1 / (sp.sin(t) * sp.cos(t))
    length = sp.simplify(sp.integrate(integrand, (t, sp.pi / 6, sp.pi / 3)))
    print(f"   L = {length} = {float(length)}")

    # --- графік ---
    p = sp.plot_parametric(
        (X, Y, (t, sp.pi / 6, sp.pi / 3)),
        show=False,
        xlabel="x",
        ylabel="y",
        title=f"8.5.8  дуга, L = ln 3 ≈ {float(length):.4f}",
        line_color="tab:blue",
    )
    ax = axes(p)
    ax.grid(True, alpha=0.3)
    save(p, "task_8_5.png")
    return length


# II. Комплексні числа
def task_complex():
    """1.3.8. Знайти всі корені з комплексного числа: cbrt(-125).

    Формула Муавра: корені числа r*(cos a + i sin a) степеня k - це
        z_m = r^(1/k) * (cos((a + 2*pi*m)/k) + i*sin((a + 2*pi*m)/k)),  m = 0..k-1.
    Тут r = 125, a = pi, k = 3.
    """
    print("\n1.3.8. ∛(-125)")

    number, degree = -125, 3
    r, alpha = sp.Abs(number), sp.arg(number)
    print(f"   модуль r = {r}, аргумент α = {alpha}")

    roots = []
    for m in range(degree):
        angle = (alpha + 2 * sp.pi * m) / degree
        root = sp.root(r, degree) * (sp.cos(angle) + sp.I * sp.sin(angle))
        roots.append(sp.simplify(root))
        print(f"   z{m} = {roots[-1]}  (аргумент {angle})")

    # Перевірка: ті самі корені дає розв'язання рівняння z^3 + 125 = 0
    print(f"   перевірка solve: {sp.solve(sp.Eq(z**degree, number), z)}")

    # --- графік: корені лежать у вершинах правильного трикутника на колі |z| = 5 ---
    radius = float(sp.root(r, degree))
    p = sp.plot_parametric(
        (radius * sp.cos(t), radius * sp.sin(t), (t, 0, 2 * sp.pi)),
        show=False,
        xlabel="Re z",
        ylabel="Im z",
        title="1.3.8  корені ∛(-125) на комплексній площині",
        line_color="lightgray",
    )
    pts = [complex(sp.N(w)) for w in roots]
    ax = axes(p)
    ax.fill([w.real for w in pts], [w.imag for w in pts], color="tab:green", alpha=0.25)
    for m, w in enumerate(pts):
        ax.plot([0, w.real], [0, w.imag], color="tab:blue", linewidth=1)
        ax.plot(w.real, w.imag, "o", color="tab:red")
        ax.annotate(f"z{m}", (w.real, w.imag), textcoords="offset points", xytext=(8, 6))
    ax.set_aspect("equal")
    ax.axhline(0, color="black", linewidth=0.8)
    ax.axvline(0, color="black", linewidth=0.8)
    ax.grid(True, alpha=0.3)
    save(p, "task_complex.png")
    return roots


# III. Ряди
def task_fourier():
    """3.1.8. Розкласти в ряд Фур'є 2*pi-періодичну функцію:
         f(x) = 0      на (-pi; 0),
         f(x) = x - 2  на [0; pi).

    a0 = 1/pi * integral(f dx),  an = 1/pi * integral(f*cos(nx) dx),
    bn = 1/pi * integral(f*sin(nx) dx)   - по всьому періоду (-pi; pi).
    На (-pi; 0) функція нульова, тому інтегруємо тільки від 0 до pi.
    """
    print("\n3.1.8. Ряд Фур'є для f(x) = 0 на (-π;0), f(x) = x - 2 на [0;π)")

    f = x - 2
    a0 = sp.simplify(sp.integrate(f, (x, 0, sp.pi)) / sp.pi)
    an = sp.simplify(sp.integrate(f * sp.cos(n * x), (x, 0, sp.pi)) / sp.pi)
    bn = sp.simplify(sp.integrate(f * sp.sin(n * x), (x, 0, sp.pi)) / sp.pi)

    print(f"   a0 = {a0}")
    print(f"   an = {an}")
    print(f"   bn = {bn}")
    print(f"   a0/2 = {sp.simplify(a0 / 2)}")

    def partial_sum(terms):
        """Часткова сума ряду Фур'є з `terms` гармонік."""
        s = a0 / 2
        for k in range(1, terms + 1):
            s += an.subs(n, k) * sp.cos(k * x) + bn.subs(n, k) * sp.sin(k * x)
        return sp.simplify(s)

    # --- графік: сама функція і дві часткові суми ---
    period = sp.Piecewise((0, x < 0), (x - 2, True))  # один період, -pi <= x < pi
    p = sp.plot(
        period,
        (x, -sp.pi, sp.pi),
        show=False,
        xlabel="x",
        ylabel="y",
        title="3.1.8  функція та її ряд Фур'є",
        line_color="black",
        label="f(x)",
    )
    ax = axes(p)
    xx = np.linspace(-np.pi, np.pi, 800)
    for terms, color in ((3, "tab:orange"), (15, "tab:blue")):
        s = sp.lambdify(x, partial_sum(terms), "numpy")(xx)
        ax.plot(xx, s, color=color, linewidth=1.2, label=f"{terms} гармонік")

    # Точки розриву: сума ряду дорівнює півсумі односторонніх границь.
    #   x = 0:   (0 + (-2))/2 = -1
    #   x = ±pi: (0 + (pi - 2))/2 = (pi - 2)/2
    jump = float((sp.pi - 2) / 2)
    ax.plot([-np.pi, 0, np.pi], [jump, -1, jump], "o", color="tab:red", label="сума в точках розриву")
    ax.legend(loc="lower right", fontsize=8)
    ax.grid(True, alpha=0.3)
    save(p, "task_fourier.png")
    return a0, an, bn


def task_series_sum():
    """1.1.8. Знайти суму ряду  sum(1/((2n+5)(2n+7)), n = 1..oo).

    Розкладаємо загальний член на прості дроби:
        1/((2n+5)(2n+7)) = 1/2 * (1/(2n+5) - 1/(2n+7)).
    Часткова сума телескопується: S_N = 1/2 * (1/7 - 1/(2N+7)) -> 1/14.
    """
    print("\n1.1.8. Σ 1/((2n+5)(2n+7))")

    term = 1 / ((2 * n + 5) * (2 * n + 7))
    print(f"   розклад на прості дроби: {sp.apart(term, n)}")

    N = sp.symbols("N", integer=True, positive=True)
    partial = sp.simplify(sp.summation(term, (n, 1, N)))
    print(f"   S_N = {partial}")

    total = sp.limit(partial, N, sp.oo)
    print(f"   S = lim S_N = {total} = {float(total)}")
    print(f"   перевірка summation: {sp.summation(term, (n, 1, sp.oo))}")

    # --- графік збіжності часткових сум ---
    ns = np.arange(1, 41)
    f_partial = sp.lambdify(N, partial, "numpy")
    fig, ax = plt.subplots()
    ax.plot(ns, f_partial(ns), "o-", color="tab:blue", label="S_N")
    ax.axhline(float(total), color="tab:red", linestyle="--", label="S = 1/14")
    ax.set_xlabel("N")
    ax.set_ylabel("часткова сума")
    ax.set_title("1.1.8  збіжність часткових сум")
    ax.legend()
    ax.grid(True, alpha=0.3)
    save_fig(fig, "task_series_sum.png")
    return total


def main():
    print("Лабораторна робота № 5. Варіант 8")
    print("=" * 60)
    print("\nI. ЗАСТОСУВАННЯ ВИЗНАЧЕНОГО ІНТЕГРАЛА")
    task_8_1()
    task_8_2()
    task_8_3()
    task_8_4()
    task_8_5()

    print("\n" + "=" * 60)
    print("\nII. КОМПЛЕКСНІ ЧИСЛА")
    task_complex()

    print("\n" + "=" * 60)
    print("\nIII. РЯДИ")
    task_fourier()
    task_series_sum()

    print("\n" + "=" * 60)
    print("Готово. Усі графіки у теці plots/")


if __name__ == "__main__":
    main()
