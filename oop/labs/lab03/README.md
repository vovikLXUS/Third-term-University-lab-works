# Лабораторна робота 3 — база даних проєкту та запити до неї засобами ORM (аналог LINQ)

**Тема:** Система біометричної верифікації особистості
**Виконав:** Дацишин Володимир

## Мета та зміст роботи

До Django-проєкту «Identity Verification System» (ЛР2) додано сторінку
**Analytics** — на ній кожна кнопка виконує один запит до бази даних проєкту,
записаний **засобами Django ORM**. Django ORM — це пітонівський відповідник
LINQ: такий самий складаний (composable) запит з відкладеним виконанням, який
шар доступу до даних сам перекладає у SQL.

| LINQ (C#) | Django ORM (Python) |
| --- | --- |
| `Where(x => x.Success)` | `.filter(success=True)` |
| `Select(x => new { … })` | `.values("…", alias=F("…"))` |
| `OrderBy` / `ThenBy` | `.order_by("a", "b")` |
| `GroupBy(x => x.Key)` | `.values("key").annotate(…)` |
| `Count` / `Sum` / `Average` / `Max` | `Count()` / `Sum()` / `Avg()` / `Max()` |
| `let` | `.annotate(alias=…)` |
| корельований підзапит | `Subquery(… OuterRef …)` |
| `RANK()`, `LAG()` | `Window(Rank())`, `Window(Lag(…))` |
| `IQueryable` (відкладене виконання) | `QuerySet` (лінивий, виконується при ітерації) |
| `ExecuteUpdateAsync` / `ExecuteDeleteAsync` | `.update()` / `.delete()` |
| LINQ to Objects / PLINQ | звичайний Python над вже отриманими рядками |

Усього зареєстровано **12 запитів**: 9 на вибірку та 3 на зміну даних
(2 × `UPDATE`, 1 × `DELETE`). Поряд з результатом сторінка показує **і код
ORM-запиту, і SQL, який ORM згенерував** під час його виконання.

Сторінка: `http://127.0.0.1:8000/analytics/`
(посилання «Analytics» у боковому меню та картка на головній сторінці).

## Швидкий старт

```bash
cd Lab3_OOP
python -m venv .venv && .venv\Scripts\activate      # за потреби
pip install -r requirements.txt
python manage.py migrate
python manage.py seed_data        # довідкові дані, 10+ рядків у кожній таблиці
python manage.py seed_sql_demo    # демо-журнал подій, щоб усі запити мали дані
python manage.py runserver
```

Облікові записи з `seed_data`: `admin / admin123` (адміністратор),
`auditor / auditor123` (аудитор безпеки), співробітники — `employee123`.

## Структура доданого коду

| Файл | Призначення |
| --- | --- |
| `verification/orm_queries.py` | реєстр запитів: функція-будівник на ORM, опис, перелік використаних конструкцій, параметри та їхні межі, перелік колонок результату |
| `verification/orm_runner.py` | виконання запиту: заміри часу, кількість змінених рядків, транзакція для запитів зі зміною даних, **перехоплення згенерованого SQL** |
| `verification/views.py` → `analytics()` | обробка натискання кнопки, перевірка прав, експорт CSV |
| `verification/templatetags/sql_extras.py` | фільтр `dict_get` для підстановки введених параметрів у форму |
| `templates/verification/analytics.html` | сторінка з кнопками, формами параметрів, таблицею результату, кодом ORM і згенерованим SQL |
| `verification/management/commands/seed_data.py` | довідковий набір даних (10+ рядків на таблицю) |
| `verification/management/commands/seed_sql_demo.py` | генерація демонстраційного журналу подій |
| `sql/generated_sql.sql` | SQL, згенерований ORM для всіх 12 запитів (створюється командою `python tools/dump_console_sql.py`) |
| `sqlite_commands.txt`, `ssms_commands.txt` | базові запити ЛР3 для PyCharm / SSMS (створення схеми та прості запити) |

### Як показується згенерований SQL

Аналог `SqlCaptureInterceptor` з Entity Framework у Django — це
`CaptureQueriesContext`: він перемикає з'єднання на debug-курсор, тому кожна
команда, яку ORM надсилає до бази, записується разом із уже підставленими
значеннями параметрів, незалежно від `DEBUG`. `orm_runner.run_query()` огортає
виконання цим контекстом і віддає сторінці список команд
(`report.statements`, `report.generated_sql`).

Код самого ORM-запиту сторінка бере з функції-будівника через
`inspect.getsource()`, тому показаний код ніколи не розходиться з тим, що
насправді виконується.

## Перелік запитів

Нижче описано кожен із 12 запитів: що він робить, яка функція його будує, які
має параметри, якими методами ORM виконується звертання до бази даних і що
саме доробляється вже над отриманими рядками (відповідник LINQ to Objects).
Усі будівники лежать у `verification/orm_queries.py`.

### Аналітика

#### 1. Risk rating of employees — `employee_risk`

Будує рейтинг ризику співробітників: поєднує частку відмовлених верифікацій із
середнім показником біометричного збігу, переводить це в один числовий
показник `risk_score` і ранжує за ним співробітників.

- **Будівник:** `build_employee_risk(values)`
- **Параметри:** `min_attempts` — мінімум спроб, щоб потрапити в рейтинг
  (1–1000, типово 1); `critical_score` — поріг, з якого ризик вважається
  критичним (1–100, типово 40)
- **Запит до бази (1 SQL-команда):**
  - `CustomUser.objects.values("username")` — ключ групування (`GROUP BY`),
    відповідник `GroupBy(u => u.Username)` у LINQ;
  - `.annotate(...)` — агрегати по зворотному зв'язку `events`:
    `Count("events")` (усі спроби), `Count("events", filter=Q(events__success=False))`
    (лише відмови — ORM генерує `COUNT(...) FILTER (WHERE ...)`),
    `Avg("events__match_score")`, `Min(...)`, `Max("events__timestamp")`;
  - `full_name()` і `department_label()` — обчислювані текстові колонки
    (`Concat`, `Coalesce`/`NullIf`/`Trim`);
  - `.filter(total_attempts__gte=...)` після `annotate()` — умова на агрегат,
    яку ORM перекладає в `HAVING`, а не у `WHERE`;
  - `.order_by("username")`.
- **У пам'яті:** `share()` рахує частку відмов, `rounded()` — показник ризику;
  багатогілковий умовний вираз дає `risk_level`; `ntile(rows, 4, …)` ділить
  співробітників на квартилі (відповідник `NTILE(4) OVER (...)`),
  `competition_rank(rows, …)` проставляє місце в рейтингу (`RANK() OVER (...)`
  з однаковим місцем для однакових значень).
- **Колонки:** `rank`, `username`, `employee_name`, `department`,
  `total_attempts`, `failed_attempts`, `failure_rate_pct`, `avg_match_score`,
  `worst_match_score`, `risk_score`, `risk_level`, `ntile`, `last_attempt`.

#### 2. Access point effectiveness and traffic share — `access_point_load`

Показує, як верифікаційний трафік розподілений між точками контролю доступу:
абсолютні числа, частка кожної точки в загальному трафіку та кумулятивна
частка найзавантаженіших точок.

- **Будівник:** `build_access_point_load(values)`
- **Параметри:** немає
- **Запит до бази (1 SQL-команда):**
  - `SensorDevice.objects.filter(access_point=OuterRef("pk")).values(...).annotate(total=Count("pk")).values("total")`
    — корельований підзапит, що рахує сенсори поточної точки доступу; він
    повторно використовується з додатковою умовою `.filter(is_online=False)`
    для підрахунку вимкнених сенсорів (QuerySet лінивий, тому його можна
    добудовувати);
  - `AccessPoint.objects.values(...)` з перейменуванням `access_point=F("name")`;
  - `.annotate(sensors=Coalesce(Subquery(sensors), 0), …)` — підстановка
    підзапитів, `Coalesce` замінює `NULL` на нуль;
  - `Count("events")`, `Count("events", filter=Q(events__success=True))`,
    `Count("events", filter=Q(events__success=False))`, `Avg(...)` — агрегати
    поверх `LEFT JOIN`, який ORM будує для зворотного зв'язку, тому точки без
    жодної події теж залишаються в результаті;
  - `.order_by("-total_events", "access_point")`.
- **У пам'яті:** загальна сума подій (відповідник `SUM(COUNT(...)) OVER ()`),
  наростаючий підсумок (`ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW`),
  частки через `share()` (захист від ділення на нуль, як `NULLIF`) і
  `competition_rank()` для місця за навантаженням.
- **Колонки:** `rank`, `point_code`, `access_point`, `location`, `status`,
  `sensors`, `sensors_offline`, `total_events`, `granted`, `denied`,
  `success_rate_pct`, `avg_match_score`, `traffic_share_pct`,
  `cumulative_share_pct`.

#### 3. Hourly load profile by sensor type — `hourly_load`

Розкладає спроби верифікації за період по годинах доби і «розвертає» (pivot) їх
у стовпці за типом сенсора, позначаючи години пік.

- **Будівник:** `build_hourly_load(values)`
- **Параметри:** `days` — глибина періоду (1–36500, типово 365);
  `peak_pct` — поріг години пік у відсотках від найзавантаженішої години
  (1–100, типово 80)
- **Запит до бази (1 SQL-команда):**
  - `.filter(timestamp__gte=since(values["days"]))` — відбір за умовою;
  - `.annotate(hour_of_day=ExtractHour("timestamp"))` — виділення години
    (відповідник `let` у LINQ);
  - `.values("hour_of_day").annotate(...)` — групування за цією годиною;
  - pivot зроблено умовними агрегатами `Count("pk", filter=Q(...))`: окремо
    `FACE_CAMERA`, `IRIS_SCANNER`, `sensor__sensor_type__startswith="FINGERPRINT"`
    (ORM перекладає в `LIKE`), `sensor__isnull=True` (в `IS NULL`) і відмови;
  - `Avg("match_score")`, `.order_by("hour_of_day")`.
- **У пам'яті:** `max()` знаходить найзавантаженішу годину (відповідник
  `MAX() OVER ()`), `share()` дає відсоток навантаження, форматування
  `f"{hour:02d}:00"` і позначка `PEAK`.
