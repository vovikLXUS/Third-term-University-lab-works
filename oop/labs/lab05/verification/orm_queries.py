"""Registry of the queries behind the buttons of the Analytics page.

Laboratory work 3 is about LINQ.  The Python counterpart of LINQ is the Django
ORM QuerySet: the same idea of a composable, lazily evaluated query that the
data layer finally translates into SQL.

    LINQ (C#)                        Django ORM (Python)
    ------------------------------   ---------------------------------------
    Where(x => x.Success)            .filter(success=True)
    Select(x => new { ... })         .values("...", alias=F("..."))
    OrderBy / ThenBy                 .order_by("a", "b")
    GroupBy(x => x.Key)              .values("key").annotate(...)
    Count / Sum / Average / Max      Count() / Sum() / Avg() / Max()
    let                              .annotate(alias=...)
    Correlated subquery              Subquery(... OuterRef ...)
    RANK() / LAG() window functions  Window(Rank()) / Window(Lag(...))
    IQueryable (deferred execution)  QuerySet (lazy, executed on iteration)
    ExecuteUpdate / ExecuteDelete    .update() / .delete()
    LINQ to Objects / PLINQ          plain Python over the fetched rows

Every entry below stores the metadata the page needs (what the query does,
which ORM constructs it demonstrates, which parameters the user may change)
together with the builder function itself.  The builder is ordinary Python:
the page shows its source with ``inspect.getsource`` and, next to it, the SQL
the ORM generated for it, captured while it ran (see ``orm_runner``).

Safety: user input never becomes part of a query string.  Numbers go through
:meth:`QueryParam.coerce` and are handed to the ORM as values, which binds
them as SQL parameters; the key coming from the form is only looked up in
:data:`QUERIES_BY_KEY`.
"""

import inspect
import textwrap
from datetime import timedelta
from decimal import ROUND_HALF_UP, Decimal

from django.db.models import (
    Avg,
    Case,
    CharField,
    Count,
    F,
    Max,
    Min,
    OuterRef,
    Q,
    StringAgg,
    Subquery,
    Value,
    When,
    Window,
)
from django.db.models.functions import (
    Coalesce,
    Concat,
    ExtractHour,
    Lag,
    NullIf,
    Trim,
)
from django.utils import timezone

from .models import (
    AccessPoint,
    BiometricProfile,
    BiometricTemplate,
    CustomUser,
    SensorDevice,
    VerificationEvent,
)


class QueryError(Exception):
    """Raised for an unknown query key or an invalid parameter value."""


# ---------------------------------------------------------------------------
# Registry objects
# ---------------------------------------------------------------------------
class QueryParam:
    """One number the user may change before running a query."""

    def __init__(self, name, label, default, kind="int", min_value=None, max_value=None):
        self.name = name
        self.label = label
        self.default = default
        self.kind = kind
        self.min_value = min_value
        self.max_value = max_value

    @property
    def hint(self):
        if self.min_value is None and self.max_value is None:
            return ""
        return f"{self.min_value} - {self.max_value}"

    def coerce(self, raw):
        """Validate one submitted value and return it as int or float."""
        if raw is None or str(raw).strip() == "":
            return self.default

        text = str(raw).strip().replace(",", ".")
        try:
            value = float(text) if self.kind == "float" else int(text)
        except (TypeError, ValueError):
            raise QueryError(
                f"Parameter '{self.label}' must be a "
                f"{'number' if self.kind == 'float' else 'whole number'}."
            )

        if self.min_value is not None and value < self.min_value:
            raise QueryError(
                f"Parameter '{self.label}' must not be smaller than {self.min_value}."
            )
        if self.max_value is not None and value > self.max_value:
            raise QueryError(
                f"Parameter '{self.label}' must not be greater than {self.max_value}."
            )
        return value


class OrmQuery:
    """One registered query plus everything the page shows about it.

    ``build(values)`` returns the rows of a read query as dictionaries (a
    QuerySet of dictionaries, or a list when the last step happens in memory)
    or, for a query that modifies data, the number of affected rows.
    ``after(values)`` is the read-back shown after an UPDATE or a DELETE.
    """

    def __init__(
        self,
        key,
        title,
        category,
        purpose,
        techniques,
        columns,
        build,
        params=(),
        kind="SELECT",
        requires_admin=False,
        confirm="",
        after=None,
        after_columns=(),
        after_caption="",
    ):
        self.key = key
        self.title = title
        self.category = category
        self.purpose = purpose
        self.techniques = techniques
        self.columns = tuple(columns)
        self.build = build
        self.params = params
        self.kind = kind
        self.requires_admin = requires_admin
        self.confirm = confirm
        self.after = after
        self.after_columns = tuple(after_columns)
        self.after_caption = after_caption

    # --- presentation ------------------------------------------------------
    @property
    def is_dml(self):
        return self.kind in ("UPDATE", "DELETE", "INSERT")

    @property
    def source(self):
        """The ORM code of the builder, as the page shows it."""
        return textwrap.dedent(inspect.getsource(self.build)).strip()

    @property
    def after_source(self):
        if self.after is None:
            return ""
        return textwrap.dedent(inspect.getsource(self.after)).strip()

    @property
    def technique_list(self):
        return [item.strip() for item in self.techniques.split("|") if item.strip()]

    @property
    def button_label(self):
        """What the button says, in terms of what the user gets."""
        if self.kind == "UPDATE":
            return "Apply changes (UPDATE)"
        if self.kind == "DELETE":
            return "Remove records (DELETE)"
        if self.kind == "INSERT":
            return "Add record (INSERT)"
        return "Show results"

    # --- parameters --------------------------------------------------------
    def coerce_params(self, data):
        """Validate the submitted form values; returns {name: number}."""
        return {param.name: param.coerce(data.get(param.name)) for param in self.params}


