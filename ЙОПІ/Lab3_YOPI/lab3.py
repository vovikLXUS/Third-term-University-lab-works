import math
import os
import sys
from typing import Dict, List, Optional, Tuple


def read_input_data(filepath: str) -> Tuple[int, List[int]]:
    """
    Зчитує вхідні дані з текстового файлу заданого формату.

    Перший рядок містить число M — розмір вибірки (кількість спостережень).
    Наступні M рядків містять спостереження (ідентифікатори переглянутих фільмів).

    :param filepath: Шлях до вхідного текстового файлу.
    :return: Кортеж (M, список спостережень).
    """
    if not os.path.exists(filepath):
        raise FileNotFoundError(f"Вхідний файл не знайдено за шляхом: {filepath}")

    with open(filepath, "r", encoding="utf-8") as file:
        lines = [line.strip() for line in file if line.strip()]

    if not lines:
        raise ValueError(f"Файл {filepath} порожній.")

    try:
        m = int(lines[0])
    except ValueError as exc:
        raise ValueError(f"Перший рядок повинен містити ціле число M: {lines[0]}") from exc

    data: List[int] = []
    for line in lines[1:]:
        try:
            data.append(int(line))
        except ValueError:
            # Якщо раптом подано число з плаваючою крапкою або інший формат
            data.append(int(float(line)))

    if len(data) < m:
        print(f"Попередження: у файлі очікувалось {m} записів, але зчитано лише {len(data)}.")
    elif len(data) > m:
        # Обмежуємося першими M записами відповідно до специфікації M+1 рядків
        data = data[:m]

    return len(data), data


def build_frequency_table(
    data: List[int]
) -> Tuple[Dict[int, int], Dict[int, float], Dict[int, int], Dict[int, float]]:
    """
    Будує статистичний ряд розподілу:
    - абсолютні частоти n_i;
    - відносні частоти w_i = n_i / M;
    - сукупні (накопичені) частоти S_i;
    - сукупні відносні частоти W_i = S_i / M.

    :param data: Вибірка спостережень.
    :return: Кортеж зі словників (frequencies, rel_frequencies, sum_frequencies, sum_rel_frequencies).
    """
    m = len(data)
    if m == 0:
        return {}, {}, {}, {}

    # Підрахунок абсолютних частот
    frequencies: Dict[int, int] = {}
    for value in sorted(data):
        frequencies[value] = frequencies.get(value, 0) + 1

    rel_frequencies: Dict[int, float] = {}
    sum_frequencies: Dict[int, int] = {}
    sum_rel_frequencies: Dict[int, float] = {}

    current_sum = 0
    for value, count in frequencies.items():
        current_sum += count
        rel_frequencies[value] = count / m
        sum_frequencies[value] = current_sum
        sum_rel_frequencies[value] = current_sum / m

    return frequencies, rel_frequencies, sum_frequencies, sum_rel_frequencies


def find_most_frequent_film(frequencies: Dict[int, int]) -> Tuple[List[int], int]:
    """
    Визначає фільм(и), який був переглянутий частіше за інші.

    :param frequencies: Словник частот переглядів для кожного фільму.
    :return: Кортеж-список номерів найпопулярніших фільмів, максимальна кількість переглядів.
    """
    if not frequencies:
        return [], 0

    max_views = max(frequencies.values())
    most_frequent = [film for film, views in frequencies.items() if views == max_views]
    return most_frequent, max_views


def calculate_mode(frequencies: Dict[int, int]) -> List[int]:
    """
    Обчислює моду (Mo) дискретної вибірки

    :param frequencies: Словник частот варіант {варіанта: абсолютна_частота}.
    :return: Список значень моди (порожній [], якщо мода відсутня).
    """
    if not frequencies:
        return []

    max_count = max(frequencies.values())

    # Якщо жоден елемент даних не зустрічається більше одного разу, то дані не мають моди
    if max_count <= 1:
        return []

    # Знаходимо всі варіанти, частота яких дорівнює максимальній
    candidates = sorted([val for val, count in frequencies.items() if count == max_count])

    # Рівно один елемент має найвищу частоту (одномодальний розподіл)
    if len(candidates) == 1:
        return candidates

    # Декілька елементів мають однакову максимальну частоту (полімодальний / бімодальний розподіл)
    # len(candidates) > 1
    return candidates