- **Колонки:** `hour`, `attempts`, `face_camera`, `fingerprint`,
  `iris_scanner`, `without_sensor`, `denied`, `avg_match_score`, `load_pct`,
  `peak_hour`.

### Безпека

#### 4. Series of consecutive failed verifications — `brute_force`

Виявляє серії відмов, що йдуть одна за одною з коротким інтервалом, — типову
ознаку спроби підібрати доступ повторенням, а не легітимного збігу біометрії.
Класична задача «проміжків та островів» (gap-and-islands).

- **Будівник:** `build_brute_force(values)`
- **Параметри:** `gap_minutes` — максимальний розрив усередині серії
  (1–1440 хв, типово 15); `min_failures` — мінімальна довжина серії, яку варто
  показувати (2–100, типово 2)
- **Запит до бази (1 SQL-команда):**
  - `.filter(success=False, user__isnull=False)` — лише відмови з відомим
    власником;
  - `.annotate(previous_timestamp=Window(expression=Lag("timestamp"), partition_by=[F("user_id")], order_by=F("timestamp").asc()))`
    — віконна функція `LAG() OVER (PARTITION BY … ORDER BY …)` засобами самого
    ORM; вона дає час попередньої відмови того самого співробітника;
  - `.values(...)` з полями події та `.order_by("username", "timestamp")`.