# ---------------------------------------------------------------------------
# Shared helpers
# ---------------------------------------------------------------------------
def since(days):
    """The left border of a period given in days."""
    return timezone.now() - timedelta(days=days)


def department_label(field="department"):
    """COALESCE(NULLIF(TRIM(department), ''), '(not set)') as an ORM expression."""
    return Coalesce(
        NullIf(Trim(field), Value("")), Value("(not set)"), output_field=CharField()
    )


def full_name(prefix=""):
    """first_name || ' ' || last_name as an ORM expression."""
    return Concat(
        F(f"{prefix}first_name"),
        Value(" "),
        F(f"{prefix}last_name"),
        output_field=CharField(),
    )


def rounded(value, digits=2):
    """Round in memory, tolerating the NULL of an empty aggregate.

    SQL rounds halves away from zero, Python's round() to the even digit, so
    0.5 is rounded explicitly to keep the numbers identical to ROUND() in SQL.
    """
    if value is None:
        return None
    quantum = Decimal(1).scaleb(-digits)
    return float(Decimal(repr(float(value))).quantize(quantum, rounding=ROUND_HALF_UP))


def share(part, whole, digits=1):
    """Percentage share, tolerating a zero or missing total (NULLIF in SQL)."""
    if not whole:
        return None
    return rounded(100.0 * part / whole, digits)


def competition_rank(rows, key, reverse=True):
    """RANK() OVER (ORDER BY ...) done in memory: equal values share a rank."""
    ordered = sorted(rows, key=key, reverse=reverse)
    rank, previous = 0, object()
    for position, row in enumerate(ordered, start=1):
        value = key(row)
        if value != previous:
            rank, previous = position, value
        row["rank"] = rank
    return ordered


def ntile(rows, buckets, key):
    """NTILE(n) OVER (ORDER BY ...) done in memory, as SQL distributes it."""
    ordered = sorted(rows, key=key)
    total = len(ordered)
    larger, size = total % buckets, total // buckets
    index = 0
    for bucket in range(1, buckets + 1):
        length = size + (1 if bucket <= larger else 0)
        for row in ordered[index:index + length]:
            row["ntile"] = bucket
        index += length
    return rows


# ---------------------------------------------------------------------------
# 1. Employee risk rating
# ---------------------------------------------------------------------------
def build_employee_risk(values):
    """Grouping with conditional aggregates, then ranking in memory."""
    stats = (
        CustomUser.objects
        .values("username")                                   # GroupBy(u => u.Username)
        .annotate(
            employee_name=full_name(),
            department=department_label(),
            total_attempts=Count("events"),                   # Count()
            failed_attempts=Count("events", filter=Q(events__success=False)),
            avg_match_score=Avg("events__match_score"),       # Average()
            worst_match_score=Min("events__match_score"),
            last_attempt=Max("events__timestamp"),
        )
        .filter(total_attempts__gte=values["min_attempts"])   # HAVING
        .order_by("username")
    )

    rows = []
    for stat in stats:                                        # LINQ to Objects
        failure_rate = share(stat["failed_attempts"], stat["total_attempts"])
        risk_score = rounded(
            failure_rate * 0.6 + (100.0 - (stat["avg_match_score"] or 0)) * 0.4
        )
        rows.append({
            **stat,
            "avg_match_score": rounded(stat["avg_match_score"]),
            "worst_match_score": rounded(stat["worst_match_score"]),
            "failure_rate_pct": failure_rate,
            "risk_score": risk_score,
            "risk_level": (
                "CRITICAL" if risk_score >= values["critical_score"]
                else "HIGH" if risk_score >= 20
                else "MODERATE" if risk_score >= 10
                else "LOW"
            ),
        })

    ntile(rows, 4, key=lambda row: row["risk_score"])
    ranked = competition_rank(rows, key=lambda row: row["risk_score"])
    return sorted(ranked, key=lambda row: (-row["risk_score"], row["username"]))


Q_EMPLOYEE_RISK = OrmQuery(
    key="employee_risk",
    title="Risk rating of employees",
    category="Analytics",
    purpose=(
        "Builds a security risk rating: for every employee it combines the share "
        "of rejected verifications with the average biometric match score and "
        "ranks the result."
    ),
    techniques=(
        "values() + annotate() = GroupBy | Count(filter=Q(...)) | Avg/Min/Max | "
        "filter() after annotate() = HAVING | RANK and NTILE in memory"
    ),
    params=(
        QueryParam("min_attempts", "Minimum verification attempts", 1, min_value=1, max_value=1000),
        QueryParam("critical_score", "Risk score treated as CRITICAL", 40, min_value=1, max_value=100),
    ),
    columns=(
        "rank", "username", "employee_name", "department", "total_attempts",
        "failed_attempts", "failure_rate_pct", "avg_match_score",
        "worst_match_score", "risk_score", "risk_level", "ntile", "last_attempt",
    ),
    build=build_employee_risk,
)