def calculate_median(data: List[int]) -> float:
    """
    Обчислює медіану (Me) варіаційного ряду.

    :param data: Вибірка спостережень.
    :return: Значення медіани.
    """
    n = len(data)
    if n == 0:
        return 0.0

    sorted_data = sorted(data)
    mid = n // 2
    if n % 2 == 1:
        return float(sorted_data[mid])
    return (sorted_data[mid - 1] + sorted_data[mid]) / 2.0


def calculate_mean(data: List[int]) -> float:
    """
    Обчислює вибіркове середнє арифметичне (X_mean).

    :param data: Вибірка спостережень.
    :return: Середнє арифметичне.
    """
    if not data:
        return 0.0
    return sum(data) / len(data)


def calculate_variance(data: List[int], ddof: int = 0) -> float:
    """
    Обчислює дисперсію розподілу.

    :param data: Вибірка спостережень.
    :param ddof: Ступені свободи (0 — вибіркова/статистична дисперсія D_B,
                 1 — виправлена вибіркова дисперсія s^2).
    :return: Дисперсія.
    """
    n = len(data)
    if n <= ddof:
        return 0.0

    mean_val = calculate_mean(data)
    sum_sq_diff = sum((x - mean_val) ** 2 for x in data)
    return sum_sq_diff / (n - ddof)


def calculate_std_dev(data: List[int], ddof: int = 0) -> float:
    """
    Обчислює середнє квадратичне (стандартне) відхилення (sigma).

    :param data: Вибірка спостережень.
    :param ddof: Ступені свободи (0 — sigma_B, 1 — виправлене s).
    :return: Середнє квадратичне відхилення.
    """
    return math.sqrt(calculate_variance(data, ddof=ddof))


def calculate_skewness(data: List[int]) -> float:
    """
    Обчислює вибірковий коефіцієнт асиметрії (As).

    :param data: Вибірка спостережень.
    :return: Коефіцієнт асиметрії Пірсона / Фішера.
    """
    n = len(data)
    if n < 3:
        return 0.0

    mean_val = calculate_mean(data)
    std_pop = calculate_std_dev(data, ddof=0)
    if std_pop == 0.0:
        return 0.0

    m3 = sum((x - mean_val) ** 3 for x in data) / n
    return m3 / (std_pop ** 3)


def generate_matplotlib_histogram(
    input_path: str,
    m: int,
    data: List[int],
    frequencies: Dict[int, int],
    skewness: float,
) -> Optional[str]:
    """
    Малі вибірки (≤ 20 унікальних значень) — дискретні стовпчики.
    Великі — інтервальна гістограма за правилом Стерджеса.
    Файл зберігається у підкаталозі test/ поряд зі вхідним файлом.
    """
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        import matplotlib.ticker as mticker
    except ImportError:
        print("Попередження: matplotlib не встановлено.")
        return None

    save_dir = os.path.join(os.path.dirname(os.path.abspath(input_path)), "images")
    os.makedirs(save_dir, exist_ok=True)
    base = os.path.splitext(os.path.basename(input_path))[0]
    out_path = os.path.join(save_dir, f"histogram_{base}.png")

    fig, ax = plt.subplots(figsize=(12, 6))
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)

    if len(frequencies) <= 20:
        films = sorted(frequencies.keys())
        counts = [frequencies[f] for f in films]

        ax.bar(range(len(films)), counts, color="#2878B5", width=0.6)
        for xi, cnt in enumerate(counts):
            ax.text(xi, cnt + 0.03 * max(counts), str(cnt),
                    ha="center", va="bottom", fontsize=11, fontweight="bold")

        ax.set_xticks(range(len(films)))
        ax.set_xticklabels([f"Фільм {f}" for f in films], fontsize=10)
        ax.set_xlabel("Ідентифікатор фільму", fontsize=12)
        ax.set_ylabel("Частота ($n_i$)", fontsize=12)
        ax.set_ylim(0, max(counts) * 1.22)
        ax.set_title(f"Гістограма розподілу переглядів фільмів  (M = {m})",
                     fontsize=13, fontweight="bold")
    else:
        k = round(1 + math.log2(m))
        d_min, d_max = min(data), max(data)
        h = (d_max - d_min) / k

        counts_iv = [0] * k
        for val in data:
            counts_iv[min(int((val - d_min) / h), k - 1)] += 1

        edges = [d_min + i * h for i in range(k + 1)]
        centers = [d_min + (i + 0.5) * h for i in range(k)]
        bar_color = "#2878B5" if m <= 100 else "#3CB371"

        ax.bar(centers, counts_iv, width=h * 0.9, color=bar_color, edgecolor="white")
        for c, cnt in zip(centers, counts_iv):
            ax.text(c, cnt + 0.01 * max(counts_iv), str(cnt),
                    ha="center", va="bottom", fontsize=10, fontweight="bold")

        ax.set_xticks(edges)
        if d_max >= 10_000:
            ax.xaxis.set_major_formatter(
                mticker.FuncFormatter(lambda x, _: f"{int(x):,}".replace(",", " "))
            )
        ax.tick_params(axis="x", labelsize=9)
        ax.set_xlim(d_min - h * 0.3, d_max + h * 0.3)
        ax.set_ylim(0, max(counts_iv) * 1.15)
        ax.set_xlabel(f"Ідентифікатор фільму  (k = {k} інтервалів)", fontsize=12)
        ax.set_ylabel("Частота в інтервалі", fontsize=12)
        ax.set_title(
            f"Інтервальна гістограма розподілу переглядів фільмів  (M = {m})",
            fontsize=13, fontweight="bold")

    ax.yaxis.set_major_locator(mticker.MaxNLocator(integer=True))
    ax.grid(axis="y", linestyle="--", linewidth=0.6, alpha=0.5)
    ax.set_axisbelow(True)

    plt.tight_layout()
    plt.savefig(out_path, dpi=150, bbox_inches="tight", facecolor="white")
    plt.close(fig)
    print(f"[ГІСТОГРАМА] PNG збережено: '{out_path}'")
    return out_path


