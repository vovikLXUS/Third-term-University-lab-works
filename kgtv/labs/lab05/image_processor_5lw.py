"""
Лабораторна робота №5, варіант 8 — метод жука (трасування контурів).

Потрібні лише numpy та Pillow:
    pip install numpy pillow
Запуск:
    python image_processor_5lw.py
"""

import os
import numpy as np
from PIL import Image


# Чотири напрямки руху (dy, dx) за годинниковою стрілкою.
# Завдяки такому порядку поворот жука — це просто +1 (праворуч) або -1 (ліворуч).
MOVES = ((-1, 0), (0, 1), (1, 0), (0, -1))   # вгору, праворуч, вниз, ліворуч


# 1. ЗАВАНТАЖЕННЯ І БІНАРИЗАЦІЯ
def load_rgb(path):
    """Читає зображення як масив RGB. Прозорі пікселі стають білими."""
    img = Image.open(path)
    if img.mode in ("RGBA", "LA", "P"):
        img = img.convert("RGBA")
        white = Image.new("RGB", img.size, (255, 255, 255))
        white.paste(img, mask=img.split()[3])
        img = white
    return np.array(img.convert("RGB"), dtype=np.uint8)


def to_gray(rgb):
    """Яскравість Y = 0.299R + 0.587G + 0.114B."""
    r, g, b = rgb[:, :, 0], rgb[:, :, 1], rgb[:, :, 2]
    y = 0.299 * r + 0.587 * g + 0.114 * b
    return np.rint(np.clip(y, 0, 255)).astype(np.uint8)


def otsu(gray):
    """Автоматичний поріг за методом Отсу (максимум міжкласової дисперсії)."""
    hist = np.bincount(gray.ravel(), minlength=256).astype(float)
    total = hist.sum()
    levels = np.arange(256)
    sum_all = (hist * levels).sum()

    best_p, best_var = 0, -1.0
    w_back, sum_back = 0.0, 0.0
    for p in range(256):
        w_back += hist[p]
        w_front = total - w_back
        if w_back == 0 or w_front == 0:
            continue
        sum_back += p * hist[p]
        mean_back = sum_back / w_back
        mean_front = (sum_all - sum_back) / w_front
        var = w_back * w_front * (mean_back - mean_front) ** 2
        if var > best_var:
            best_p, best_var = p, var
    return best_p


def binarize(rgb, p="otsu"):
    """
    Робить з кольорового зображення булеву маску: True = об'єкт, False = фон.
    Піксель належить об'єкту, якщо його яскравість не більша за поріг P.
    """
    gray = to_gray(rgb)
    if p == "otsu":
        p = otsu(gray)
    p = int(p)
    mask = gray <= p
    print(f"  Поріг P = {p}, об'єкт займає {100 * mask.mean():.2f}% зображення")
    return mask, p


# 2. ХІД ЖУКА
def walk(mask, start_y, start_x, turn="left", max_steps=200_000):
    """
    Хід одного жука — основа методу.

    Правило: стоїть на об'єкті — повернути ліворуч, стоїть на фоні — праворуч,
    після повороту зробити крок уперед. Жук бачить лише той піксель, на якому
    стоїть, тому таке правило утримує його на межі об'єкта.

    Повертає список пройдених точок [(y, x), ...] і True, якщо контур замкнувся.
    """
    height, width = mask.shape
    y, x = start_y, start_x
    direction = 1                       # починаємо рухатись праворуч
    start_state = (y, x, direction)     # стан = точка + напрямок
    path = []

    for _ in range(max_steps):
        path.append((y, x))

        if mask[y, x]:                                  # жук на об'єкті
            direction += -1 if turn == "left" else 1
        else:                                           # жук на фоні
            direction += 1 if turn == "left" else -1
        direction %= 4                                  # напрямки замкнені в кільце

        dy, dx = MOVES[direction]
        y, x = y + dy, x + dx

        if not (0 <= y < height and 0 <= x < width):
            return path, False          # об'єкт торкається краю кадру
        if (y, x, direction) == start_state:
            return path, True           # повернулись у стартовий стан — контур замкнений

    return path, False                  # вичерпано ліміт кроків


