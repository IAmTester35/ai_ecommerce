"""Supabase giả trong bộ nhớ, chỉ hỗ trợ các truy vấn mà lớp phân quyền cần."""
from types import SimpleNamespace


class FakeQuery:
    def __init__(self, db, table):
        self._db, self._table = db, table
        self._filters, self._update, self._single = {}, None, False

    def select(self, *_):
        return self

    def update(self, values):
        self._update = values
        return self

    def eq(self, column, value):
        self._filters[column] = value
        return self

    @property
    def not_(self):
        return self

    def is_(self, *_):
        return self

    def limit(self, *_):
        return self

    def maybe_single(self):
        self._single = True
        return self

    def execute(self):
        rows = [
            r for r in self._db.tables.get(self._table, [])
            if all(r.get(c) == v for c, v in self._filters.items())
        ]
        if self._update is not None:
            for row in rows:
                row.update(self._update)
        if self._single:
            return SimpleNamespace(data=rows[0]) if rows else None
        return SimpleNamespace(data=rows)


class FakeSupabase:
    """`tokens` ánh xạ access token -> user id; token lạ bị từ chối như Supabase Auth."""

    def __init__(self, tokens, tables):
        self.tokens, self.tables = tokens, tables
        self.auth = SimpleNamespace(get_user=self._get_user)

    def _get_user(self, token):
        if token not in self.tokens:
            raise ValueError("invalid JWT")
        return SimpleNamespace(user=SimpleNamespace(id=self.tokens[token]))

    def table(self, name):
        return FakeQuery(self, name)
