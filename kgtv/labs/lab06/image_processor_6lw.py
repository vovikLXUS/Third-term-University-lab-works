"""
Лабораторна робота №6 — оцінка якості фільтрації зображень.

Потрібні лише numpy та Pillow:
    pip install numpy pillow
Запуск:
    python image_processor_6lw.py

Завдання (практикум, с. 96):
  1. набір із 9 зображень 128x128 *.bmp: без шуму, адитивний шум двох дисперсій,
     імпульсний шум, просторово-нестаціонарний шум (дисперсія залежить від
     яскравості та від просторових координат);
  2. не менше 3 лінійних і 7 нелінійних фільтрів, застосованих до f0, та
     спотворення, яке вносить сам фільтр;
  3. ті самі фільтри для решти зображень і якість фільтрації кожного з них.
Границі зображення не обробляються — умова завдання це дозволяє.
"""

import os
import numpy as np
from PIL import Image
from numpy.lib.stride_tricks import sliding_window_view


SIZE = 128          # розмір тестового зображення, пікселів
BORDER = 3          # найбільший радіус апертури: смуга, яку не обробляємо
SEED = 8            # варіант 8 — фіксуємо генератор, щоб набір був відтворюваним


# 1. ЗАВАНТАЖЕННЯ І ЗБЕРЕЖЕННЯ
def load_gray(path, size=SIZE):
    """Читає зображення, переводить у відтінки сірого і стискає до size x size."""
    img = Image.open(path)
    if img.mode in ("RGBA", "LA", "P"):
        img = img.convert("RGBA")
        white = Image.new("RGB", img.size, (255, 255, 255))
        white.paste(img, mask=img.split()[3])
        img = white
    img = img.convert("L").resize((size, size), Image.LANCZOS)
    return np.array(img, dtype=np.uint8)


def save_gray(array, path):
    """Зберігає 8-бітне зображення, створюючи теку за потреби."""
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    Image.fromarray(array, mode="L").save(path)


def to_uint8(array):
    """Округлення з обрізанням у діапазон 0..255."""
    return np.rint(np.clip(array, 0, 255)).astype(np.uint8)


# 2. МОДЕЛІ ШУМУ
def noise_additive(img, var, rng):
    """Адитивний шум: I + N(0, var). Дисперсія однакова для всього кадру."""
    return to_uint8(img + rng.normal(0, np.sqrt(var), img.shape))


def noise_impulse(img, p, rng):
    """Імпульсний шум «сіль і перець»: з імовірністю p піксель стає 255 або 0."""
    out = img.copy()
    choice = rng.random(img.shape)
    out[choice < p / 2] = 255                       # сіль
    out[(choice >= p / 2) & (choice < p)] = 0       # перець
    return out


def noise_by_brightness(img, alpha, rng):
    """
    Просторово-нестаціонарний шум, дисперсія якого залежить від яскравості:
    sigma^2(x, y) = alpha * I(x, y). У темних ділянках шуму майже немає.
    """
    sigma = np.sqrt(alpha * img.astype(np.float64))
    return to_uint8(img + rng.normal(0, 1, img.shape) * sigma)


def noise_by_coords(img, rng, a=0.0, b=0.0, c=0.0, quad=False):
    """
    Просторово-нестаціонарний шум, дисперсія якого є функцією координат:
    sigma^2(x, y) = a*x + b*y + c  або  sigma^2(x, y) = a*x^2 + b*y^2 + c.
    Координати беремо відносні (0..1), щоб коефіцієнти не залежали від розміру.
    """
    height, width = img.shape
    y, x = np.mgrid[0:height, 0:width] / max(height - 1, 1)
    var = a * (x ** 2 if quad else x) + b * (y ** 2 if quad else y) + c
    sigma = np.sqrt(np.clip(var, 0, None))
    return to_uint8(img + rng.normal(0, 1, img.shape) * sigma)


