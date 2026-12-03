# -*- coding: utf-8 -*-
"""
Лабораторна робота № 6 з дисципліни
"Ймовірнісні основи програмної інженерії".

Тема: Двовимірна статистика.

Програма працює у режимі "чорного ящика": нічого не запитує у користувача,
читає дані з вхідного файлу (перший і єдиний аргумент командного рядка)
та записує звіт у вихідний файл поряд із ним.

Запуск:
    python lab6.py input_10.txt      # звіт буде у output_10.txt
"""

import math
import os
import random
import sys

# Індивідуальні параметри ідеальної багатовимірної регресії (завдання 4):
#     y = BETA[0] + BETA[1]*x1 + BETA[2]*x2 + BETA[3]*x3 + u,  u ~ N(0, SIGMA^2)
BETA = [3.0, 2.0, -1.5, 0.8]                  # щирі коефіцієнти
LEVELS = [(1.0, 5.0), (2.0, 8.0), (10.0, 20.0)]  # (нижній, верхній) рівень x1, x2, x3
SIGMA = 0.5                                   # стандартне відхилення похибки u
REPEATS = 2                                   # скільки разів повторюємо кожен дослід
SEED = 6                                      # зерно генератора (для відтворюваності)


# 1. Читання даних
def read_data(path):
    """
    Читає вхідний файл: перший рядок — M, далі M рядків "x y".
    Дробова частина може бути записана через кому (2,4).

    :return: Два списки (xs, ys): сума покупки та час у супермаркеті.
    """
    with open(path, "r", encoding="utf-8") as file:
        lines = [line.strip() for line in file if line.strip()]

    m = int(lines[0])
    xs, ys = [], []
    for line in lines[1:m + 1]:
        x, y = line.replace(",", ".").split()
        xs.append(float(x))
        ys.append(float(y))
    return xs, ys


def output_path(input_path):
    """Формує ім'я вихідного файлу: input_10.txt -> output_10.txt."""
    folder, name = os.path.split(os.path.abspath(input_path))
    if "input" in name:
        name = name.replace("input", "output")
    else:
        name = "output_" + name
    return os.path.join(folder, name)


# 2. Двовимірна статистика  
def mean(values):
    """Середнє арифметичне."""
    return sum(values) / len(values)


def variance(values):
    """Дисперсія: середній квадрат відхилення від середнього."""
    m = mean(values)
    return sum((v - m) ** 2 for v in values) / len(values)


def covariance(xs, ys):
    """Коваріація: середній добуток відхилень x та y від своїх середніх."""
    mx, my = mean(xs), mean(ys)
    return sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / len(xs)


def correlation(xs, ys):
    """Коефіцієнт кореляції Пірсона r = cov(X, Y) / (sigma_x * sigma_y)."""
    return covariance(xs, ys) / math.sqrt(variance(xs) * variance(ys))


def regression_line(xs, ys):
    """
    Лінія регресії y від x:  y = a + b * x.

    :return: Кортеж (a, b).
    """
    b = covariance(xs, ys) / variance(xs)
    a = mean(ys) - b * mean(xs)
    return a, b


def describe_trend(r):
    """Словесний опис тренду за знаком і величиною коефіцієнта кореляції."""
    if abs(r) < 0.3:
        return "вираженого лінійного тренду немає"

    direction = "позитивний" if r > 0 else "негативний"
    strength = "сильний" if abs(r) >= 0.7 else "помірний"
    return "тренд існує, він %s (%s зв'язок)" % (direction, strength)


# 3. Багатовимірна регресія та віртуальний активний експеримент (завдання 4)
def build_plan():
    """
    План повного факторного експерименту 2^3: усі комбінації
    нижнього та верхнього рівнів трьох факторів, кожна повторена REPEATS разів.

    :return: Список дослідів [x1, x2, x3].
    """
    plan = []
    for x1 in LEVELS[0]:
        for x2 in LEVELS[1]:
            for x3 in LEVELS[2]:
                for _ in range(REPEATS):
                    plan.append([x1, x2, x3])
    return plan


