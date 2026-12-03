from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import sympy as sp
from scipy.integrate import dblquad

x, y, z = sp.symbols("x y z")

PLANE = sp.Eq(2 * x + 3 * y + 5 * z, 30)
F = 2 * x + 3 * y + 5 * z

OUT = Path(__file__).parent / "plots"


def intercept(var):
    others = {v: 0 for v in (x, y, z) if v != var}
    value = sp.solve(PLANE.subs(others), var)[0]
    return tuple(value if v == var else sp.Integer(0) for v in (x, y, z))


A, B, C = intercept(x), intercept(y), intercept(z)

Z = sp.solve(PLANE, z)[0]
Y_TOP = sp.solve(PLANE.subs(z, 0), y)[0]
X_MAX = A[0]

DSIGMA = sp.sqrt(1 + sp.diff(Z, x) ** 2 + sp.diff(Z, y) ** 2)
INTEGRAND = sp.simplify(F.subs(z, Z) * DSIGMA)


def integral_sympy():
    inner = sp.integrate(INTEGRAND, (y, 0, Y_TOP))
    return sp.simplify(sp.integrate(inner, (x, 0, X_MAX)))


def integral_scipy():
    g = sp.lambdify((y, x), INTEGRAND)
    top = sp.lambdify(x, Y_TOP)
    value, error = dblquad(lambda yy, xx: float(g(yy, xx)), 0, float(X_MAX), 0, top)
    return value, error


def label(name, point):
    return f"{name}({', '.join(str(c) for c in point)})"


def plot_surface():
    fig = plt.figure(figsize=(8, 7))
    ax = fig.add_subplot(projection="3d")

    a, b, c = (tuple(float(v) for v in p) for p in (A, B, C))
    z_of = sp.lambdify((x, y), Z, "numpy")
    y_top = sp.lambdify(x, Y_TOP, "numpy")

    xs, t = np.meshgrid(np.linspace(0, a[0], 40), np.linspace(0, 1, 40))
    ys = t * y_top(xs)
    zs = z_of(xs, ys)
    surf = ax.plot_surface(xs, ys, zs, cmap="viridis", alpha=0.85, linewidth=0)
    fig.colorbar(surf, ax=ax, shrink=0.55, pad=0.1, label="z")

    ax.plot(*zip(a, b, c, a), color="navy", linewidth=2)
    ax.plot(*zip(a, b, (0, 0, 0), a), "--", color="tab:orange", linewidth=2)

    lim = (a[0] * 1.1, b[1] * 1.1, c[2] * 1.15)
    for p, sym, name, ha in zip((a, b, c), (A, B, C), "ABC", ("left", "right", "left")):
        ax.scatter(*p, color="navy", s=40)
        ax.text(p[0], p[1], p[2] + lim[2] * 0.07, f" {label(name, sym)} ", fontsize=10, ha=ha)

    ax.plot([0, lim[0]], [0, 0], [0, 0], color="black", linewidth=0.8)
    ax.plot([0, 0], [0, lim[1]], [0, 0], color="black", linewidth=0.8)
    ax.plot([0, 0], [0, 0], [0, lim[2]], color="black", linewidth=0.8)

    ax.set_xlim(0, lim[0])
    ax.set_ylim(0, lim[1])
    ax.set_zlim(0, lim[2])
    ax.set_box_aspect(lim)
    ax.set_xlabel("x")
    ax.set_ylabel("y")
    ax.set_zlabel("z")
    ax.set_title(f"σ: ${sp.latex(PLANE)}$, перший октант\n(пунктир — межа проєкції D на xOy)")
    ax.view_init(elev=22, azim=35)
    return fig


def plot_projection():
    fig, ax = plt.subplots(figsize=(8, 6))

    x_max, y_max = float(A[0]), float(B[1])
    xs = np.linspace(0, x_max, 200)
    ys = sp.lambdify(x, Y_TOP, "numpy")(xs)
    trace = sp.Eq(PLANE.lhs.subs(z, 0), PLANE.rhs)
    ax.fill_between(xs, 0, ys, color="tab:orange", alpha=0.4, label="D: проєкція σ на xOy")
    ax.plot(xs, ys, color="tab:red", linewidth=2, label=f"${sp.latex(trace)}$  (z = 0)")

    for point, name in (((0, 0), "O"), (A[:2], "A"), (B[:2], "B")):
        ax.plot(float(point[0]), float(point[1]), "o", color="black")
        ax.annotate(label(name, point), (float(point[0]), float(point[1])),
                    textcoords="offset points", xytext=(6, 6))

    ax.text(x_max * 0.27, y_max * 0.3,
            f"$0 \\leq x \\leq {sp.latex(X_MAX)}$\n$0 \\leq y \\leq {sp.latex(Y_TOP)}$",
            fontsize=12)

    ax.axhline(0, color="black", linewidth=0.8)
    ax.axvline(0, color="black", linewidth=0.8)
    ax.set_xlim(-x_max * 0.07, x_max * 1.13)
    ax.set_ylim(-y_max * 0.1, y_max * 1.2)
    ax.set_aspect("equal")
    ax.set_xlabel("x")
    ax.set_ylabel("y")
    ax.set_title("Проєкція поверхні σ на площину xOy")
    ax.grid(True, alpha=0.3)
    ax.legend(loc="upper right")
    return fig


print(f"вершини:        {label('A', A)}, {label('B', B)}, {label('C', C)}")
print(f"поверхня:       z = {Z}")
print(f"елемент площі:  dσ = {DSIGMA} dx dy")
print(f"проєкція D:     0 <= x <= {X_MAX},  0 <= y <= {Y_TOP}")
print(f"під інтегралом: f·dσ/(dx dy) = {INTEGRAND}")
print()

exact = integral_sympy()
numeric, error = integral_scipy()

print(f"sympy:  I = {exact} ≈ {float(exact):.6f}")
print(f"scipy:  I ≈ {numeric:.6f}  (похибка ~{error:.1e})")

OUT.mkdir(exist_ok=True)
plot_surface().savefig(OUT / "surface.png", dpi=150, bbox_inches="tight")
plot_projection().savefig(OUT / "projection.png", dpi=150, bbox_inches="tight")
print("графіки -> plots/surface.png, plots/projection.png")

plt.show()