def build_test_set(src, folder, size=SIZE):
    """
    Завдання 1: будує набір image1.bmp ... image9.bmp розміром size x size.
    image1 — еталон f0 без шуму, далі по два зображення на кожен тип шуму.
    """
    rng = np.random.default_rng(SEED)
    f0 = load_gray(src, size)

    images = [
        ("image1", "0 — без шуму (еталон f0)", f0),
        ("image2", "1 — адитивний, sigma^2 = 100", noise_additive(f0, 100, rng)),
        ("image3", "2 — адитивний, sigma^2 = 625", noise_additive(f0, 625, rng)),
        ("image4", "3 — імпульсний, p = 0.05", noise_impulse(f0, 0.05, rng)),
        ("image5", "4 — імпульсний, p = 0.15", noise_impulse(f0, 0.15, rng)),
        ("image6", "5 — від яскравості, alpha = 0.5", noise_by_brightness(f0, 0.5, rng)),
        ("image7", "6 — від яскравості, alpha = 2.0", noise_by_brightness(f0, 2.0, rng)),
        ("image8", "7 — від координат, лінійна sigma^2 = 600x + 300y + 4",
         noise_by_coords(f0, rng, a=600, b=300, c=4)),
        ("image9", "8 — від координат, квадратична sigma^2 = 900x^2 + 900y^2 + 4",
         noise_by_coords(f0, rng, a=900, b=900, c=4, quad=True)),
    ]

    os.makedirs(folder, exist_ok=True)
    for name, note, array in images:
        save_gray(array, os.path.join(folder, f"{name}.bmp"))
        print(f"  {name}.bmp  —  зображення № {note}")
    return images


def load_test_set(folder):
    """Читає набір image1.bmp ... image9.bmp з теки."""
    names = [f"image{number}" for number in range(1, 10)]
    return [(name, np.array(Image.open(os.path.join(folder, name + ".bmp")).convert("L")))
            for name in names]


# 3. РОБОЧЕ ВІКНО (АПЕРТУРА)
def windows(img, size):
    """
    Усі апертури size x size у вигляді масиву
    (height - size + 1, width - size + 1, size * size).
    Це основа всіх фільтрів: далі з кожного набору значень беремо середнє,
    медіану, мінімум тощо.
    """
    stack = sliding_window_view(img.astype(np.float64), (size, size))
    return stack.reshape(stack.shape[0], stack.shape[1], size * size)


def apply_filter(img, size, reduce):
    """
    Застосовує до зображення операцію reduce над апертурою size x size.
    Смуга шириною size // 2 по краях лишається без змін — границі не обробляємо.
    """
    radius = size // 2
    out = img.astype(np.float64).copy()
    out[radius:-radius, radius:-radius] = reduce(windows(img, size))
    return to_uint8(out)


# 4. ЛІНІЙНІ ФІЛЬТРИ
def mean_filter(img, size):
    """Усереднювальний фільтр: усі коефіцієнти маски однакові (1 / size^2)."""
    return apply_filter(img, size, lambda w: w.mean(axis=-1))


def gauss_kernel(size, sigma):
    """Маска Гаусса: вага пікселя спадає з відстанню від центра."""
    axis = np.arange(size) - size // 2
    y, x = np.meshgrid(axis, axis, indexing="ij")
    kernel = np.exp(-(x ** 2 + y ** 2) / (2 * sigma ** 2))
    return (kernel / kernel.sum()).ravel()


def gauss_filter(img, size=5, sigma=1.0):
    """Фільтр Гаусса — зважене згладжування, яке краще зберігає краї."""
    kernel = gauss_kernel(size, sigma)
    return apply_filter(img, size, lambda w: (w * kernel).sum(axis=-1))


# 5. НЕЛІНІЙНІ (РАНГОВІ) ФІЛЬТРИ
def median_filter(img, size):
    """Медіанний фільтр: піксель замінюється медіаною апертури."""
    return apply_filter(img, size, lambda w: np.median(w, axis=-1))


def weighted_median_filter(img):
    """
    Зважений медіанний фільтр 3x3 з вагами
        1 2 1
        2 3 2
        1 2 1
    Вага — це кількість повторень значення у наборі, з якого беруть медіану,
    тому центральний піксель впливає сильніше за кутові.
    """
    weights = np.array([1, 2, 1, 2, 3, 2, 1, 2, 1])
    return apply_filter(img, 3,
                        lambda w: np.median(np.repeat(w, weights, axis=-1), axis=-1))


def min_filter(img, size=3):
    """Фільтр мінімуму: прибирає світлі викиди («сіль»), затемнює зображення."""
    return apply_filter(img, size, lambda w: w.min(axis=-1))


