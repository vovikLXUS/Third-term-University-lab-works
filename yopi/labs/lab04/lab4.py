# -*- coding: utf-8 -*-
"""
Лабораторна робота № 4 з дисципліни
"Ймовірнісні основи програмної інженерії".

Тема: Чисельне знаходження характеристик неперервної випадкової величини.

Програма працює у режимі "чорного ящика": вона нічого не запитує у користувача,
а лише друкує звіт у консоль, зберігає його у файл output.txt та будує графіки.

Запуск:
    python lab4.py            # обробити всі приклади
    python lab4.py 1          # обробити лише приклад № 1
"""

import math
import os
import sys
from typing import Callable, List, Optional

# Кількість відрізків розбиття для методу Сімпсона (обов'язково парне число).
DEFAULT_STEPS = 10000

# Точність, з якою шукається квантиль методом бісекції.
QUANTILE_EPS = 1e-12


# 1. ЧИСЕЛЬНЕ ІНТЕГРУВАННЯ
def simpson(func: Callable[[float], float], a: float, b: float,
            n: int = DEFAULT_STEPS) -> float:
    """
    Обчислює визначений інтеграл методом Сімпсона (методом парабол).

    Формула: I = h/3 * (y_0 + 4*(y_1 + y_3 + ...) + 2*(y_2 + y_4 + ...) + y_n),
    де h = (b - a) / n, y_i = func(a + i * h), а n — парна кількість відрізків.

    :param func: Підінтегральна функція однієї змінної.
    :param a: Нижня межа інтегрування.
    :param b: Верхня межа інтегрування.
    :param n: Кількість відрізків розбиття (приводиться до парного числа).
    :return: Наближене значення інтеграла.
    """
    if a > b:
        # Інтеграл зі "зворотними" межами дорівнює інтегралу зі знаком мінус
        return -simpson(func, b, a, n)
    if math.isclose(a, b):
        return 0.0

    if n % 2 != 0:
        n += 1

    h = (b - a) / n
    total = func(a) + func(b)

    for i in range(1, n):
        x = a + i * h
        # Вузли з непарними індексами беруться з вагою 4, з парними — з вагою 2
        total += 4 * func(x) if i % 2 == 1 else 2 * func(x)

    return total * h / 3


# 2. ХАРАКТЕРИСТИКИ НЕПЕРЕРВНОЇ ВИПАДКОВОЇ ВЕЛИЧИНИ
def normalization_check(density: Callable[[float], float],
                        a: float, b: float) -> float:
    """
    Перевіряє умову нормування: інтеграл від щільності по [a, b] має дорівнювати 1.

    :return: Обчислене значення інтеграла (у нормі — 1.0).
    """
    return simpson(density, a, b)


def expected_value(density: Callable[[float], float],
                   a: float, b: float) -> float:
    """
    Математичне сподівання M[X] = integral(a..b) x * f(x) dx.
    """
    return simpson(lambda x: x * density(x), a, b)


def variance(density: Callable[[float], float],
             a: float, b: float, mean: Optional[float] = None) -> float:
    """
    Дисперсія D[X] = integral(a..b) (x - M[X])^2 * f(x) dx.

    :param mean: Готове значення M[X] (якщо не задано — обчислюється тут же).
    """
    if mean is None:
        mean = expected_value(density, a, b)
    return simpson(lambda x: (x - mean) ** 2 * density(x), a, b)


def std_deviation(var: float) -> float:
    """
    Середнє квадратичне відхилення sigma = sqrt(D[X]).
    """
    return math.sqrt(var) if var > 0 else 0.0


def probability(density: Callable[[float], float],
                c: float, d: float) -> float:
    """
    Ймовірність потрапляння у інтервал: P(c <= X <= d) = integral(c..d) f(x) dx.
    """
    return simpson(density, c, d)


def cdf(density: Callable[[float], float],
        a: float, b: float, x: float) -> float:
    """
    Функція розподілу F(x) = integral(a..x) f(t) dt.

    Поза відрізком [a, b] функція доозначується константами 0 та 1.
    """
    if x <= a:
        return 0.0
    if x >= b:
        return 1.0
    return simpson(density, a, x)