# ---------------------------------------------------------------------------
# 2. Access point effectiveness and traffic share
# ---------------------------------------------------------------------------
def build_access_point_load(values):
    """Aggregates per access point plus two correlated subqueries."""
    sensors = (
        SensorDevice.objects
        .filter(access_point=OuterRef("pk"))                  # correlated subquery
        .values("access_point")
        .annotate(total=Count("pk"))
        .values("total")
    )
    points = (
        AccessPoint.objects
        .values("point_code", "location", "status", access_point=F("name"))
        .annotate(
            sensors=Coalesce(Subquery(sensors), 0),
            sensors_offline=Coalesce(Subquery(sensors.filter(is_online=False)), 0),
            total_events=Count("events"),                     # LEFT JOIN + Count
            granted=Count("events", filter=Q(events__success=True)),
            denied=Count("events", filter=Q(events__success=False)),
            avg_match_score=Avg("events__match_score"),
        )
        .order_by("-total_events", "access_point")
    )

    rows = list(points)
    traffic = sum(row["total_events"] for row in rows)        # SUM() OVER ()
    running = 0
    for row in rows:
        running += row["total_events"]
        row["avg_match_score"] = rounded(row["avg_match_score"])
        row["success_rate_pct"] = share(row["granted"], row["total_events"])
        row["traffic_share_pct"] = share(row["total_events"], traffic)
        row["cumulative_share_pct"] = share(running, traffic)
    competition_rank(rows, key=lambda row: row["total_events"])
    return rows


Q_ACCESS_POINT_LOAD = OrmQuery(
    key="access_point_load",
    title="Access point effectiveness and traffic share",
    category="Analytics",
    purpose=(
        "Shows how the verification traffic is distributed between the access "
        "points: absolute numbers, the share of the total traffic and the "
        "cumulative share of the busiest points."
    ),
    techniques=(
        "Subquery + OuterRef (correlated subquery) | Coalesce | "
        "Count(filter=Q(...)) over a LEFT JOIN | running total in memory"
    ),
    columns=(
        "rank", "point_code", "access_point", "location", "status", "sensors",
        "sensors_offline", "total_events", "granted", "denied",
        "success_rate_pct", "avg_match_score", "traffic_share_pct",
        "cumulative_share_pct",
    ),
    build=build_access_point_load,
)


# ---------------------------------------------------------------------------
# 3. Hourly load profile by sensor type
# ---------------------------------------------------------------------------
def build_hourly_load(values):
    """Grouping by an extracted hour, pivoted into one column per sensor type."""
    by_hour = (
        VerificationEvent.objects
        .filter(timestamp__gte=since(values["days"]))         # Where(...)
        .annotate(hour_of_day=ExtractHour("timestamp"))       # let hour = ...
        .values("hour_of_day")                                # GroupBy(hour)
        .annotate(
            attempts=Count("pk"),
            face_camera=Count("pk", filter=Q(sensor__sensor_type="FACE_CAMERA")),
            fingerprint=Count("pk", filter=Q(sensor__sensor_type__startswith="FINGERPRINT")),
            iris_scanner=Count("pk", filter=Q(sensor__sensor_type="IRIS_SCANNER")),
            without_sensor=Count("pk", filter=Q(sensor__isnull=True)),
            denied=Count("pk", filter=Q(success=False)),
            avg_match_score=Avg("match_score"),
        )
        .order_by("hour_of_day")
    )

    rows = list(by_hour)
    busiest = max((row["attempts"] for row in rows), default=0)   # MAX() OVER ()
    for row in rows:
        load_pct = share(row["attempts"], busiest)
        row["hour"] = f"{row['hour_of_day']:02d}:00"
        row["avg_match_score"] = rounded(row["avg_match_score"])
        row["load_pct"] = load_pct
        row["peak_hour"] = "PEAK" if load_pct and load_pct >= values["peak_pct"] else ""
    return rows


Q_HOURLY_LOAD = OrmQuery(
    key="hourly_load",
    title="Hourly load profile by sensor type",
    category="Analytics",
    purpose=(
        "Spreads the verification attempts of the chosen period over the hours "
        "of the day, pivots them into one column per sensor type and marks the "
        "peak hours."
    ),
    techniques=(
        "ExtractHour() | values()+annotate() grouping | conditional Count() as "
        "a pivot | lookups __startswith and __isnull | peak flag in memory"
    ),
    params=(
        QueryParam("days", "Look back, days", 365, min_value=1, max_value=36500),
        QueryParam("peak_pct", "Peak threshold, % of busiest hour", 80, min_value=1, max_value=100),
    ),
    columns=(
        "hour", "attempts", "face_camera", "fingerprint", "iris_scanner",
        "without_sensor", "denied", "avg_match_score", "load_pct", "peak_hour",
    ),
    build=build_hourly_load,
)