def max_filter(img, size=3):
    """Фільтр максимуму: прибирає темні викиди («перець»), світлішає зображення."""
    return apply_filter(img, size, lambda w: w.max(axis=-1))


def midrange_filter(img, size=3):
    """Фільтр середини діапазону: (min + max) / 2."""
    return apply_filter(img, size, lambda w: (w.min(axis=-1) + w.max(axis=-1)) / 2)


def alpha_trimmed_filter(img, size=5, drop=2):
    """
    Фільтр усіченого середнього: значення апертури сортуються, з обох кінців
    відкидається drop штук (викиди), а решта усереднюється. Проміжний варіант
    між усереднювальним і медіанним фільтрами.
    """
    def reduce(w):
        return np.sort(w, axis=-1)[..., drop:-drop].mean(axis=-1)
    return apply_filter(img, size, reduce)


def knn_filter(img, size=5, k=9):
    """
    Фільтр k найближчих сусідів: усереднюються лише ті k пікселів апертури,
    яскравість яких найменше відрізняється від центрального. Такий вибір
    не дає усереднювати через межу об'єкта, тому краї не розмиваються.
    """
    def reduce(w):
        center = w[..., w.shape[-1] // 2]
        order = np.argsort(np.abs(w - center[..., None]), axis=-1)[..., :k]
        return np.take_along_axis(w, order, axis=-1).mean(axis=-1)
    return apply_filter(img, size, reduce)


def sigma_filter(img, size=5, factor=2.0):
    """
    Сигма-фільтр: усереднюються лише ті сусіди, що не виходять за межі
    center +- factor * sigma (sigma — стандартне відхилення апертури),
    тому різкі викиди у середнє не потрапляють.
    """
    def reduce(w):
        center = w[..., w.shape[-1] // 2][..., None]
        limit = factor * w.std(axis=-1)[..., None]
        near = np.abs(w - center) <= limit
        count = near.sum(axis=-1)
        total = np.where(near, w, 0).sum(axis=-1)
        return np.where(count > 0, total / np.maximum(count, 1), center[..., 0])
    return apply_filter(img, size, reduce)


# 6. АДАПТИВНИЙ МЕДІАННИЙ ФІЛЬТР
def adaptive_median_filter(img, max_size=7):
    """
    Адаптивний медіанний фільтр: розмір апертури зростає 3 -> 5 -> 7, поки
    медіана сама не перестане бути викидом (zmin < zmed < zmax). Після цього
    центральний піксель лишається без змін, якщо він не викид, інакше
    береться медіана. Деталі зберігаються краще, ніж у медіанного фільтра.
    """
    radius = max_size // 2
    out = img.astype(np.float64).copy()
    center = img[radius:-radius, radius:-radius].astype(np.float64)

    done = np.zeros(center.shape, dtype=bool)
    result = center.copy()
    median = center.copy()

    for size in range(3, max_size + 1, 2):
        shift = radius - size // 2
        rows, cols = center.shape
        w = windows(img, size)[shift:shift + rows, shift:shift + cols]

        low, median, high = w.min(axis=-1), np.median(w, axis=-1), w.max(axis=-1)
        good = (low < median) & (median < high) & ~done     # медіана не викид
        keep = (low < center) & (center < high)             # сам піксель не викид
        result[good] = np.where(keep, center, median)[good]
        done |= good

    result[~done] = median[~done]       # апертура вичерпана — беремо медіану
    out[radius:-radius, radius:-radius] = result
    return to_uint8(out)


# 7. РЕЄСТР ФІЛЬТРІВ: 3 лінійних і 10 нелінійних
FILTERS = [
    ("mean3",     "лінійний",   "усереднювальний 3x3",      lambda i: mean_filter(i, 3)),
    ("mean5",     "лінійний",   "усереднювальний 5x5",      lambda i: mean_filter(i, 5)),
    ("gauss5",    "лінійний",   "Гаусса 5x5, sigma = 1",    lambda i: gauss_filter(i, 5, 1.0)),
    ("median3",   "нелінійний", "медіанний 3x3",            lambda i: median_filter(i, 3)),
    ("median5",   "нелінійний", "медіанний 5x5",            lambda i: median_filter(i, 5)),
    ("wmedian3",  "нелінійний", "зважений медіанний 3x3",   weighted_median_filter),
    ("min3",      "нелінійний", "мінімуму 3x3",             min_filter),
    ("max3",      "нелінійний", "максимуму 3x3",            max_filter),
    ("midrange3", "нелінійний", "середини діапазону 3x3",   midrange_filter),
    ("alpha5",    "нелінійний", "усіченого середнього 5x5", alpha_trimmed_filter),
    ("knn5",      "нелінійний", "k найближчих сусідів 5x5", knn_filter),
    ("sigma5",    "нелінійний", "сигма-фільтр 5x5",         sigma_filter),
    ("amedian7",  "нелінійний", "адаптивний медіанний 7x7", adaptive_median_filter),
]


# 8. ПОКАЗНИК ЯКОСТІ
def eps2(first, second, border=BORDER):
    """
    Величина спотворення
        eps^2 = 1 / (N * M) * sum |g(i, j) - f(i, j)|^2.
    Смугу шириною border по краях пропускаємо, бо границі не фільтруються;
    область однакова для всіх фільтрів, тому числа можна порівнювати між собою.
    """
    a = first[border:-border, border:-border].astype(np.float64)
    b = second[border:-border, border:-border].astype(np.float64)
    return float(((a - b) ** 2).mean())


def table(head, rows, width=12):
    """Друкує таблицю: перший стовпець — назва, решта — числа."""
    print("  " + str(head[0]).ljust(26) + "".join(str(name).rjust(width) for name in head[1:]))
    for label, values in rows:
        print("  " + str(label).ljust(26) + "".join(f"{value:>{width}.3f}" for value in values))


def save_csv(path, head, rows):
    """Зберігає таблицю у CSV (розділювач стовпців — «;»)."""
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    with open(path, "w", encoding="utf-8-sig") as file:
        file.write(";".join(head) + "\n")
        for label, values in rows:
            file.write(";".join([str(label)] + [f"{value:.4f}" for value in values]) + "\n")
    print(f"  Збережено: {path}")


# 9. РИСУНКИ
def grid(images, columns, gap=4, back=255):
    """Склеює однакові за розміром зображення у сітку — для оглядових рисунків."""
    height, width = images[0].shape
    rows = (len(images) + columns - 1) // columns
    canvas = np.full((rows * (height + gap) - gap, columns * (width + gap) - gap),
                     back, dtype=np.uint8)
    for number, image in enumerate(images):
        y = (number // columns) * (height + gap)
        x = (number % columns) * (width + gap)
        canvas[y:y + height, x:x + width] = image
    return canvas


# 10. ПУНКТИ МЕНЮ
def ask(text, default=""):
    """Питає значення; порожня відповідь означає значення за замовчуванням."""
    answer = input(f"{text} [{default}]: ").strip()
    return answer or default


def task_build():
    """Пункт 1 (завдання 1): створити набір із 9 тестових зображень."""
    src = ask("Зображення-джерело", "test_images/test_landscape.jpg")
    folder = ask("Тека для набору", "test_set")
    build_test_set(src, folder)
    print(f"  Набір готовий: {folder} (9 файлів *.bmp, {SIZE}x{SIZE})")


def task_noise_level():
    """Пункт 2: зашумленість набору — eps^2 кожного зображення щодо еталона f0."""
    folder = ask("Тека з набором", "test_set")
    images = load_test_set(folder)
    f0 = images[0][1]
    rows = [(f"{name} (№ {number})", [eps2(image, f0)])
            for number, (name, image) in enumerate(images)]
    table(("зображення", "eps^2"), rows)
    print("  Нуль у першому рядку підтверджує, що image1 — це сам еталон f0.")


def task_distortion():
    """Пункт 3 (завдання 2): яке спотворення вносить сам фільтр у чисте f0."""
    folder = ask("Тека з набором", "test_set")
    out = ask("Куди зберегти CSV", "output/distortion.csv")
    f0 = load_test_set(folder)[0][1]

    rows = [(f"{name} ({kind})", [eps2(function(f0), f0)])
            for name, kind, note, function in FILTERS]
    table(("фільтр", "eps^2_A0"), rows)
    save_csv(out, ["фільтр", "eps^2_A0"], rows)
    print("  Чим менше число, тим менше фільтр псує незашумлене зображення.")


def task_quality():
    """
    Пункт 4 (завдання 3): застосувати всі фільтри до всіх зображень набору,
    зберегти результати і оцінити якість фільтрації кожного зображення.
    """
    folder = ask("Тека з набором", "test_set")
    out = ask("Тека для результатів", "output")
    images = load_test_set(folder)
    f0 = images[0][1]

    rows_self, rows_clean = [], []
    for name, kind, note, function in FILTERS:
        self_values, clean_values = [], []
        for image_name, image in images:
            result = function(image)
            save_gray(result, os.path.join(out, image_name, f"{image_name}_{name}.bmp"))
            self_values.append(eps2(result, image))     # g_k проти свого входу f_k
            clean_values.append(eps2(result, f0))       # g_k проти еталона f0
        rows_self.append((name, self_values))
        rows_clean.append((name, clean_values))

    head = ["фільтр"] + [f"img{number}" for number in range(1, 10)]
    print("\n  eps^2 між результатом фільтрації та входом (|g_k - f_k|^2):")
    table(tuple(head), rows_self, width=11)
    print("\n  eps^2 між результатом фільтрації та еталоном f0 (|g_k - f0|^2):")
    table(tuple(head), rows_clean, width=11)

    save_csv(os.path.join(out, "quality_vs_input.csv"), head, rows_self)
    save_csv(os.path.join(out, "quality_vs_f0.csv"), head, rows_clean)
    print(f"  Відфільтровані зображення: {out}/image1 ... image9 "
          f"(по {len(FILTERS)} файлів у кожній теці)")

    print("\n  Найкращий фільтр для кожного зображення (за eps^2 щодо f0):")
    for index, (image_name, _) in enumerate(images):
        best = min(rows_clean, key=lambda row: row[1][index])
        print(f"  {image_name:>8}: {best[0]:<10} eps^2 = {best[1][index]:.3f}")


def task_pictures():
    """Пункт 5: оглядові рисунки — сам набір і сітка результатів фільтрації."""
    folder = ask("Тека з набором", "test_set")
    out = ask("Тека для рисунків", "output")
    which = ask("Для якого зображення сітка результатів", "image5")

    images = load_test_set(folder)
    save_gray(grid([image for _, image in images], 3), os.path.join(out, "test_set.png"))
    print(f"  Збережено: {out}/test_set.png (3x3 — усі дев'ять зображень набору)")

    source = dict(images)[which]
    results = [source] + [function(source) for _, _, _, function in FILTERS]
    save_gray(grid(results, 7), os.path.join(out, f"results_{which}.png"))
    print(f"  Збережено: {out}/results_{which}.png (вхід + {len(FILTERS)} результатів: "
          + ", ".join(name for name, _, _, _ in FILTERS) + ")")


def task_filters_list():
    """Пункт 6: перелік реалізованих фільтрів."""
    linear = [row for row in FILTERS if row[1] == "лінійний"]
    nonlinear = [row for row in FILTERS if row[1] == "нелінійний"]
    print(f"  Лінійних фільтрів: {len(linear)} (за завданням потрібно не менше 3)")
    for name, _, note, _ in linear:
        print(f"    {name:<10} — {note}")
    print(f"  Нелінійних фільтрів: {len(nonlinear)} (за завданням потрібно не менше 7)")
    for name, _, note, _ in nonlinear:
        print(f"    {name:<10} — {note}")


def main():
    tasks = {
        "1": ("Створити набір із 9 тестових зображень (завдання 1)", task_build),
        "2": ("Зашумленість набору: eps^2 кожного зображення щодо f0", task_noise_level),
        "3": ("Спотворення чистого f0 кожним фільтром (завдання 2)", task_distortion),
        "4": ("Якість фільтрації всього набору (завдання 3)", task_quality),
        "5": ("Рисунки: набір і сітка результатів фільтрації", task_pictures),
        "6": ("Перелік реалізованих фільтрів", task_filters_list),
    }

    while True:
        print("\n" + "=" * 60)
        print("  ЛАБОРАТОРНА РОБОТА №6: ОЦІНКА ЯКОСТІ ФІЛЬТРАЦІЇ")
        print("=" * 60)
        for key, (name, _) in tasks.items():
            print(f"  {key}. {name}")
        print("  0. Вихід")

        choice = input("Виберіть пункт: ").strip()
        if choice == "0":
            print("Роботу завершено.")
            break
        if choice in tasks:
            tasks[choice][1]()
        else:
            print("Немає такого пункту.")


if __name__ == "__main__":
    main()