def find_start(mask, done):
    """
    Шукає, куди посадити наступного жука: перший піксель об'єкта, зліва від
    якого фон (тобто ліва межа ще не обведеної фігури).
    Крайні рядки й стовпці пропускаємо — звідти жук одразу вийде за кадр.
    """
    # піксель об'єкта, зліва від якого фон і який ще не оброблений
    border = mask & ~np.roll(mask, 1, axis=1) & ~done
    border[:, [0, -1]] = False          # крайні стовпці
    border[[0, -1], :] = False          # крайні рядки
    points = np.argwhere(border)        # усі такі пікселі, згори вниз і зліва направо
    if len(points) == 0:
        return None
    y, x = points[0]
    return int(y), int(x)


def fill_object(mask, done, start):
    """Позначає всю фігуру як оброблену (заливка на стеку, 4 сусіди)."""
    height, width = mask.shape
    stack = [start]
    while stack:
        y, x = stack.pop()
        if not (0 <= y < height and 0 <= x < width):
            continue
        if done[y, x] or not mask[y, x]:
            continue
        done[y, x] = True
        stack.extend([(y - 1, x), (y + 1, x), (y, x - 1), (y, x + 1)])


def trace_all(mask, turn="left", max_objects=10, min_length=20):
    """
    Обводить усі об'єкти зображення: знайти фігуру — обійти її жуком —
    позначити обробленою — шукати наступну.

    Повертає список контурів і список (номер, старт, кроки, точки, замкнений).
    """
    done = np.zeros_like(mask)
    contours, info = [], []

    while len(contours) < max_objects:
        start = find_start(mask, done)
        if start is None:
            break

        path, closed = walk(mask, start[0], start[1], turn)
        if not closed:
            # фігура обрізана краєм кадру: другу половину межі проходить
            # жук із дзеркальним правилом, і два сліди склеюються
            other = "right" if turn == "left" else "left"
            back, _ = walk(mask, start[0], start[1], other)
            path = back[::-1] + path

        fill_object(mask, done, start)
        for y, x in path:
            done[y, x] = True           # слід частково йде по фону, тож позначаємо окремо

        if len(path) >= min_length:     # коротший слід — це шумова точка
            contours.append(path)
            info.append((len(contours), start, len(path), len(set(path)), closed))

    return contours, info


def print_info(info):
    """Друкує таблицю результатів обходу."""
    print(f"  {'№':>3}{'старт (y, x)':>16}{'кроків':>9}{'точок':>8}{'замкнений':>12}")
    for number, start, steps, points, closed in info:
        print(f"  {number:>3}{str(start):>16}{steps:>9}{points:>8}"
              f"{('так' if closed else 'ні'):>12}")


# 3. ЗБЕРЕЖЕННЯ РЕЗУЛЬТАТІВ
def save(array, path):
    """Зберігає масив RGB у файл, створюючи теку за потреби."""
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    Image.fromarray(array, mode="RGB").save(path)
    print(f"  Збережено: {path}")


def mask_image(mask):
    """Маска у вигляді картинки: об'єкт чорний, фон білий."""
    gray = np.where(mask, 0, 255).astype(np.uint8)
    return np.dstack([gray, gray, gray])


def dot(image, y, x, color, size=1):
    """Малює квадратик розміром (2*size+1) з центром у точці (y, x)."""
    image[max(y - size, 0):y + size + 1, max(x - size, 0):x + size + 1] = color


def contours_image(shape, contours):
    """Контури чорним на білому тлі."""
    out = np.full((shape[0], shape[1], 3), 255, dtype=np.uint8)
    for path in contours:
        for y, x in path:
            out[y, x] = (0, 0, 0)
    return out


def overlay_image(rgb, contours):
    """Контури червоним поверх оригіналу."""
    out = rgb.copy()
    for path in contours:
        for y, x in path:
            dot(out, y, x, (255, 0, 0), size=1)
    return out