# ---------------------------------------------------------------------------
# 4. Biometric enrolment gaps
# ---------------------------------------------------------------------------
def build_enrolment_gaps(values):
    """Anti-join and HAVING with OR, entirely inside one QuerySet."""
    profiles = (
        BiometricProfile.objects
        .values("profile_code", profile_status=F("status"), username=F("user__username"))
        .annotate(
            employee_name=full_name("user__"),
            department=department_label("user__department"),
            template_count=Count("templates"),
            enrolled_types=Coalesce(
                StringAgg("templates__biometry_type", delimiter=Value(",")),
                Value("(none)"),
                output_field=CharField(),
            ),
            avg_quality=Avg("templates__quality_score"),
            worst_quality=Min("templates__quality_score"),
        )
        .filter(                                              # HAVING ... OR ...
            Q(template_count__lt=values["min_templates"])
            | Q(worst_quality__lt=values["min_quality"])
        )
        .order_by("template_count", "worst_quality", "profile_code")
    )

    rows = []
    for profile in profiles:
        types = sorted(set((profile["enrolled_types"] or "").split(",")) - {""})
        rows.append({
            **profile,
            "templates": profile["template_count"],
            "enrolled_types": ",".join(types) or "(none)",
            "avg_quality": rounded(profile["avg_quality"]),
            "worst_quality": rounded(profile["worst_quality"]),
            "verdict": (
                "NO BIOMETRY ENROLLED" if profile["template_count"] == 0
                else "INCOMPLETE ENROLMENT" if profile["template_count"] < values["min_templates"]
                else "LOW TEMPLATE QUALITY"
            ),
        })
    return rows


Q_ENROLMENT_GAPS = OrmQuery(
    key="enrolment_gaps",
    title="Biometric enrolment gaps",
    category="Data quality",
    purpose=(
        "Finds the profiles whose biometric enrolment is incomplete: no "
        "templates at all, fewer templates than required, or a template whose "
        "quality is below the acceptable level."
    ),
    techniques=(
        "LEFT JOIN through a reverse relation | StringAgg | "
        "filter(Q(...) | Q(...)) after annotate = HAVING with OR | "
        "traversing relations with __ in values()"
    ),
    params=(
        QueryParam("min_templates", "Required templates per profile", 2, min_value=1, max_value=10),
        QueryParam("min_quality", "Minimum acceptable quality score", 95, kind="float",
                   min_value=0, max_value=100),
    ),
    columns=(
        "profile_code", "profile_status", "username", "employee_name",
        "department", "templates", "enrolled_types", "avg_quality",
        "worst_quality", "verdict",
    ),
    build=build_enrolment_gaps,
)


# ---------------------------------------------------------------------------
# 5. Sensor health and degradation
# ---------------------------------------------------------------------------
def build_sensor_health(values):
    """Per-sensor aggregates compared with two averages computed in memory."""
    sensors = (
        SensorDevice.objects
        .values("sensor_code", "sensor_type", "is_online", point_name=F("access_point__name"))
        .annotate(
            event_count=Count("events"),
            denied=Count("events", filter=Q(events__success=False)),
            avg_match_score=Avg("events__match_score"),
            last_event=Max("events__timestamp"),
        )
        .order_by("is_online", "avg_match_score", "sensor_code")
    )

    rows = [
        dict(sensor, access_point=sensor["point_name"], events=sensor["event_count"],
             avg_match_score=rounded(sensor["avg_match_score"]))
        for sensor in sensors
    ]
    measured = [row["avg_match_score"] for row in rows if row["avg_match_score"] is not None]
    system_avg = rounded(sum(measured) / len(measured)) if measured else None

    for row in rows:                                          # AVG() OVER (PARTITION BY)
        siblings = [
            other["avg_match_score"] for other in rows
            if other["access_point"] == row["access_point"]
            and other["avg_match_score"] is not None
        ]
        point_avg = rounded(sum(siblings) / len(siblings)) if siblings else None
        score, tolerance = row["avg_match_score"], values["tolerance"]
        row["link_state"] = "online" if row["is_online"] else "OFFLINE"
        row["access_point_avg"] = point_avg
        row["system_avg"] = system_avg
        row["delta_to_point"] = (
            None if score is None or point_avg is None else rounded(score - point_avg)
        )
        row["verdict"] = (
            "OFFLINE - needs attention" if not row["is_online"]
            else "NO DATA" if row["events"] == 0
            else "DEGRADED vs system" if score < system_avg - tolerance
            else "DEGRADED vs access point" if score < point_avg - tolerance
            else "OK"
        )
    return rows


Q_SENSOR_HEALTH = OrmQuery(
    key="sensor_health",
    title="Sensor health and degradation",
    category="Diagnostics",
    purpose=(
        "Compares the average match score of every sensor with the average of "
        "its own access point and with the system-wide average, so a slowly "
        "degrading device can be spotted before it starts denying access."
    ),
    techniques=(
        "aggregates over a reverse relation | F() alias in values() | "
        "two levels of averages in memory (AVG OVER PARTITION BY) | "
        "multi-branch verdict"
    ),
    params=(
        QueryParam("tolerance", "Degradation tolerance, score points", 5, kind="float",
                   min_value=0, max_value=100),
    ),
    columns=(
        "sensor_code", "sensor_type", "access_point", "link_state", "events",
        "denied", "avg_match_score", "access_point_avg", "system_avg",
        "delta_to_point", "verdict", "last_event",
    ),
    build=build_sensor_health,
)