def quantile(density: Callable[[float], float],
             a: float, b: float, p: float) -> float:
    """
    Квантиль порядку p — корінь рівняння F(x) = p.

    Оскільки F(x) монотонно неспадна, корінь шукаємо методом половинного
    ділення (бісекції) на відрізку [a, b].

    :param p: Порядок квантиля, 0 < p < 1 (наприклад, 0.75).
    :return: Значення x_p, для якого F(x_p) = p.
    """
    if not 0.0 < p < 1.0:
        raise ValueError("Порядок квантиля має належати інтервалу (0; 1).")

    left, right = a, b
    while right - left > QUANTILE_EPS:
        middle = (left + right) / 2
        if cdf(density, a, b, middle) < p:
            left = middle
        else:
            right = middle

    return (left + right) / 2


# 3. ДОСЛІДЖУВАНІ ВИПАДКОВІ ВЕЛИЧИНИ
class Example(object):
    """
    Один дослідницький приклад: щільність f(x) на [a, b], інтервал [c, d]
    та еталонні (аналітично отримані) значення для перевірки точності.
    """

    def __init__(self, key, title, density_text, density, a, b, c, d, exact):
        self.key = key                    # короткий ідентифікатор прикладу
        self.title = title                # назва для звіту
        self.density_text = density_text  # формула щільності у текстовому вигляді
        self.density = density            # сама функція f(x)
        self.a = a                        # ліва межа носія
        self.b = b                        # права межа носія
        self.c = c                        # ліва межа інтервалу для P(c <= X <= d)
        self.d = d                        # права межа інтервалу
        self.exact = exact                # словник з аналітичними значеннями


def density_test(x: float) -> float:
    """Контрольний приклад (п. 4 завдання): f(x) = x - 1/2 на [1; 2]."""
    return x - 0.5 if 1.0 <= x <= 2.0 else 0.0


def density_from_cdf(x: float) -> float:
    """Задача 1: F(x) = (x^4 - 1)/15 на [1; 2]  =>  f(x) = F'(x) = 4x^3/15."""
    return 4.0 * x ** 3 / 15.0 if 1.0 <= x <= 2.0 else 0.0


def density_parabolic(x: float) -> float:
    """Задача 1 (варіант а): f(x) = 3/2 * x^2 + x на [-1; 1]."""
    return 1.5 * x ** 2 + x if -1.0 <= x <= 1.0 else 0.0


def density_sine(x: float) -> float:
    """Задача 1 (варіант б): f(x) = 3*sin(3x) на [pi/6; pi/3]."""
    return 3.0 * math.sin(3.0 * x) if math.pi / 6 <= x <= math.pi / 3 else 0.0


def build_examples() -> List[Example]:
    """
    Формує перелік усіх прикладів, які перевіряє програма.

    Поле exact містить значення, отримані аналітично вручну (див. README.md);
    вони використовуються лише для оцінювання похибки чисельних методів.
    """
    return [
        Example(
            key="test",
            title="Контрольний приклад (п. 4 завдання)",
            density_text="f(x) = x - 1/2,  x належить [1; 2]",
            density=density_test,
            a=1.0, b=2.0, c=1.25, d=1.75,
            exact={
                "norm": 1.0,
                "mean": 19.0 / 12.0,
                "var": 11.0 / 144.0,
                "std": math.sqrt(11.0) / 12.0,
                "prob": 0.5,
                "quantile": (1.0 + math.sqrt(7.0)) / 2.0,
            },
        ),
        Example(
            key="cdf",
            title="Задача 1: величина задана функцією розподілу F(x) = (x^4 - 1)/15",
            density_text="f(x) = F'(x) = 4x^3/15,  x належить [1; 2]",
            density=density_from_cdf,
            a=1.0, b=2.0, c=1.5, d=2.0,
            exact={
                "norm": 1.0,
                "mean": 124.0 / 75.0,
                "var": 374.0 / 5625.0,
                "std": math.sqrt(374.0 / 5625.0),
                "prob": 1.0 - (1.5 ** 4 - 1.0) / 15.0,
                "quantile": math.sqrt(3.5),
            },
        ),
        Example(
            key="parabolic",
            title="Задача 1 (варіант а): параболічна щільність",
            density_text="f(x) = 3/2 * x^2 + x,  x належить [-1; 1]",
            density=density_parabolic,
            a=-1.0, b=1.0, c=0.0, d=0.5,
            exact={
                "norm": 1.0,
                "mean": 2.0 / 3.0,
                "var": 7.0 / 45.0,
                "std": math.sqrt(7.0 / 45.0),
                "prob": 0.1875,
                "quantile": 0.89070476,  # корінь рівняння x^3 + x^2 = 1.5
            },
        ),
        Example(
            key="sine",
            title="Задача 1 (варіант б): синусоїдальна щільність",
            density_text="f(x) = 3*sin(3x),  x належить [pi/6; pi/3]",
            density=density_sine,
            a=math.pi / 6, b=math.pi / 3, c=math.pi / 6, d=math.pi / 4,
            exact={
                "norm": 1.0,
                "mean": (math.pi - 1.0) / 3.0,
                "var": (math.pi - 3.0) / 9.0,
                "std": math.sqrt((math.pi - 3.0) / 9.0),
                "prob": -math.cos(3.0 * math.pi / 4),
                "quantile": math.acos(-0.75) / 3.0,
            },
        ),
    ]