- **У пам'яті:** різниця `timestamp - previous_timestamp` у хвилинах визначає,
  чи продовжується серія, чи починається нова; серії накопичуються списком
  (відповідник накопичувальної `SUM()` як номера серії), а умова
  `len(events) >= min_failures` — відповідник `HAVING COUNT(*) >= n`; для
  кожної серії рахуються тривалість, найгірший і середній збіг та кількість
  різних точок доступу.
- **Колонки:** `username`, `employee_name`, `series_no`, `failures_in_series`,
  `series_started`, `series_finished`, `duration_minutes`, `worst_match_score`,
  `avg_match_score`, `access_points_tried`.

#### 5. Detailed verification journal — `audit_journal`

Повний журнал подій у придатному для читання вигляді: співробітник, профіль,
точка доступу, сенсор, результат, час від попередньої спроби цього ж
співробітника і кількість відмов, накопичених ним на момент події.

- **Будівник:** `build_audit_journal(values)`
- **Параметри:** `days` — період (1–36500, типово 365); `row_limit` — скільки
  рядків показати (1–5000, типово 100)
- **Запит до бази (1 SQL-команда):**
  - корельований підзапит `rejections_so_far`: `.filter(user_id=OuterRef("user_id"), success=False, timestamp__lte=OuterRef("timestamp")).values("user_id").annotate(total=Count("pk")).values("total")`;
  - `.annotate(previous_timestamp=Window(expression=Lag("timestamp"), …))` —
    час попередньої спроби;
  - `Coalesce(F("user__username"), Value("(deleted)"))`,
    `Coalesce(full_name("user__"), Value("UNKNOWN"))`,
    `Coalesce(F("user__biometric_profile__profile_code"), Value("(no profile)"))`,
    `Coalesce(F("access_point__name"), …)`, `Coalesce(F("sensor__sensor_code"), …)`
    — перехід за зв'язками через `__`, завдяки чому ORM сам будує `LEFT JOIN`
    по п'яти таблицях, а подія залишається в результаті навіть після видалення
    співробітника, точки доступу чи сенсора;
  - `Coalesce(Subquery(rejections_so_far), 0)`;
  - `.order_by("-timestamp")[:values["row_limit"]]` — зріз QuerySet, який ORM
    перекладає в `LIMIT`.