# ---------------------------------------------------------------------------
# 6. Series of consecutive failed verifications
# ---------------------------------------------------------------------------
def build_brute_force(values):
    """LAG() window function in the ORM, gap-and-islands grouping in memory."""
    failures = (
        VerificationEvent.objects
        .filter(success=False, user__isnull=False)
        .annotate(
            previous_timestamp=Window(                        # LAG() OVER (...)
                expression=Lag("timestamp"),
                partition_by=[F("user_id")],
                order_by=F("timestamp").asc(),
            ),
            username=F("user__username"),
            employee_name=full_name("user__"),
        )
        .values(
            "username", "employee_name", "timestamp", "previous_timestamp",
            "match_score", "access_point_id",
        )
        .order_by("username", "timestamp")
    )

    series, current = [], None
    for event in failures:                                    # islands
        previous = event["previous_timestamp"]
        gap = None if previous is None else (event["timestamp"] - previous).total_seconds() / 60
        if current is None or current["username"] != event["username"] or gap is None \
                or gap > values["gap_minutes"]:
            current = {
                "username": event["username"],
                "employee_name": event["employee_name"],
                "series_no": sum(
                    1 for item in series if item["username"] == event["username"]
                ) + 1,
                "events": [],
            }
            series.append(current)
        current["events"].append(event)

    rows = []
    for island in series:
        events = island["events"]
        if len(events) < values["min_failures"]:              # HAVING COUNT(*) >= n
            continue
        started, finished = events[0]["timestamp"], events[-1]["timestamp"]
        scores = [event["match_score"] for event in events]
        rows.append({
            "username": island["username"],
            "employee_name": island["employee_name"],
            "series_no": island["series_no"],
            "failures_in_series": len(events),
            "series_started": started,
            "series_finished": finished,
            "duration_minutes": rounded((finished - started).total_seconds() / 60, 1),
            "worst_match_score": rounded(min(scores)),
            "avg_match_score": rounded(sum(scores) / len(scores)),
            "access_points_tried": len({event["access_point_id"] for event in events}),
        })
    return sorted(rows, key=lambda row: (-row["failures_in_series"], row["series_started"]),)


Q_BRUTE_FORCE = OrmQuery(
    key="brute_force",
    title="Series of consecutive failed verifications",
    category="Security",
    purpose=(
        "Detects series of rejections that follow each other within a short "
        "interval - the classic signature of someone trying to get in by "
        "repetition rather than by a legitimate biometric match."
    ),
    techniques=(
        "Window(Lag(...), partition_by, order_by) | filter() with __isnull | "
        "gap-and-islands grouping in memory | HAVING on the series length"
    ),
    params=(
        QueryParam("gap_minutes", "Maximum gap inside a series, minutes", 15, min_value=1, max_value=1440),
        QueryParam("min_failures", "Minimum failures to report", 2, min_value=2, max_value=100),
    ),
    columns=(
        "username", "employee_name", "series_no", "failures_in_series",
        "series_started", "series_finished", "duration_minutes",
        "worst_match_score", "avg_match_score", "access_points_tried",
    ),
    build=build_brute_force,
)


# ---------------------------------------------------------------------------
# 7. Consolidated report by department
# ---------------------------------------------------------------------------
def build_department_report(values):
    """Four independent grouped queries joined in memory, plus a TOTAL row."""
    staff = (
        CustomUser.objects
        .values(dept=department_label())                # GroupBy(department)
        .annotate(
            employees=Count("pk"),
            admins=Count("pk", filter=Q(role=CustomUser.Role.ADMIN)),
            auditors=Count("pk", filter=Q(role=CustomUser.Role.AUDITOR)),
        )
    )
    profiles = (
        BiometricProfile.objects
        .values(dept=department_label("user__department"))
        .annotate(
            profiles=Count("pk"),
            active_profiles=Count("pk", filter=Q(status=BiometricProfile.Status.ACTIVE)),
            blocked_profiles=Count("pk", filter=Q(status=BiometricProfile.Status.BLOCKED)),
            pending_profiles=Count("pk", filter=Q(status=BiometricProfile.Status.PENDING)),
        )
    )
    templates = (
        BiometricTemplate.objects
        .values(dept=department_label("profile__user__department"))
        .annotate(templates=Count("pk"), avg_quality=Avg("quality_score"))
    )
    events = (
        VerificationEvent.objects
        .filter(user__isnull=False)
        .values(dept=department_label("user__department"))
        .annotate(
            events=Count("pk"),
            granted=Count("pk", filter=Q(success=True)),
            denied=Count("pk", filter=Q(success=False)),
        )
    )

    report = {}                                               # the join, in memory
    for group in (staff, profiles, templates, events):
        for row in group:
            report.setdefault(row["dept"], {"department": row["dept"]}).update(row)

    rows = []
    for group in report.values():
        row = {column: group.get(column, 0) for column in Q_DEPARTMENT_REPORT.columns}
        row["avg_quality"] = rounded(group.get("avg_quality") or None)
        row["coverage_pct"] = share(row["profiles"], row["employees"])
        row["success_rate_pct"] = share(row["granted"], row["events"])
        rows.append(row)
    rows.sort(key=lambda row: (-row["employees"], row["department"]))

    qualities = [row["avg_quality"] for row in rows if row["avg_quality"] is not None]
    total = {"department": "== TOTAL =="}                     # the ROLLUP row
    for column in Q_DEPARTMENT_REPORT.columns[1:]:
        total[column] = sum(row[column] or 0 for row in rows)
    total["avg_quality"] = rounded(sum(qualities) / len(qualities)) if qualities else None
    total["coverage_pct"] = share(total["profiles"], total["employees"])
    total["success_rate_pct"] = share(total["granted"], total["events"])
    return rows + [total]