# 4. ОБЧИСЛЕННЯ
def analyse(example: Example) -> dict:
    """
    Обчислює всі числові характеристики одного прикладу.

    :return: Словник з результатами чисельних обчислень.
    """
    f, a, b = example.density, example.a, example.b

    norm = normalization_check(f, a, b)
    mean = expected_value(f, a, b)
    var = variance(f, a, b, mean)
    std = std_deviation(var)
    prob = probability(f, example.c, example.d)
    quart3 = quantile(f, a, b, 0.75)

    return {
        "norm": norm,
        "mean": mean,
        "var": var,
        "std": std,
        "prob": prob,
        "quantile": quart3,
    }


def format_example_report(example: Example, result: dict) -> str:
    """
    Форматує результати одного прикладу у вигляді текстового блоку звіту.
    """
    rows = [
        ("Умова нормування: integral f(x) dx", "norm"),
        ("Математичне сподівання M[X]", "mean"),
        ("Дисперсія D[X]", "var"),
        ("Середнє кв. відхилення sigma", "std"),
        ("P(%.4f <= X <= %.4f)" % (example.c, example.d), "prob"),
        ("Квантиль порядку 0.75", "quantile"),
    ]

    lines = [
        "-" * 84,
        example.title,
        "   Щільність:  %s" % example.density_text,
        "   Відрізок:   [%.6f; %.6f]" % (example.a, example.b),
        "   Інтервал:   [%.6f; %.6f]" % (example.c, example.d),
        "-" * 84,
        "%-38s | %-14s | %-14s | %-10s" % (
            "Характеристика", "Чисельно", "Аналітично", "Похибка"),
        "-" * 84,
    ]

    for label, key in rows:
        numeric = result[key]
        exact = example.exact[key]
        lines.append("%-38s | %14.8f | %14.8f | %10.2e" % (
            label, numeric, exact, abs(numeric - exact)))

    lines.append("-" * 84)
    return "\n".join(lines)


def build_report(examples: List[Example], results: List[dict]) -> str:
    """
    Збирає повний звіт по всіх прикладах.
    """
    header = [
        "=" * 84,
        "РЕЗУЛЬТАТИ ВИКОНАННЯ ЛАБОРАТОРНОЇ РОБОТИ № 4",
        "Дисципліна: Ймовірнісні основи програмної інженерії",
        "Тема: Чисельне знаходження характеристик неперервної випадкової величини",
        "=" * 84,
        "Метод інтегрування: метод Сімпсона (парабол), n = %d відрізків" % DEFAULT_STEPS,
        "Метод пошуку квантиля: бісекція рівняння F(x) = p, точність %.0e" % QUANTILE_EPS,
        "=" * 84,
        "",
    ]

    blocks = [format_example_report(ex, res)
              for ex, res in zip(examples, results)]

    return "\n".join(header) + "\n\n".join(blocks) + "\n" + "=" * 84