- **У пам'яті:** `GRANTED`/`DENIED` із логічного `success` і
  `minutes_since_previous` як різниця двох `datetime`.
- **Колонки:** `event_code`, `timestamp`, `username`, `employee_name`,
  `department`, `profile_code`, `profile_status`, `access_point`,
  `sensor_code`, `result`, `match_score`, `status`,
  `minutes_since_previous`, `rejections_so_far`.

### Діагностика

#### 6. Sensor health and degradation — `sensor_health`

Порівнює середній показник збігу кожного сенсора із середнім показником його
точки доступу і з системним середнім, щоб помітити пристрій, який поволі
деградує, ще до того, як він почне відмовляти в доступі.

- **Будівник:** `build_sensor_health(values)`
- **Параметр:** `tolerance` — допустиме відхилення в пунктах показника
  (0–100, типово 5)
- **Запит до бази (1 SQL-команда):**
  - `SensorDevice.objects.values("sensor_code", "sensor_type", "is_online", point_name=F("access_point__name"))`
    — `F()`-псевдонім для поля пов'язаної таблиці;
  - `.annotate(event_count=Count("events"), denied=Count("events", filter=Q(events__success=False)), avg_match_score=Avg("events__match_score"), last_event=Max("events__timestamp"))`;
  - `.order_by("is_online", "avg_match_score", "sensor_code")`.
- **У пам'яті:** середнє по точці доступу (відповідник
  `AVG() OVER (PARTITION BY access_point)`) і системне середнє
  (`AVG() OVER ()`), відхилення `delta_to_point` та багатогілковий вердикт
  (`OFFLINE`, `NO DATA`, `DEGRADED vs system`, `DEGRADED vs access point`, `OK`).
- **Колонки:** `sensor_code`, `sensor_type`, `access_point`, `link_state`,
  `events`, `denied`, `avg_match_score`, `access_point_avg`, `system_avg`,
  `delta_to_point`, `verdict`, `last_event`.

### Якість даних

#### 7. Biometric enrolment gaps — `enrolment_gaps`

Знаходить профілі з неповною реєстрацією біометрії: без жодного шаблону, з
меншою кількістю шаблонів, ніж потрібно, або з шаблоном, якість якого нижча за
допустиму.

- **Будівник:** `build_enrolment_gaps(values)`
- **Параметри:** `min_templates` — скільки шаблонів потрібно профілю
  (1–10, типово 2); `min_quality` — мінімальна прийнятна якість
  (0–100, типово 95)
- **Запит до бази (1 SQL-команда):**
  - `BiometricProfile.objects.values("profile_code", profile_status=F("status"), username=F("user__username"))`;
  - `.annotate(template_count=Count("templates"), …)` — звертання до
    зворотного зв'язку `templates` перетворює запит на anti-join: ORM додає
    `LEFT JOIN`, тому профіль без шаблонів дає `COUNT = 0` і залишається в
    результаті;
  - `StringAgg("templates__biometry_type", delimiter=Value(","))` у `Coalesce`
    — збирає перелік зареєстрованих типів біометрії в один рядок;
  - `Avg("templates__quality_score")`, `Min(...)`;
  - `.filter(Q(template_count__lt=…) | Q(worst_quality__lt=…))` — дві
    незалежні причини, об'єднані об'єктами `Q` через `|`; оскільки умова
    стосується агрегатів, ORM виносить її в `HAVING`;
  - `.order_by("template_count", "worst_quality", "profile_code")`.