Q_DEPARTMENT_REPORT = OrmQuery(
    key="department_report",
    title="Consolidated report by department",
    category="Reports",
    purpose=(
        "Per-department summary of staff, biometric coverage, template quality "
        "and verification outcomes, with a grand TOTAL row appended in memory "
        "- the ROLLUP that SQLite lacks."
    ),
    techniques=(
        "four independent GroupBy queries | grouping by an expression | "
        "Count(filter=Q(...)) | joining the groups in memory | synthetic TOTAL row"
    ),
    columns=(
        "department", "employees", "admins", "auditors", "profiles",
        "coverage_pct", "active_profiles", "blocked_profiles",
        "pending_profiles", "templates", "avg_quality", "events", "granted",
        "denied", "success_rate_pct",
    ),
    build=build_department_report,
)


# ---------------------------------------------------------------------------
# 8. Idle inventory audit
# ---------------------------------------------------------------------------
def build_idle_inventory(values):
    """Four anti-joins (exclude + Subquery) concatenated like UNION ALL."""
    recent = VerificationEvent.objects.filter(timestamp__gte=since(values["days"]))

    def used(column):
        """The ids seen in the period; NULLs are dropped, as NOT IN needs."""
        return Subquery(recent.filter(**{f"{column}__isnull": False}).values(column))

    points = (
        AccessPoint.objects
        .exclude(pk__in=used("access_point_id"))                      # NOT IN
        .values(code=F("point_code"), title=F("name"), state=F("status"))
    )
    sensors = (
        SensorDevice.objects
        .exclude(pk__in=used("sensor_id"))
        .values(code=F("sensor_code"), title=F("access_point__name"))
        .annotate(state=Case(
            When(is_online=True, then=Value("online")),
            default=Value("offline"),
            output_field=CharField(),
        ))
    )
    employees = (
        CustomUser.objects
        .filter(role=CustomUser.Role.EMPLOYEE)
        .exclude(pk__in=used("user_id"))
        .values(code=F("username"), state=F("role"))
        .annotate(title=full_name())
    )
    templates = (
        BiometricTemplate.objects
        .exclude(profile__user_id__in=used("user_id"))
        .values(
            code=F("template_code"),
            title=F("profile__profile_code"),
            state=F("biometry_type"),
        )
    )

    kinds = (
        ("Access point", points, "no verification events in the period"),
        ("Sensor", sensors, "sensor recorded nothing in the period"),
        ("Employee", employees, "no verification attempts in the period"),
        ("Template", templates, "owner made no attempts in the period"),
    )
    rows = [
        {"object_kind": kind, "reason": reason, **row}
        for kind, queryset, reason in kinds
        for row in queryset
    ]
    return sorted(rows, key=lambda row: (row["object_kind"], row["code"]))


Q_IDLE_INVENTORY = OrmQuery(
    key="idle_inventory",
    title="Idle inventory audit",
    category="Data quality",
    purpose=(
        "One combined list of everything unused in the chosen period: access "
        "points and sensors without a single event, employees who never tried "
        "to verify, and templates whose owner stayed away."
    ),
    techniques=(
        "exclude(pk__in=Subquery(...)) = NOT IN anti-join | Case/When | "
        "renaming columns in values() | four result sets concatenated (UNION ALL)"
    ),
    params=(
        QueryParam("days", "Idle period, days", 30, min_value=1, max_value=36500),
    ),
    columns=("object_kind", "code", "title", "state", "reason"),
    build=build_idle_inventory,
)


# ---------------------------------------------------------------------------
# 9. Detailed verification journal
# ---------------------------------------------------------------------------
def build_audit_journal(values):
    """Five tables, a LAG() window and a correlated counting subquery."""
    rejections_so_far = (
        VerificationEvent.objects
        .filter(                                              # correlated subquery
            user_id=OuterRef("user_id"),
            success=False,
            timestamp__lte=OuterRef("timestamp"),
        )
        .values("user_id")
        .annotate(total=Count("pk"))
        .values("total")
    )
    journal = (
        VerificationEvent.objects
        .filter(timestamp__gte=since(values["days"]))
        .annotate(
            previous_timestamp=Window(
                expression=Lag("timestamp"),
                partition_by=[F("user_id")],
                order_by=F("timestamp").asc(),
            ),
            username=Coalesce(F("user__username"), Value("(deleted)")),
            employee_name=Coalesce(full_name("user__"), Value("UNKNOWN")),
            department=Coalesce(
                NullIf(Trim("user__department"), Value("")), Value("(not set)")
            ),
            profile_code=Coalesce(
                F("user__biometric_profile__profile_code"), Value("(no profile)")
            ),
            profile_status=Coalesce(F("user__biometric_profile__status"), Value("-")),
            point_name=Coalesce(F("access_point__name"), Value("UNKNOWN")),
            sensor_name=Coalesce(F("sensor__sensor_code"), Value("-")),
            rejections_so_far=Coalesce(Subquery(rejections_so_far), 0),
        )
        .values(
            "event_code", "timestamp", "username", "employee_name", "department",
            "profile_code", "profile_status", "point_name", "sensor_name", "success",
            "match_score", "status", "previous_timestamp", "rejections_so_far",
        )
        .order_by("-timestamp")[:values["row_limit"]]         # Take(n)
    )

    rows = []
    for event in journal:
        previous = event["previous_timestamp"]
        rows.append({
            **event,
            "access_point": event["point_name"],
            "sensor_code": event["sensor_name"],
            "result": "GRANTED" if event["success"] else "DENIED",
            "minutes_since_previous": (
                None if previous is None
                else rounded((event["timestamp"] - previous).total_seconds() / 60, 1)
            ),
        })
    return rows


