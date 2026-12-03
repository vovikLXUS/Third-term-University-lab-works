# -*- coding: utf-8 -*-
"""
Лабораторна робота № 5 з дисципліни
"Ймовірнісні основи програмної інженерії".

Тема: Експеримент по методу Монте-Карло (проста лінійна регресія).

Програма працює у режимі "чорного ящика": нічого не запитує у користувача,
читає параметри з вхідного файлу (перший і єдиний аргумент командного рядка)
та записує звіт у вихідний файл поряд із ним.

Запуск:
    python lab5.py input_10.txt      # звіт буде у output_10.txt
"""

import math
import os
import random
import sys

# Значення за замовчуванням (використовуються, якщо у вхідному файлі
# відповідний рядок відсутній).
DEFAULTS = {
    "beta1": 2.0,       # щире значення вільного члена
    "beta2": 0.5,       # щире значення кутового коефіцієнта
    "n": 20,            # кількість спостережень, x = 1..n
    "sigma": 1.0,       # стандартне відхилення збурення u
    "experiments": 25,  # кількість експериментів Монте-Карло
    "seed": 20251108,   # зерно генератора (для відтворюваності)
    "factor": 2.0,      # у скільки разів подвоюються u у другій серії (п. 4)
}

INT_KEYS = ("n", "experiments", "seed")


def read_params(path):
    """
    Читає параметри з текстового файлу у форматі "ключ = значення".

    Порожні рядки та рядки, що починаються з '#', ігноруються.
    Невідомі ключі також ігноруються, відсутні — беруться з DEFAULTS.

    :param path: Шлях до вхідного файлу.
    :return: Словник параметрів.
    """
    params = dict(DEFAULTS)

    with open(path, "r", encoding="utf-8") as file:
        for line in file:
            line = line.split("#")[0].strip()
            if not line or "=" not in line:
                continue
            key, value = [part.strip() for part in line.split("=", 1)]
            if key in params:
                params[key] = int(value) if key in INT_KEYS else float(value)

    return params


def output_path(input_path):
    """
    Формує ім'я вихідного файлу: input_10.txt -> output_10.txt.
    Якщо слова "input" в імені немає, додається префікс "output_".
    """
    folder, name = os.path.split(os.path.abspath(input_path))
    if "input" in name:
        name = name.replace("input", "output")
    else:
        name = "output_" + name
    return os.path.join(folder, name)


def mean(values):
    """Вибіркове середнє."""
    return sum(values) / len(values)


def variance(values):
    """Вибіркова дисперсія."""
    m = mean(values)
    return sum((v - m) ** 2 for v in values) / len(values)


def covariance(xs, ys):
    """Коваріація cov(X, Y) = (1/n) * sum (x_i - x_сер)(y_i - y_сер)."""
    mx, my = mean(xs), mean(ys)
    return sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / len(xs)


def stdev(values):
    """Стандартне відхилення вибірки."""
    if len(values) < 2:
        return 0.0
    m = mean(values)
    return math.sqrt(sum((v - m) ** 2 for v in values) / (len(values) - 1))


def ols(xs, ys):
    """
    Оцінки для моделі y = b0 + b1 * x.

    b1 = cov(X, Y) / Var(X),   b0 = y_сер - b1 * x_сер.

    :return: Кортеж (b0, b1).
    """
    b1 = covariance(xs, ys) / variance(xs)
    b0 = mean(ys) - b1 * mean(xs)
    return b0, b1


def normal_pdf(x, mu, sigma):
    """
    Щільність нормального розподілу N(mu, sigma^2) у точці x.
    """
    z = (x - mu) / sigma
    return math.exp(-0.5 * z * z) / (sigma * math.sqrt(2 * math.pi))


# Монте - Карло
def generate_noise(n, sigma, rnd):
    """
    Генерує n незалежних значень u ~ N(0, sigma^2).
    """
    return [rnd.gauss(0.0, sigma) for _ in range(n)]


def observed_y(xs, us, beta1, beta2):
    """
    Значення y_i = beta1 + beta2 * x_i + u_i.
    """
    return [beta1 + beta2 * x + u for x, u in zip(xs, us)]


def run_series(xs, noises, beta1, beta2, factor=1.0):
    """
    Проганяє серію експериментів на готовому наборі збурень.

    :param noises: Список списків u (по одному на експеримент).
    :param factor: Множник для u (1.0 — звичайна серія, 2.0 — подвоєна, п. 4).
    :return: Список кортежів (b0, b1) по кожному експерименту.
    """
    results = []
    for us in noises:
        ys = observed_y(xs, [factor * u for u in us], beta1, beta2)
        results.append(ols(xs, ys))
    return results