def save_walk(mask, path, folder, frames=20):
    """
    Складає теку з ходом жука:
      step_000_binary.png — початкове зображення після обробки (бінаризоване),
      step_001.png ...    — як жук крок за кроком обходить контур.

    Червона лінія — пройдений слід, зелений квадратик — сам жук.
    Наприкінці кадри склеюються в анімацію walk.gif.
    """
    os.makedirs(folder, exist_ok=True)

    # фон кадрів: об'єкт темно-сірий, фон світло-сірий, щоб слід було видно скрізь
    gray = np.where(mask, 70, 225).astype(np.uint8)
    canvas = np.dstack([gray, gray, gray])

    first = os.path.join(folder, "step_000_binary.png")
    Image.fromarray(mask_image(mask), mode="RGB").save(first)

    step = max(len(path) // frames, 1)
    images = []
    for number in range(1, frames + 1):
        walked = path[:number * step]
        frame = canvas.copy()
        for y, x in walked:
            dot(frame, y, x, (255, 0, 0), size=1)       # слід
        dot(frame, walked[-1][0], walked[-1][1], (0, 255, 0), size=3)   # жук
        picture = Image.fromarray(frame, mode="RGB")
        picture.save(os.path.join(folder, f"step_{number:03d}.png"))
        images.append(picture)

    gif = os.path.join(folder, "walk.gif")
    images[0].save(gif, save_all=True, append_images=images[1:], duration=400, loop=0)
    print(f"  Теку з ходом жука створено: {folder} ({frames + 1} картинок + walk.gif)")


# 4. МЕНЮ
def ask(text, default=""):
    """Питає значення; порожня відповідь означає значення за замовчуванням."""
    answer = input(f"{text} [{default}]: ").strip()
    return answer or default


def task_binarize():
    """Пункт 1: перевести зображення у чорно-білу форму."""
    src = ask("Шлях до зображення", "test_images/test_shapes.png")
    out = ask("Куди зберегти", "output/binary.png")
    p = ask("Поріг P (0..255 або 'otsu')", "otsu")
    mask, _ = binarize(load_rgb(src), p)
    save(mask_image(mask), out)


def task_trace():
    """Пункт 2: обвести всі об'єкти методом жука."""
    src = ask("Шлях до зображення", "test_images/test_shapes.png")
    out = ask("Куди зберегти контури", "output/contours.png")
    over = ask("Куди зберегти накладання на оригінал", "output/overlay.png")
    p = ask("Поріг P (0..255 або 'otsu')", "otsu")
    turn = ask("Правило жука (left / right)", "left")

    rgb = load_rgb(src)
    mask, _ = binarize(rgb, p)
    contours, info = trace_all(mask, turn)
    print(f"  Знайдено контурів: {len(contours)}")
    print_info(info)
    save(contours_image(rgb.shape, contours), out)
    save(overlay_image(rgb, contours), over)


def task_check():
    """Пункт 3: перевірка коректності — лівий і дзеркальний жук мають збігтися."""
    src = ask("Шлях до зображення", "test_images/test_shapes.png")
    p = ask("Поріг P (0..255 або 'otsu')", "otsu")

    rgb = load_rgb(src)
    mask, used = binarize(rgb, p)
    for turn in ("left", "right"):
        contours, info = trace_all(mask.copy(), turn)
        steps = sum(len(path) for path in contours)
        print(f"  Правило '{turn}': {len(contours)} контур(ів), {steps} кроків")


def task_thresholds():
    """Пункт 4: як поріг бінаризації впливає на результат."""
    src = ask("Шлях до зображення", "test_images/test_shapes.png")
    values = ask("Пороги через кому", "75,150,202")

    rgb = load_rgb(src)
    print(f"  {'поріг P':>10}{'контурів':>12}{'кроків':>10}")
    for value in values.split(","):
        mask, p = binarize(rgb, int(value))
        contours, _ = trace_all(mask, "left")
        steps = sum(len(path) for path in contours)
        print(f"  {p:>10}{len(contours):>12}{steps:>10}")


def task_walk():
    """Пункт 5: теку з покроковим ходом жука."""
    src = ask("Шлях до зображення", "test_images/test_shapes.png")
    folder = ask("Тека для кроків жука", "output/walk")
    p = ask("Поріг P (0..255 або 'otsu')", "otsu")
    frames = int(ask("Скільки кадрів ходу", "20"))

    mask, _ = binarize(load_rgb(src), p)
    start = find_start(mask, np.zeros_like(mask))
    if start is None:
        print("  Об'єктів не знайдено")
        return

    path, closed = walk(mask, start[0], start[1], "left")
    print(f"  Старт {start}, кроків {len(path)}, "
          f"контур {'замкнений' if closed else 'незамкнений'}")
    save_walk(mask, path, folder, frames)


def main():
    tasks = {
        "1": ("Бінаризація зображення (яскравість + поріг P / Отсу)", task_binarize),
        "2": ("Трасування контурів усіх об'єктів (метод жука)", task_trace),
        "3": ("Перевірка дзеркальним (правостороннім) правилом", task_check),
        "4": ("Вплив порога бінаризації", task_thresholds),
        "5": ("Хід жука по кроках (тека з кадрами + GIF)", task_walk),
    }

    while True:
        print("\n" + "=" * 60)
        print("  ЛАБОРАТОРНА РОБОТА №5 (ВАРІАНТ 8): МЕТОД ЖУКА")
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