Q_AUDIT_JOURNAL = OrmQuery(
    key="audit_journal",
    title="Detailed verification journal",
    category="Security",
    purpose=(
        "The full audit log in a readable form: employee, profile, access "
        "point, sensor, outcome, the time elapsed since that employee's "
        "previous attempt and the number of rejections collected so far."
    ),
    techniques=(
        "relations across 5 tables in one query | Window(Lag(...)) | "
        "Subquery + OuterRef | Coalesce | slicing a QuerySet = LIMIT"
    ),
    params=(
        QueryParam("days", "Period, days", 365, min_value=1, max_value=36500),
        QueryParam("row_limit", "Rows to show", 100, min_value=1, max_value=5000),
    ),
    columns=(
        "event_code", "timestamp", "username", "employee_name", "department",
        "profile_code", "profile_status", "access_point", "sensor_code",
        "result", "match_score", "status", "minutes_since_previous",
        "rejections_so_far",
    ),
    build=build_audit_journal,
)


# ---------------------------------------------------------------------------
# 10. Block risky biometric profiles (UPDATE)
# ---------------------------------------------------------------------------
def build_block_risky_profiles(values):
    """QuerySet.update() - the ORM counterpart of ExecuteUpdate."""
    risky_users = (
        VerificationEvent.objects
        .filter(
            success=False,
            match_score__lt=values["max_score"],
            timestamp__gte=since(values["days"]),
        )
        .values("user_id")                                    # GroupBy(user)
        .annotate(rejections=Count("pk"))
        .filter(rejections__gte=values["min_rejections"])     # HAVING
        .values("user_id")
    )
    return (
        BiometricProfile.objects
        .filter(status=BiometricProfile.Status.ACTIVE, user_id__in=Subquery(risky_users))
        .update(status=BiometricProfile.Status.BLOCKED, updated_at=timezone.now())
    )


def after_block_risky_profiles(values):
    """The profiles that are blocked once the update has been applied."""
    rejections = (
        VerificationEvent.objects
        .filter(user_id=OuterRef("user_id"), success=False)
        .values("user_id")
        .annotate(total=Count("pk"))
        .values("total")
    )
    return (
        BiometricProfile.objects
        .filter(status=BiometricProfile.Status.BLOCKED)
        .values("profile_code", "status", "updated_at", username=F("user__username"))
        .annotate(
            employee_name=full_name("user__"),
            total_rejections=Coalesce(Subquery(rejections), 0),
        )
        .order_by("-updated_at", "profile_code")
    )


Q_BLOCK_RISKY = OrmQuery(
    key="block_risky_profiles",
    title="Block risky biometric profiles",
    category="Maintenance (writes data)",
    kind="UPDATE",
    requires_admin=True,
    confirm="Block every active profile whose owner has repeated low-score rejections?",
    purpose=(
        "Sets status = BLOCKED for active profiles whose owner collected at least "
        "N rejections with a match score below the threshold in the chosen period."
    ),
    techniques=(
        "QuerySet.update() = ExecuteUpdate | __in=Subquery(...) | "
        "GroupBy + HAVING inside the subquery | runs in a transaction"
    ),
    params=(
        QueryParam("max_score", "Rejection counts if score below", 60, kind="float",
                   min_value=0, max_value=100),
        QueryParam("min_rejections", "Rejections required", 1, min_value=1, max_value=100),
        QueryParam("days", "Period, days", 365, min_value=1, max_value=36500),
    ),
    columns=(),
    build=build_block_risky_profiles,
    after=after_block_risky_profiles,
    after_columns=(
        "profile_code", "status", "username", "employee_name", "updated_at",
        "total_rejections",
    ),
    after_caption="Profiles currently blocked",
)


# ---------------------------------------------------------------------------
# 11. Activate well-enrolled pending profiles (UPDATE)
# ---------------------------------------------------------------------------
def build_activate_pending_profiles(values):
    """An update driven by one positive and one negative subquery."""
    well_enrolled = (
        BiometricTemplate.objects
        .filter(
            biometry_type=BiometricTemplate.BiometryType.FACE,
            quality_score__gte=values["min_quality"],
        )
        .values("profile_id")
        .annotate(templates=Count("pk"))
        .filter(templates__gte=1)
        .values("profile_id")
    )
    recently_rejected = (
        VerificationEvent.objects
        .filter(success=False, timestamp__gte=since(values["days"]))
        .values("user_id")
    )
    return (
        BiometricProfile.objects
        .filter(status=BiometricProfile.Status.PENDING, pk__in=Subquery(well_enrolled))
        .exclude(user_id__in=Subquery(recently_rejected))     # NOT EXISTS
        .update(status=BiometricProfile.Status.ACTIVE, updated_at=timezone.now())
    )