def theory(xs, sigma):
    """
    Теоретичні характеристики оцінок при фіксованих x.

    Sxx = sum (x_i - x_сер)^2;
    sd(b1) = sigma / sqrt(Sxx);
    sd(b0) = sigma * sqrt(1/n + x_сер^2 / Sxx);
    cov(b0, b1) = -sigma^2 * x_сер / Sxx.

    :return: Словник з Sxx, sd_b0, sd_b1, cov, rho.
    """
    n, mx = len(xs), mean(xs)
    sxx = sum((x - mx) ** 2 for x in xs)

    sd_b1 = sigma / math.sqrt(sxx)
    sd_b0 = sigma * math.sqrt(1.0 / n + mx * mx / sxx)
    cov_b = -sigma * sigma * mx / sxx

    return {
        "Sxx": sxx,
        "sd_b0": sd_b0,
        "sd_b1": sd_b1,
        "cov": cov_b,
        "rho": cov_b / (sd_b0 * sd_b1),
    }


def line(width=78):
    """Горизонтальний роздільник таблиці."""
    return "-" * width


def table_observations(xs, us, ys, beta1, beta2):
    """Таблиця 1: вихідні дані одного експерименту."""
    rows = [
        line(),
        "ТАБЛИЦЯ 1. Дані першого експерименту",
        line(),
        "%4s | %12s | %12s | %8s | %8s" % ("X", "u", "Y", "beta1", "beta2"),
        line(),
    ]
    for x, u, y in zip(xs, us, ys):
        rows.append("%4d | %12.5f | %12.5f | %8.2f | %8.2f"
                    % (x, u, y, beta1, beta2))
    rows.append(line())
    return "\n".join(rows)


def table_experiments(title, results, true_b0, true_b1, model):
    """Таблиця 2: оцінки по всіх експериментах + середнє та ст. відхилення."""
    b0_list = [b0 for b0, _ in results]
    b1_list = [b1 for _, b1 in results]

    rows = [
        line(),
        title,
        line(),
        "%12s | %14s | %14s" % ("Експеримент", "b0", "b1"),
        line(),
    ]
    for i, (b0, b1) in enumerate(results, start=1):
        rows.append("%12d | %14.5f | %14.5f" % (i, b0, b1))

    rows += [
        line(),
        "%12s | %14.5f | %14.5f" % ("Середнє", mean(b0_list), mean(b1_list)),
        "%12s | %14.5f | %14.5f" % ("Ст. відх.", stdev(b0_list), stdev(b1_list)),
        line(),
        "%12s | %14.5f | %14.5f" % ("Щире знач.", true_b0, true_b1),
        "%12s | %14.5f | %14.5f" % ("Теор. ст.в.", model["sd_b0"], model["sd_b1"]),
        line(),
    ]
    return "\n".join(rows)


def table_density(beta2, sd_one, sd_two, points=21):
    """
    Таблиця значень щільності f(b1) для першої та другої серій.

    Сітка будується на інтервалі beta2 +- 3 * sd_two, щоб обидві криві
    повністю помістились у таблицю.
    """
    span = 3.0 * sd_two
    step = 2.0 * span / (points - 1)

    rows = [
        line(),
        "ЩІЛЬНІСТЬ РОЗПОДІЛУ b1",
        line(),
        "%10s | %14s | %14s" % ("b1", "f(b1), серія 1", "f(b1), серія 2"),
        line(),
    ]
    for i in range(points):
        b1 = beta2 - span + i * step
        rows.append("%10.4f | %14.5f | %14.5f"
                    % (b1, normal_pdf(b1, beta2, sd_one),
                       normal_pdf(b1, beta2, sd_two)))
    rows.append(line())
    return "\n".join(rows)


def conclusions(beta1, beta2, one, two):
    """Текстові висновки."""
    return "\n".join([
        line(),
        "ВИСНОВКИ",
        line(),
        "1. Незміщеність: E(b0) = %.2f, E(b1) = %.2f незалежно від sigma."
        % (beta1, beta2),
        "   Середні по серії експериментів коливаються навколо щирих значень.",
        "2. Оцінки b0 та b1 — випадкові величини: жоден окремий експеримент",
        "   не дає точно beta1 і beta2, бо y містить випадкову складову u.",
        "3. Точність: sd(b1) = sigma / sqrt(Sxx) — зростає зі зменшенням шуму,",
        "   збільшенням кількості спостережень та розкиду значень x.",
        "4. Подвоєння u: sd(b1) %.5f -> %.5f (у 2 рази), дисперсія — у 4 рази."
        % (one["sd_b1"], two["sd_b1"]),
        "   Центр розподілу не зсувається: незміщеність не те саме, що точність.",
        "5. Нормальність: b0 і b1 — лінійні комбінації нормальних u, тому також",
        "   розподілені нормально при будь-якому обсязі вибірки.",
        "6. Кореляція оцінок: rho(b0, b1) = %.4f — лінія регресії 'гойдається'"
        % one["rho"],
        "   навколо точки (x_сер, y_сер).",
        line(),
    ])