def run_experiment(plan):
    """
    "Проводить" віртуальний експеримент: для кожного досліду обчислює
    y за ідеальною моделлю і додає випадкову похибку u ~ N(0, SIGMA^2).

    :return: Список значень y.
    """
    rnd = random.Random(SEED)
    ys = []
    for x1, x2, x3 in plan:
        ideal = BETA[0] + BETA[1] * x1 + BETA[2] * x2 + BETA[3] * x3
        ys.append(ideal + rnd.gauss(0.0, SIGMA))
    return ys


def solve_gauss(a, b):
    """
    Розв'язує систему лінійних рівнянь A * x = b методом Гаусса.

    :param a: Квадратна матриця (список рядків).
    :param b: Стовпець вільних членів.
    :return: Список розв'язків x.
    """
    n = len(b)
    # Розширена матриця [A | b]
    m = [a[i][:] + [b[i]] for i in range(n)]

    # Прямий хід: зводимо матрицю до трикутного вигляду
    for col in range(n):
        # Ставимо на діагональ рядок з найбільшим елементом у стовпці
        best = max(range(col, n), key=lambda row: abs(m[row][col]))
        m[col], m[best] = m[best], m[col]

        for row in range(col + 1, n):
            k = m[row][col] / m[col][col]
            for j in range(col, n + 1):
                m[row][j] -= k * m[col][j]

    # Зворотний хід: знаходимо невідомі знизу вгору
    x = [0.0] * n
    for i in range(n - 1, -1, -1):
        s = sum(m[i][j] * x[j] for j in range(i + 1, n))
        x[i] = (m[i][n] - s) / m[i][i]
    return x


def least_squares(plan, ys):
    """
    Метод найменших квадратів для y = b0 + b1*x1 + b2*x2 + b3*x3.

    Складає нормальні рівняння (F^T F) * b = F^T y і розв'язує їх.

    :return: Список оцінок [b0, b1, b2, b3].
    """
    # Матриця F: до кожного досліду дописуємо одиницю (для вільного члена b0)
    f = [[1.0] + row for row in plan]
    k = len(f[0])

    ftf = [[sum(row[i] * row[j] for row in f) for j in range(k)]
           for i in range(k)]
    fty = [sum(row[i] * y for row, y in zip(f, ys)) for i in range(k)]

    return solve_gauss(ftf, fty)


def predict(coefs, row):
    """Значення y за моделлю з коефіцієнтами coefs у точці row = [x1, x2, x3]."""
    return coefs[0] + sum(c * x for c, x in zip(coefs[1:], row))


# 4. Діаграма розсіювання
def plot_scatter(xs, ys, a, b, out_path):
    """
    Малює діаграму розсіювання, лінію регресії та центр ваги.

    Якщо matplotlib не встановлено, графік просто не будується —
    усі обчислення працюють без сторонніх бібліотек.
    """
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
    except ImportError:
        print("Попередження: matplotlib не встановлено, графік пропущено.")
        return

    line_x = [min(xs), max(xs)]
    line_y = [a + b * x for x in line_x]

    plt.figure(figsize=(9, 5.5))
    plt.scatter(xs, ys, color="#2878B5", alpha=0.7, label="спостереження")
    plt.plot(line_x, line_y, color="#C82423", linewidth=2,
             label="регресія: y = %.3f %+.3f x" % (a, b))
    plt.scatter([mean(xs)], [mean(ys)], color="black", marker="x", s=120,
                label="центр ваги (%.2f; %.2f)" % (mean(xs), mean(ys)))

    plt.title("Діаграма розсіювання")
    plt.xlabel("Сума покупки (x)")
    plt.ylabel("Час у супермаркеті (y)")
    plt.grid(linestyle="--", alpha=0.5)
    plt.legend()
    plt.tight_layout()

    folder = os.path.dirname(out_path)
    if not os.path.isdir(folder):
        os.makedirs(folder)
    plt.savefig(out_path, dpi=150)
    plt.close()
    print("[ГРАФІК] Збережено: '%s'" % out_path)