# 5. ВІЗУАЛІЗАЦІЯ
def plot_example(example: Example, result: dict, save_dir: str) -> Optional[str]:
    """
    Будує два графіки для одного прикладу:
      - щільність f(x) на [a, b] із заштрихованою областю [c, d];
      - функцію розподілу F(x) на [a, b] із позначеним квантилем.

    Якщо matplotlib недоступний, графіки просто не будуються
    (програма лишається повністю працездатною без сторонніх бібліотек).

    :return: Шлях до збереженого PNG або None.
    """
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
    except ImportError:
        print("Попередження: matplotlib не встановлено, графіки пропущено.")
        return None

    a, b = example.a, example.b
    points = 400
    step = (b - a) / points

    # Обчислюємо точки обох кривих
    xs = [a + i * step for i in range(points + 1)]
    ys_density = [example.density(x) for x in xs]
    ys_cdf = [cdf(example.density, a, b, x) for x in xs]

    # Точки заштрихованої області [c, d]
    xs_area = [x for x in xs if example.c <= x <= example.d]
    ys_area = [example.density(x) for x in xs_area]

    fig, (ax_f, ax_cdf) = plt.subplots(1, 2, figsize=(13, 5))

    # --- Графік щільності f(x) ---
    ax_f.plot(xs, ys_density, color="#2878B5", linewidth=2, label="f(x)")
    ax_f.fill_between(xs_area, ys_area, color="#F8AC8C", alpha=0.8,
                      label="P(%.2f <= X <= %.2f) = %.4f"
                            % (example.c, example.d, result["prob"]))
    ax_f.axvline(result["mean"], color="#C82423", linestyle="--", linewidth=1.5,
                 label="M[X] = %.4f" % result["mean"])
    ax_f.set_title("Щільність ймовірності f(x)", fontsize=13, fontweight="bold")
    ax_f.set_xlabel("x")
    ax_f.set_ylabel("f(x)")

    # --- Графік функції розподілу F(x) ---
    ax_cdf.plot(xs, ys_cdf, color="#3CB371", linewidth=2, label="F(x)")
    ax_cdf.axhline(0.75, color="#9C9C9C", linestyle=":", linewidth=1.2)
    ax_cdf.axvline(result["quantile"], color="#C82423", linestyle="--", linewidth=1.5,
                   label="x(0.75) = %.4f" % result["quantile"])
    ax_cdf.set_title("Функція розподілу F(x)", fontsize=13, fontweight="bold")
    ax_cdf.set_xlabel("x")
    ax_cdf.set_ylabel("F(x)")
    ax_cdf.set_ylim(-0.05, 1.05)

    for ax in (ax_f, ax_cdf):
        ax.spines["top"].set_visible(False)
        ax.spines["right"].set_visible(False)
        ax.grid(linestyle="--", linewidth=0.6, alpha=0.5)
        ax.set_axisbelow(True)
        ax.legend(fontsize=9)

    fig.suptitle(example.title, fontsize=14, fontweight="bold")
    plt.tight_layout()

    if not os.path.isdir(save_dir):
        os.makedirs(save_dir)
    out_path = os.path.join(save_dir, "plot_%s.png" % example.key)
    plt.savefig(out_path, dpi=150, bbox_inches="tight", facecolor="white")
    plt.close(fig)

    print("[ГРАФІК] Збережено: '%s'" % out_path)
    return out_path


# 6. ГОЛОВНА ФУНКЦІЯ
def select_examples(examples: List[Example], argv: List[str]) -> List[Example]:
    """
    Обирає приклади для обробки за необов'язковим аргументом командного рядка.

    Аргументом може бути номер прикладу (1..N) або його ключ (test, cdf, ...).
    Без аргументів обробляються всі приклади.
    """
    if len(argv) < 2:
        return examples

    arg = argv[1].strip().lower()

    if arg.isdigit() and 1 <= int(arg) <= len(examples):
        return [examples[int(arg) - 1]]

    chosen = [ex for ex in examples if ex.key == arg]
    if chosen:
        return chosen

    print("Попередження: приклад '%s' не знайдено, оброблюються всі." % arg)
    return examples


def solve_tasks() -> None:
    """
    Головна функція: обчислює характеристики, друкує звіт,
    зберігає його у файл та будує графіки.
    """
    script_dir = os.path.dirname(os.path.abspath(__file__))

    examples = select_examples(build_examples(), sys.argv)
    results = [analyse(ex) for ex in examples]

    report = build_report(examples, results)
    print(report)

    output_path = os.path.join(script_dir, "output.txt")
    with open(output_path, "w", encoding="utf-8") as file:
        file.write(report)

    for example, result in zip(examples, results):
        plot_example(example, result, os.path.join(script_dir, "images"))

    print("\n[УСПІШНО] Звіт збережено у файл: '%s'." % output_path)


if __name__ == "__main__":
    solve_tasks()