def build_report(params, xs, first_us, first_ys, res_one, res_two, one, two):
    """Збирає повний текст звіту."""
    header = [
        "=" * 78,
        "РЕЗУЛЬТАТИ ВИКОНАННЯ ЛАБОРАТОРНОЇ РОБОТИ № 5",
        "Дисципліна: Ймовірнісні основи програмної інженерії",
        "Тема: Експеримент по методу Монте-Карло",
        "=" * 78,
        "Модель: y = %.2f + %.2f * x + u,  u ~ N(0, %.2f^2)"
        % (params["beta1"], params["beta2"], params["sigma"]),
        "Спостережень: n = %d (x = 1..%d),  Sxx = %.1f"
        % (params["n"], params["n"], one["Sxx"]),
        "Експериментів: %d,  зерно генератора: %d"
        % (params["experiments"], params["seed"]),
        "=" * 78,
        "",
    ]

    blocks = [
        table_observations(xs, first_us, first_ys,
                           params["beta1"], params["beta2"]),
        table_experiments("ТАБЛИЦЯ 2. Серія 1: звичайні значення u (sigma = %.2f)"
                          % params["sigma"],
                          res_one, params["beta1"], params["beta2"], one),
        table_experiments("ТАБЛИЦЯ 3. Серія 2: подвоєні значення u (sigma = %.2f)"
                          % (params["sigma"] * params["factor"]),
                          res_two, params["beta1"], params["beta2"], two),
        table_density(params["beta2"], one["sd_b1"], two["sd_b1"]),
        conclusions(params["beta1"], params["beta2"], one, two),
    ]

    return "\n".join(header) + "\n\n".join(blocks) + "\n"


def plot_density(beta2, one, two, results_one, results_two, save_dir):
    """
    Будує графіки щільності f(b1) для обох серій (п. 5 завдання).

    Якщо matplotlib недоступний, графіки просто не будуються —
    програма лишається повністю працездатною без сторонніх бібліотек.

    :return: Шлях до збереженого PNG або None.
    """
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
    except ImportError:
        print("Попередження: matplotlib не встановлено, графіки пропущено.")
        return None

    span = 3.5 * two["sd_b1"]
    points = 400
    step = 2.0 * span / points
    xs = [beta2 - span + i * step for i in range(points + 1)]

    fig, ax = plt.subplots(figsize=(10, 5.5))
    for model, color, label in (
            (one, "#2878B5", "серія 1: sd(b1) = %.5f" % one["sd_b1"]),
            (two, "#C82423", "серія 2: sd(b1) = %.5f" % two["sd_b1"])):
        ys = [normal_pdf(x, beta2, model["sd_b1"]) for x in xs]
        ax.plot(xs, ys, color=color, linewidth=2, label=label)

    # Емпіричні оцінки b1 показуємо як вертикальні штрихи біля осі
    for results, color in ((results_one, "#2878B5"), (results_two, "#C82423")):
        ax.plot([b1 for _, b1 in results], [0] * len(results),
                "|", color=color, markersize=12, alpha=0.8)

    ax.axvline(beta2, color="#9C9C9C", linestyle="--", linewidth=1.2,
               label="щире beta2 = %.2f" % beta2)
    ax.set_title("Щільність розподілу оцінки b1", fontsize=13, fontweight="bold")
    ax.set_xlabel("b1")
    ax.set_ylabel("f(b1)")
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.grid(linestyle="--", linewidth=0.6, alpha=0.5)
    ax.set_axisbelow(True)
    ax.legend(fontsize=9)
    plt.tight_layout()

    if not os.path.isdir(save_dir):
        os.makedirs(save_dir)
    out_path = os.path.join(save_dir, "density_b1.png")
    plt.savefig(out_path, dpi=150, bbox_inches="tight", facecolor="white")
    plt.close(fig)

    print("[ГРАФІК] Збережено: '%s'" % out_path)
    return out_path


def solve_task(input_file):
    """
    Головна функція: читає параметри, проганяє обидві серії експериментів,
    друкує звіт, зберігає його у вихідний файл та будує графік.
    """
    params = read_params(input_file)

    xs = list(range(1, params["n"] + 1))
    rnd = random.Random(params["seed"])

    # Один і той самий набір збурень використовується у двох серіях:
    # у другій він просто множиться на factor — це робить порівняння чистим.
    noises = [generate_noise(params["n"], params["sigma"], rnd)
              for _ in range(params["experiments"])]

    res_one = run_series(xs, noises, params["beta1"], params["beta2"])
    res_two = run_series(xs, noises, params["beta1"], params["beta2"],
                         params["factor"])

    one = theory(xs, params["sigma"])
    two = theory(xs, params["sigma"] * params["factor"])

    first_ys = observed_y(xs, noises[0], params["beta1"], params["beta2"])
    report = build_report(params, xs, noises[0], first_ys,
                          res_one, res_two, one, two)
    print(report)

    out_file = output_path(input_file)
    with open(out_file, "w", encoding="utf-8") as file:
        file.write(report)

    plot_density(params["beta2"], one, two, res_one, res_two,
                 os.path.join(os.path.dirname(os.path.abspath(__file__)), "images"))

    print("[УСПІШНО] Звіт збережено у файл: '%s'." % out_file)


if __name__ == "__main__":
    if len(sys.argv) != 2:
        print("Використання: python lab5.py <назва_вхідного_файлу>")
        sys.exit(1)
    solve_task(sys.argv[1])
