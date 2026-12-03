"""Execution layer for the ORM queries of the Analytics page.

The view only decides *what* to run, the registry describes *how* the query is
built, and this module runs it and collects everything the page shows:

* the rows, flattened into the column order the registry declares;
* ``rowcount`` and the read-back for a query that modifies data;
* the time the execution took;
* **the SQL the ORM generated**, captured while the query ran.

The capture is the Django counterpart of the ``SqlCaptureInterceptor`` of
Entity Framework: :class:`~django.test.utils.CaptureQueriesContext` switches
the connection to the debug cursor, so every statement Django sends to the
database is recorded with its parameters already bound, regardless of
``DEBUG``.
"""

import time

from django.db import DatabaseError, connection, transaction
from django.test.utils import CaptureQueriesContext

from .orm_queries import QueryError


class QueryResult:
    """Rows, columns and timing of one executed query."""

    def __init__(self, columns, rows, duration_ms, caption=""):
        self.columns = columns
        self.rows = rows
        self.duration_ms = duration_ms
        self.caption = caption

    @property
    def row_count(self):
        return len(self.rows)

    @property
    def column_count(self):
        return len(self.columns)


class ExecutionReport:
    """Everything the page needs to render one button click."""

    def __init__(self, query, values):
        self.query = query
        self.values = values
        self.result = None  # QueryResult of the read query, or of the read-back
        self.rows_affected = None  # set for UPDATE/DELETE
        self.total_duration_ms = 0.0
        self.statements = []  # the SQL the ORM generated, in execution order

    @property
    def used_params(self):
        """[(label, value), ...] - what was actually substituted."""
        return [(param.label, self.values[param.name]) for param in self.query.params]

    @property
    def statement_count(self):
        return len(self.statements)

    @property
    def generated_sql(self):
        """The captured statements as one readable block."""
        return "\n\n".join(
            f"-- {number}. {statement['time']} s\n{statement['sql']}"
            for number, statement in enumerate(self.statements, start=1)
        )


def _tabulate(rows, columns, duration_ms, caption=""):
    """Turn the dictionaries a builder returned into table rows."""
    table = [tuple(row.get(column) for column in columns) for row in rows]
    return QueryResult(list(columns), table, round(duration_ms, 2), caption)


def run_query(query, values):
    """Execute one registered query and return an :class:`ExecutionReport`.

    A read query is materialised straight away; an UPDATE or a DELETE runs
    inside a transaction, reports the number of affected rows and is followed
    by its read-back, so the page can show the data as it looks afterwards.
    """
    report = ExecutionReport(query, values)
    started = time.perf_counter()

    try:
        with CaptureQueriesContext(connection) as captured:
            if not query.is_dml:
                # Власна точка збереження: помилка запиту не "отруює"
                # транзакцію всього HTTP-запиту (ATOMIC_REQUESTS, ЛР 5).
                with transaction.atomic():
                    rows = list(query.build(values))
                report.result = _tabulate(
                    rows, query.columns, (time.perf_counter() - started) * 1000
                )
            else:
                with transaction.atomic():
                    report.rows_affected = query.build(values)
                if query.after is not None:
                    after_started = time.perf_counter()
                    rows = list(query.after(values))
                    report.result = _tabulate(
                        rows,
                        query.after_columns,
                        (time.perf_counter() - after_started) * 1000,
                        query.after_caption,
                    )
    except DatabaseError as exc:
        raise QueryError(f"The database refused the query: {exc}")

    report.statements = [
        statement for statement in captured.captured_queries
        if not statement["sql"].startswith(("SAVEPOINT", "RELEASE SAVEPOINT"))
    ]
    report.total_duration_ms = round((time.perf_counter() - started) * 1000, 2)
    return report