def format_report_text(
    input_file: str,
    m: int,
    data: List[int],
    frequencies: Dict[int, int],
    rel_frequencies: Dict[int, float],
    cum_frequencies: Dict[int, int],
    cum_rel_frequencies: Dict[int, float],
    most_frequent_films: List[int],
    max_views: int,
    mode_values: List[int],
    median_val: float,
    mean_val: float,
    var_biased: float,
    var_unbiased: float,
    std_biased: float,
    std_unbiased: float,
) -> str:
    """
    Форматує результати виконання лабораторної роботи у структурований звіт.
    """
    films_str = ", ".join(f"Фільм {f}" for f in most_frequent_films)
    modes_str = ", ".join(str(m_val) for m_val in mode_values) if mode_values else "відсутня (жоден елемент не зустрічається більше одного разу)"

    lines: List[str] = [
        "=" * 76,
        "РЕЗУЛЬТАТИ ВИКОНАННЯ ЛАБОРАТОРНОЇ РОБОТИ № 3",
        "Дисципліна: Ймовірнісні основи програмної інженерії",
        "Тема: Центральні тенденції та міра дисперсії",
        "=" * 76,
        f"Вхідний файл: {input_file}",
        f"Розмір вибірки (M): {m}",
        f"Варіаційний ряд: {sorted(data)}",
        "-" * 76,
        "1. ТАБЛИЦЯ ЧАСТОТ ТА СУКУПНИХ ЧАСТОТ:",
        f"{'Варіанта (Фільм)':<18} | {'Частота (n_i)':<14} | {'Відносна (w_i)':<14} | {'Сукупна (S_i)':<14} | {'Сукупна відн. (W_i)':<18}",
        "-" * 84
    ]

    for val in sorted(frequencies.keys()):
        lines.append(
            f"Фільм {val:<12} | {frequencies[val]:<14} | {rel_frequencies[val]:<14.4f} | "
            f"{cum_frequencies[val]:<14} | {cum_rel_frequencies[val]:<18.4f}"
        )

    lines.extend([
        "-" * 84,
        f"Всього переглядів: {sum(frequencies.values())}",
        f"Найчастіше переглянутий фільм: {films_str} ({max_views} переглядів)",
        "-" * 76,
        "2. МІРИ ЦЕНТРАЛЬНОЇ ТЕНДЕНЦІЇ:",
        f"   - Мода вибірки (Mo): {modes_str}",
        f"   - Медіана вибірки (Me): {median_val:.4f}",
        f"   - Вибіркове середнє арифметичне (X_mean): {mean_val:.4f}",
        "-" * 76,
        "3. МІРИ ДИСПЕРСІЇ:",
        f"   - Вибіркова дисперсія D_B: {var_biased:.4f}",
        f"   - Виправлена вибіркова дисперсія s^2:    {var_unbiased:.4f}",
        f"   - Середнє квадратичне відхилення sigma_B: {std_biased:.4f}",
        f"   - Виправлене стандартне відхилення s:    {std_unbiased:.4f}",
        "=" * 76
    ])

    return "\n".join(lines)


