"""Функції, які виконуються у виконавцях - потоках і процесах (ЛР 6).

Модуль навмисно не імпортує моделі на верхньому рівні. Дочірній процес на
Windows запускається методом ``spawn``: він стартує з чистого інтерпретатора
і, щоб знайти функцію-виконавця, імпортує цей модуль ще до того, як Django
налаштовано. Тому Django ініціалізується в :func:`init_process`, а моделі
імпортуються вже всередині функцій.
"""

# Індекси у списку статистики одного працівника.
ATTEMPTS, FAILURES, SCORE_SUM, SCORE_MIN, SCORE_MAX = range(5)


def init_process(alias, database_name):
    """Ініціалізатор процесу пулу: виконується один раз у кожному процесі."""
    import django

    django.setup()
    from django.db import connections

    # Під час тестів псевдонім вказує на тестовий файл бази; дочірній процес
    # прочитав би з налаштувань робочий, тому шлях передається явно.
    connections.settings[alias]["NAME"] = database_name


def scan_chunk(alias, low, high):
    """Запит на вибірку для однієї частини таблиці.

    Вибирає події з ``id`` у межах [low, high] і рахує для кожного працівника
    кількість спроб, кількість відмов, суму, мінімум і максимум рівня збігу.
    Повертає словник ``{user_id: [attempts, failures, sum, min, max]}`` -
    його легко передати між процесами та злити з іншими частинами.
    """
    from .models import VerificationEvent

    rows = (
        VerificationEvent.objects.using(alias)
        .filter(pk__gte=low, pk__lte=high, user__isnull=False)
        .values_list("user_id", "success", "match_score")
    )
    stats = {}
    for user_id, success, score in rows.iterator(chunk_size=5000):
        entry = stats.get(user_id)
        if entry is None:
            entry = stats[user_id] = [0, 0, 0.0, 100.0, 0.0]
        entry[ATTEMPTS] += 1
        if not success:
            entry[FAILURES] += 1
        entry[SCORE_SUM] += score
        if score < entry[SCORE_MIN]:
            entry[SCORE_MIN] = score
        if score > entry[SCORE_MAX]:
            entry[SCORE_MAX] = score
    return stats


def scan_chunk_in_thread(alias, low, high):
    """Те саме для потоку, створеного вручну.

    З'єднання Django належить потоку, який його відкрив. Потік, що завершує
    роботу, має закрити своє з'єднання сам - інакше воно лишиться відкритим.
    """
    from django.db import connections

    try:
        return scan_chunk(alias, low, high)
    finally:
        connections[alias].close()


def close_connection(alias, barrier=None):
    """Закрити з'єднання потоку пулу перед зупинкою пулу."""
    from django.db import connections

    if barrier is not None:
        barrier.wait(timeout=10)  # кожен потік пулу має взяти рівно одне завдання
    connections[alias].close()