- **У пам'яті:** дедуплікація й сортування переліку типів біометрії (аналог
  `GROUP_CONCAT(DISTINCT …)`) і текстовий вердикт
  (`NO BIOMETRY ENROLLED` / `INCOMPLETE ENROLMENT` / `LOW TEMPLATE QUALITY`).
- **Колонки:** `profile_code`, `profile_status`, `username`, `employee_name`,
  `department`, `templates`, `enrolled_types`, `avg_quality`, `worst_quality`,
  `verdict`.

#### 8. Idle inventory audit — `idle_inventory`

Один спільний перелік усього, що не використовувалося за вказаний період:
точки доступу й сенсори без жодної події, співробітники, які жодного разу не
проходили верифікацію, і шаблони, власник яких не з'являвся.

- **Будівник:** `build_idle_inventory(values)` із вкладеною функцією
  `used(column)`
- **Параметр:** `days` — період простою (1–36500, типово 30)
- **Запит до бази (4 SQL-команди — по одній на вид об'єкта):**
  - `used(column)` повертає `Subquery(recent.filter(**{f"{column}__isnull": False}).values(column))`
    — ідентифікатори, що трапилися за період; `NULL` відкидається свідомо, бо
    `NOT IN` із `NULL` у підзапиті не повернув би жодного рядка;
  - `AccessPoint.objects.exclude(pk__in=used("access_point_id"))`,
    `SensorDevice.objects.exclude(pk__in=used("sensor_id"))`,
    `CustomUser.objects.filter(role=…EMPLOYEE).exclude(pk__in=used("user_id"))`,
    `BiometricTemplate.objects.exclude(profile__user_id__in=used("user_id"))`
    — чотири anti-join;
  - `.values(code=F(...), title=F(...), state=F(...))` зводить різнорідні
    моделі до спільного набору колонок;
  - `Case(When(is_online=True, then=Value("online")), default=Value("offline"))`
    — відповідник `CASE` у SQL.
- **У пам'яті:** чотири набори зводяться в один список із позначкою виду
  об'єкта і причини (відповідник `UNION ALL`) і сортуються.
- **Колонки:** `object_kind`, `code`, `title`, `state`, `reason`.

### Звіти

#### 9. Consolidated report by department — `department_report`

Зведення по відділах: кількість співробітників і ролей, охоплення
біометричними профілями, кількість і середня якість шаблонів, підсумки подій
верифікації та підсумковий рядок `== TOTAL ==`.

- **Будівник:** `build_department_report(values)`
- **Параметри:** немає
- **Запит до бази (4 SQL-команди — чотири незалежні згруповані запити):**
  - `.values(dept=department_label(...))` — групування не за стовпцем, а за
    виразом `Coalesce(NullIf(Trim(...), ""), "(not set)")`, тому порожній
    підрозділ потрапляє в окрему групу;
  - `CustomUser` → `employees`, `admins`, `auditors`
    (`Count("pk", filter=Q(role=...))`);
  - `BiometricProfile` → `profiles`, `active_profiles`, `blocked_profiles`,
    `pending_profiles`;
  - `BiometricTemplate` → `templates`, `Avg("quality_score")`
    (перехід через два зв'язки: `profile__user__department`);
  - `VerificationEvent` → `events`, `granted`, `denied`.
- **У пам'яті:** чотири групи з'єднуються за назвою відділу в один словник —
  якби ті самі таблиці було з'єднано в одному запиті, рядки розмножилися б і
  суми стали б неправильними; `share()` дає `coverage_pct` і
  `success_rate_pct`; підсумковий рядок додається останнім елементом списку —
  він замінює відсутній у SQLite `ROLLUP`.
- **Колонки:** `department`, `employees`, `admins`, `auditors`, `profiles`,
  `coverage_pct`, `active_profiles`, `blocked_profiles`, `pending_profiles`,
  `templates`, `avg_quality`, `events`, `granted`, `denied`,
  `success_rate_pct`.

### Обслуговування (змінюють дані, лише адміністратор)

Усі три запити виконуються в транзакції (`transaction.atomic()`), повертають
кількість змінених рядків і супроводжуються запитом-перевіркою `after(...)`,
результат якого сторінка показує одразу після зміни.

#### 10. Block risky biometric profiles — `block_risky_profiles` (UPDATE)

Переводить у стан `BLOCKED` активні профілі тих співробітників, у яких за
період накопичилося щонайменше N відмов із показником збігу нижче порогу.

- **Будівники:** `build_block_risky_profiles(values)` і
  `after_block_risky_profiles(values)`
- **Параметри:** `max_score` — відмова враховується, якщо збіг нижчий
  (0–100, типово 60); `min_rejections` — скільки відмов потрібно
  (1–100, типово 1); `days` — період (1–36500, типово 365)
- **Запит до бази (2 SQL-команди: `UPDATE` + перевірка):**
  - підзапит `risky_users`: `.filter(success=False, match_score__lt=…, timestamp__gte=since(days))`,
    `.values("user_id").annotate(rejections=Count("pk"))`,
    `.filter(rejections__gte=…)` — групування з умовою на агрегат (`HAVING`);
  - `BiometricProfile.objects.filter(status=ACTIVE, user_id__in=Subquery(risky_users)).update(status=BLOCKED, updated_at=timezone.now())`
    — метод `QuerySet.update()` (відповідник `ExecuteUpdate`) надсилає один
    `UPDATE` прямо в базу, не завантажуючи об'єкти в пам'ять, і повертає
    кількість змінених рядків;
  - перевірка: перелік заблокованих профілів із корельованим підзапитом
    `Subquery(rejections)`, що рахує всі відмови власника.
- **Колонки перевірки:** `profile_code`, `status`, `username`,
  `employee_name`, `updated_at`, `total_rejections`.

#### 11. Activate well-enrolled pending profiles — `activate_pending_profiles` (UPDATE)

Переводить профіль із `PENDING` в `ACTIVE`, якщо він має FACE-шаблон достатньої
якості, а його власник не отримав жодної відмови за період.

- **Будівники:** `build_activate_pending_profiles(values)` і
  `after_activate_pending_profiles(values)`
- **Параметри:** `min_quality` — мінімальна якість FACE-шаблону
  (0–100, типово 85); `days` — за скільки днів не має бути відмов
  (1–36500, типово 30)
- **Запит до бази (2 SQL-команди: `UPDATE` + перевірка):**
  - позитивний підзапит `well_enrolled`: шаблони типу `FACE` з якістю не нижче
    порогу, згруповані за профілем (`values("profile_id").annotate(...).filter(templates__gte=1)`);
  - негативний підзапит `recently_rejected`: власники відмов за період;
  - `.filter(status=PENDING, pk__in=Subquery(well_enrolled)).exclude(user_id__in=Subquery(recently_rejected)).update(...)`
    — `exclude()` тут відповідає `NOT EXISTS`;
  - перевірка: активні профілі з `Subquery`, що повертає `Max("quality_score")`
    найкращого FACE-шаблону.
- **Колонки перевірки:** `profile_code`, `status`, `username`,
  `employee_name`, `updated_at`, `best_face_quality`.

#### 12. Purge stale verification events — `purge_old_events` (DELETE)

Очищення журналу за строком зберігання: видаляє успішні події, старші за N
днів, але зберігає всі відмови (як докази) і останню подію кожного
співробітника.

- **Будівники:** `build_purge_old_events(values)` і
  `after_purge_old_events(values)`
- **Параметр:** `days` — строк зберігання (1–36500, типово 3650)
- **Запит до бази (2 SQL-команди: `DELETE` + підсумок):**
  - корельований підзапит `last_attempt`: `.filter(user_id=OuterRef("user_id")).values("user_id").annotate(latest=Max("timestamp")).values("latest")[:1]`
    — зріз `[:1]` обов'язковий, бо підзапит використовується як одне значення;
  - `.filter(success=True, timestamp__lt=since(days)).exclude(timestamp=Subquery(last_attempt)).delete()`
    — метод `QuerySet.delete()` (відповідник `ExecuteDelete`) повертає пару
    `(кількість, розподіл за моделями)`, з якої береться кількість;
  - підсумок: `VerificationEvent.objects.aggregate(...)` — `aggregate()` на
    відміну від `annotate()` повертає не набір рядків, а один словник із
    підсумками по всій таблиці.
- **Колонки підсумку:** `events_left`, `granted_left`, `denied_left`,
  `oldest_event`, `newest_event`.

## Допоміжні функції та методи

### Реєстр запитів (`verification/orm_queries.py`)

| Метод | Що робить |
| --- | --- |
| `QueryParam.coerce(raw)` | перетворює рядок із форми на `int`/`float`, підставляє значення за замовчуванням для порожнього поля і кидає `QueryError` при нечисловому значенні або виході за межі |
| `QueryParam.hint` | підказка «мін – макс», яку сторінка показує біля поля |
| `OrmQuery.coerce_params(data)` | проганяє через `coerce()` всі параметри запиту і повертає словник `{ім'я: значення}` |
| `OrmQuery.is_dml` | чи змінює запит дані (`UPDATE`/`DELETE`/`INSERT`) — від цього залежать колір картки, підтвердження і перевірка прав |
| `OrmQuery.source` | код функції-будівника через `inspect.getsource()` + `textwrap.dedent()`; саме його показує кнопка «Show ORM code», тому показане не може розійтися з виконуваним |
| `OrmQuery.after_source` | те саме для запиту-перевірки після зміни даних |
| `OrmQuery.technique_list` | розбиває рядок `techniques` на окремі значки для картки |
| `OrmQuery.button_label` | назва кнопки за типом запиту: `Show results`, `Apply changes (UPDATE)`, `Remove records (DELETE)` |
| `since(days)` | ліва межа періоду: `timezone.now() - timedelta(days=days)` |
| `department_label(field)` | вираз `Coalesce(NullIf(Trim(field), ""), "(not set)")` — порожній підрозділ стає окремою групою |
| `full_name(prefix)` | вираз `Concat(first_name, " ", last_name)`, за потреби через зв'язок (`full_name("user__")`) |
| `rounded(value, digits)` | округлення в пам'яті через `Decimal` з `ROUND_HALF_UP`: SQL округлює половини від нуля, а `round()` у Python — до парної цифри, тож без цього 31.25 давало б 31.2 замість 31.3 |
| `share(part, whole, digits)` | відсоткова частка із захистом від нульового знаменника — відповідник `NULLIF` у SQL |
| `competition_rank(rows, key)` | `RANK() OVER (ORDER BY ...)` у пам'яті: однакові значення отримують однакове місце, наступне місце пропускається |
| `ntile(rows, buckets, key)` | `NTILE(n) OVER (ORDER BY ...)` у пам'яті з тим самим розподілом залишку по перших групах, що й у SQL |
| `get_query(key)` | пошук запиту за ключем із форми; невідомий ключ дає `QueryError`, тому довільний запит із браузера виконати неможливо |
| `grouped_queries()` | групує запити за категоріями в оголошеному порядку для сторінки |

### Виконання запиту (`verification/orm_runner.py`)

| Метод | Що робить |
| --- | --- |
| `run_query(query, values)` | головна функція: виконує запит усередині `CaptureQueriesContext`, для запитів зі зміною даних — у `transaction.atomic()` із подальшим запитом-перевіркою, перехоплює помилки СУБД і повертає `ExecutionReport` |
| `_tabulate(rows, columns, …)` | зводить словники, які повернув будівник, до рядків таблиці в оголошеному порядку колонок — тому порожній результат усе одно має правильні заголовки |
| `QueryResult.row_count` / `.column_count` | кількість рядків і стовпців для шапки результату |
| `ExecutionReport.used_params` | перелік `(підпис, значення)` параметрів, з якими запит реально виконався |
| `ExecutionReport.statement_count` | скільки SQL-команд ORM надіслав (видно на сторінці) |
| `ExecutionReport.generated_sql` | перехоплені команди з часом виконання, зібрані в один текст для кнопки «Show generated SQL» |

### Сторінка (`verification/views.py`, `templatetags/sql_extras.py`)

| Метод | Що робить |
| --- | --- |
| `analytics(request)` | `GET` показує каталог запитів; `POST` знаходить запит за ключем, перевіряє права, перевіряє параметри, виконує запит і рендерить результат; за `export=csv` віддає CSV |
| `_can_read_analytics(user)` | доступ до сторінки — лише аудитор або адміністратор (звичайний співробітник отримує 403) |
| `_can_write_analytics(user)` | запити зі зміною даних — лише адміністратор; перевірка дублюється і на кнопці, і у view |
| `_csv_response(query, result)` | вивантаження результату у CSV із BOM, щоб Excel коректно відкривав кирилицю |
| `dict_get(mapping, key)` | фільтр шаблону, який повертає у поле форми значення, введене користувачем, після виконання запиту |

### Дамп згенерованого SQL (`tools/dump_console_sql.py`)

| Метод | Що робить |
| --- | --- |
| `render(query, number)` | виконує один запит із типовими параметрами в транзакції з відкатом і формує блок: призначення, параметри, код ORM і перехоплений SQL |
| `commented(text)` | перетворює код ORM на SQL-коментарі, щоб файл залишався коректним `.sql` |
| `main()` | збирає блоки всіх 12 запитів у `sql/generated_sql.sql` |

## Можливості сторінки

- **Параметри запиту.** Кожна кнопка має власні поля (пороги, кількість днів,
  ліміт рядків); значення перевіряються на тип і межі в `QueryParam.coerce()`.
- **Кнопка запуску** називається за тим, що станеться: `Show results` для
  вибірки, `Apply changes (UPDATE)` і `Remove records (DELETE)` — для запитів,
  які змінюють дані.
- **Результат.** Таблиця з нумерацією рядків, кількість рядків і колонок, час
  виконання в мілісекундах, кількість згенерованих SQL-команд, перелік
  фактично застосованих параметрів.
- **Експорт CSV** результату будь-якої вибірки (з BOM, щоб Excel коректно
  відкривав кириличні дані).
- **Show ORM code** — повний код запиту; **Show generated SQL** — SQL, який ORM
  надіслав до бази під час цього запуску, з підставленими параметрами.
- **Запити, що змінюють дані**, виділені червоним, вимагають підтвердження
  (`confirm`), виконуються в транзакції, повідомляють кількість змінених рядків
  і відразу показують стан даних після зміни.
- **Права доступу.** Сторінка закрита для звичайного співробітника (403);
  аудитор бачить лише запити на читання; `UPDATE`/`DELETE` доступні
  адміністратору — перевірка дублюється і на кнопці, і у view.

## Безпека запитів

Користувацькі значення **ніколи** не стають частиною тексту запиту: числа
проходять `QueryParam.coerce()` і передаються в ORM як значення, а ORM
прив'язує їх як параметри SQL. Ключ запиту з форми використовується лише як
ключ словника `QUERIES_BY_KEY`, тому довільний запит з браузера виконати
неможливо.

## Наповнення бази даних

Після `seed_data` + `seed_sql_demo`:

| Таблиця | Рядків |
| --- | --- |
| CustomUser | 12 |
| BiometricProfile | 10 |
| BiometricTemplate | 14 |
| AccessPoint | 10 |
| SensorDevice | 14 |
| VerificationEvent | 114 |

## Тестування

```bash
python manage.py test verification
```

`50 тестів, усі проходять.` Крім тестів ЛР2, додано клас `OrmQueryTests`:

- усі 9 запитів на вибірку реально виконуються проти БД і повертають
  оголошений набір колонок;
- кожен запит справді надсилає SQL до бази (перевіряється перехоплений текст),
  а запити зі зміною даних — саме `UPDATE` / `DELETE`;
- `query.source` справді показує код будівника (регресія на розходження
  показаного коду з виконуваним);
- змістові перевірки: ризиковий співробітник на 1-му місці рейтингу; серія з
  3 відмов знаходиться, а при зменшенні допустимого інтервалу — розпадається;
  підсумковий рядок звіту дорівнює сумі по відділах; невикористана точка доступу
  потрапляє в «idle inventory»; офлайн-сенсор отримує відповідний вердикт;
  частки трафіку дають 100 %; `LIMIT` дотримується;
- запити зі зміною даних: кількість змінених рядків, фактична зміна статусів,
  збереження відмов і свіжих подій під час очищення, нульовий результат при
  недосяжному порозі;
- права доступу (302 / 403 / 200), відмова аудитору в `UPDATE`;
- параметри: значення за замовчуванням, вихід за межі, нечислове значення;
- експорт CSV, невідомий ключ запиту, узгодженість реєстру.