def solve_tasks(input_path: Optional[str] = None) -> None:
    """
    Головна функція розв'язання завдань лабораторної роботи.

    Зчитує дані з файлу, обчислює всі статистичні характеристики,
    формує гістограму та висновок, виводить результати у консоль
    та зберігає у вихідні файли відповідно до специфікації "чорного ящику".
    """
    # 1. Визначення вхідного файлу
    if input_path is None:
        if len(sys.argv) > 1:
            arg = sys.argv[1].strip()
            if arg in ("--all", "-a", "all"):
                script_dir = os.path.dirname(os.path.abspath(__file__))
                for fname in ("input_10.txt", "input_100.txt", "input_1000.txt"):
                    target = os.path.join(script_dir, fname) if not os.path.exists(fname) else fname
                    if os.path.exists(target):
                        solve_tasks(target)
                return
            input_path = arg
        else:
            default_candidate = "input_10.txt"
            script_dir = os.path.dirname(os.path.abspath(__file__))
            candidate_path = os.path.join(script_dir, default_candidate)
            if os.path.exists(candidate_path):
                input_path = candidate_path
            elif os.path.exists(default_candidate):
                input_path = default_candidate
            else:
                input_path = "input_10.txt"

    # 2. Зчитування даних
    m, data = read_input_data(input_path)

    # 3. Обчислення частот та сукупних частот
    freq, rel_freq, cum_freq, cum_rel_freq = build_frequency_table(data)

    # 4. Визначення фільму з найбільшою кількістю переглядів
    most_watched, max_views = find_most_frequent_film(freq)

    # 5. Обчислення моди та медіани
    mode_vals = calculate_mode(freq)
    median_val = calculate_median(data)

    # 6. Обчислення середнього, дисперсії та СКВ
    mean_val = calculate_mean(data)
    var_biased = calculate_variance(data, ddof=0)
    var_unbiased = calculate_variance(data, ddof=1) if m > 1 else var_biased
    std_biased = calculate_std_dev(data, ddof=0)
    std_unbiased = calculate_std_dev(data, ddof=1) if m > 1 else std_biased

    # 7. Побудова matplotlib PNG-гістограми
    skewness = calculate_skewness(data)
    generate_matplotlib_histogram(
        input_path=input_path,
        m=m,
        data=data,
        frequencies=freq,
        skewness=skewness,
    )

    # 8. Форматування звіту
    report = format_report_text(
        input_file=input_path,
        m=m,
        data=data,
        frequencies=freq,
        rel_frequencies=rel_freq,
        cum_frequencies=cum_freq,
        cum_rel_frequencies=cum_rel_freq,
        most_frequent_films=most_watched,
        max_views=max_views,
        mode_values=mode_vals,
        median_val=median_val,
        mean_val=mean_val,
        var_biased=var_biased,
        var_unbiased=var_unbiased,
        std_biased=std_biased,
        std_unbiased=std_unbiased,
    )

    # 10. Запис у вихідний файл (чорний ящик)
    input_dir = os.path.dirname(input_path)
    base_name = os.path.splitext(os.path.basename(input_path))[0]

    output_filename = f"output_{base_name.replace('input_', '')}.txt" if "input" in base_name else f"output_{base_name}.txt"
    primary_out_path = os.path.join(input_dir, output_filename) if input_dir else output_filename
    standard_out_path = os.path.join(input_dir, "output.txt") if input_dir else "output.txt"

    with open(primary_out_path, "w", encoding="utf-8") as f_out:
        f_out.write(report)

    with open(standard_out_path, "w", encoding="utf-8") as f_out:
        f_out.write(report)

    # 11. Виведення у консоль у стилі Lab 2
    print(report)
    print(f"\n[УСПІШНО] Результати збережено у файли: '{primary_out_path}' та '{standard_out_path}'.")


if __name__ == "__main__":
    solve_tasks()