def after_activate_pending_profiles(values):
    """The active profiles, with the quality of their best face template."""
    best_face = (
        BiometricTemplate.objects
        .filter(profile=OuterRef("pk"), biometry_type=BiometricTemplate.BiometryType.FACE)
        .values("profile")
        .annotate(best=Max("quality_score"))
        .values("best")
    )
    return (
        BiometricProfile.objects
        .filter(status=BiometricProfile.Status.ACTIVE)
        .values("profile_code", "status", "updated_at", username=F("user__username"))
        .annotate(employee_name=full_name("user__"), best_face_quality=Subquery(best_face))
        .order_by("-updated_at", "profile_code")
    )


Q_ACTIVATE_PENDING = OrmQuery(
    key="activate_pending_profiles",
    title="Activate well-enrolled pending profiles",
    category="Maintenance (writes data)",
    kind="UPDATE",
    requires_admin=True,
    confirm="Activate the pending profiles that already have a good face template?",
    purpose=(
        "Moves a profile from PENDING to ACTIVE once it owns a face template of "
        "sufficient quality and its owner collected no rejection in the period."
    ),
    techniques=(
        "QuerySet.update() | pk__in=Subquery(GroupBy + HAVING) | "
        "exclude(...) = NOT EXISTS | runs in a transaction"
    ),
    params=(
        QueryParam("min_quality", "Minimum face template quality", 85, kind="float",
                   min_value=0, max_value=100),
        QueryParam("days", "No rejections within, days", 30, min_value=1, max_value=36500),
    ),
    columns=(),
    build=build_activate_pending_profiles,
    after=after_activate_pending_profiles,
    after_columns=(
        "profile_code", "status", "username", "employee_name", "updated_at",
        "best_face_quality",
    ),
    after_caption="Profiles currently active",
)


# ---------------------------------------------------------------------------
# 12. Purge stale verification events (DELETE)
# ---------------------------------------------------------------------------
def build_purge_old_events(values):
    """QuerySet.delete() - the ORM counterpart of ExecuteDelete."""
    last_attempt = (
        VerificationEvent.objects
        .filter(user_id=OuterRef("user_id"))                  # correlated MAX
        .values("user_id")
        .annotate(latest=Max("timestamp"))
        .values("latest")[:1]
    )
    deleted, _ = (
        VerificationEvent.objects
        .filter(success=True, timestamp__lt=since(values["days"]))
        .exclude(timestamp=Subquery(last_attempt))            # keep the last event
        .delete()
    )
    return deleted


def after_purge_old_events(values):
    """One summary row describing the audit log after the cleanup."""
    return [
        VerificationEvent.objects.aggregate(
            events_left=Count("pk"),
            granted_left=Count("pk", filter=Q(success=True)),
            denied_left=Count("pk", filter=Q(success=False)),
            oldest_event=Min("timestamp"),
            newest_event=Max("timestamp"),
        )
    ]


Q_PURGE_EVENTS = OrmQuery(
    key="purge_old_events",
    title="Purge stale verification events",
    category="Maintenance (writes data)",
    kind="DELETE",
    requires_admin=True,
    confirm="Permanently delete successful verification events older than the retention period?",
    purpose=(
        "Retention cleanup: removes successful events older than N days, but keeps "
        "every rejection and the most recent event of each employee as evidence."
    ),
    techniques=(
        "QuerySet.delete() = ExecuteDelete | exclude(... Subquery(Max)) | "
        "aggregate() for the summary | runs in a transaction"
    ),
    params=(
        QueryParam("days", "Retention period, days", 3650, min_value=1, max_value=36500),
    ),
    columns=(),
    build=build_purge_old_events,
    after=after_purge_old_events,
    after_columns=(
        "events_left", "granted_left", "denied_left", "oldest_event", "newest_event",
    ),
    after_caption="Audit log after the cleanup",
)


ORM_QUERIES = (
    Q_EMPLOYEE_RISK,
    Q_ACCESS_POINT_LOAD,
    Q_HOURLY_LOAD,
    Q_ENROLMENT_GAPS,
    Q_SENSOR_HEALTH,
    Q_BRUTE_FORCE,
    Q_DEPARTMENT_REPORT,
    Q_IDLE_INVENTORY,
    Q_AUDIT_JOURNAL,
    Q_BLOCK_RISKY,
    Q_ACTIVATE_PENDING,
    Q_PURGE_EVENTS,
)

QUERIES_BY_KEY = {query.key: query for query in ORM_QUERIES}

CATEGORY_ORDER = (
    "Analytics",
    "Security",
    "Diagnostics",
    "Data quality",
    "Reports",
    "Maintenance (writes data)",
)


def get_query(key):
    """Return the query registered under ``key`` or raise :class:`QueryError`."""
    try:
        return QUERIES_BY_KEY[key]
    except KeyError:
        raise QueryError(f"Unknown query: '{key}'.")


def grouped_queries():
    """Return [(category, [OrmQuery, ...]), ...] in the declared category order."""
    groups = []
    for category in CATEGORY_ORDER:
        items = [query for query in ORM_QUERIES if query.category == category]
        if items:
            groups.append((category, items))
    return groups