# 5. Звіт
def report_bivariate(xs, ys):
    """Текст звіту для завдань 1-3."""
    r = correlation(xs, ys)
    a, b = regression_line(xs, ys)

    return "\n".join([
        "=" * 70,
        "ЛАБОРАТОРНА РОБОТА № 6. ДВОВИМІРНА СТАТИСТИКА",
        "=" * 70,
        "x — сума покупки, y — час, проведений у супермаркеті",
        "Кількість спостережень: M = %d" % len(xs),
        "",
        "ЗАВДАННЯ 1. Тренд",
        "  Діаграма розсіювання: див. файл у каталозі images.",
        "  Висновок: %s." % describe_trend(r),
        "",
        "ЗАВДАННЯ 2. Центр ваги, коваріація, кореляція",
        "  Центр ваги:            (x_сер; y_сер) = (%.4f; %.4f)"
        % (mean(xs), mean(ys)),
        "  Дисперсії:             D(x) = %.4f,  D(y) = %.4f"
        % (variance(xs), variance(ys)),
        "  Коваріація:            cov(x, y) = %.4f" % covariance(xs, ys),
        "  Коефіцієнт кореляції:  r = %.4f" % r,
        "",
        "ЗАВДАННЯ 3. Лінія регресії y від x",
        "  y = %.4f %+.4f * x" % (a, b),
        "",
    ])


def report_multivariate(plan, ys, coefs):
    """Текст звіту для завдання 4."""
    names = ["b0", "b1", "b2", "b3"]
    rows = [
        "ЗАВДАННЯ 4. Багатовимірна лінійна регресія",
        "  Ідеальна модель: y = %.2f %+.2f*x1 %+.2f*x2 %+.2f*x3 + u,"
        % tuple(BETA),
        "                   u ~ N(0, %.2f^2)" % SIGMA,
        "  План: повний факторний експеримент 2^3, повторів: %d, дослідів: %d"
        % (REPEATS, len(plan)),
        "",
        "  %3s | %6s | %6s | %6s | %10s | %10s"
        % ("N", "x1", "x2", "x3", "y (дослід)", "y (модель)"),
        "  " + "-" * 56,
    ]
    for i, (row, y) in enumerate(zip(plan, ys), start=1):
        rows.append("  %3d | %6.1f | %6.1f | %6.1f | %10.4f | %10.4f"
                    % (i, row[0], row[1], row[2], y, predict(coefs, row)))

    rows += [
        "",
        "  Оцінки коефіцієнтів методом найменших квадратів:",
        "  %6s | %10s | %10s | %10s" % ("", "щире", "оцінка", "різниця"),
        "  " + "-" * 44,
    ]
    for name, true, est in zip(names, BETA, coefs):
        rows.append("  %6s | %10.4f | %10.4f | %10.4f"
                    % (name, true, est, est - true))

    rows += [
        "",
        "  Знайдена модель: y = %.4f %+.4f*x1 %+.4f*x2 %+.4f*x3"
        % tuple(coefs),
        "=" * 70,
    ]
    return "\n".join(rows)


def solve_task(input_file):
    """Читає дані, виконує всі чотири завдання і зберігає звіт."""
    # Завдання 1-3
    xs, ys = read_data(input_file)
    a, b = regression_line(xs, ys)

    # Завдання 4
    plan = build_plan()
    experiment_ys = run_experiment(plan)
    coefs = least_squares(plan, experiment_ys)

    report = (report_bivariate(xs, ys) + "\n"
              + report_multivariate(plan, experiment_ys, coefs) + "\n")
    print(report)

    out_file = output_path(input_file)
    with open(out_file, "w", encoding="utf-8") as file:
        file.write(report)

    # Діаграма розсіювання: images/scatter_10.png для input_10.txt
    picture = os.path.basename(out_file).replace("output", "scatter")
    picture = os.path.splitext(picture)[0] + ".png"
    plot_scatter(xs, ys, a, b,
                 os.path.join(os.path.dirname(out_file), "images", picture))

    print("[УСПІШНО] Звіт збережено у файл: '%s'." % out_file)


if __name__ == "__main__":
    if len(sys.argv) != 2:
        print("Використання: python lab6.py <назва_вхідного_файлу>")
        sys.exit(1)
    solve_task(sys.argv[1])
