import pyodbc
import os
from dotenv import load_dotenv
from dataclasses import dataclass, field, asdict
import re,decimal,datetime


load_dotenv()

SENSITIVE = re.compile(r"(password|pwd|secret|token|ssn|email|phone|mobile|card|salary)", re.I)
def get_connection_str():

    return (
        "DRIVER={ODBC Driver 18 for SQL Server};"
        f"SERVER={os.environ['MSSQL_SERVER']};"
        f"DATABASE={os.environ['MSSQL_DATABASE']};"
        f"UID={os.environ['MSSQL_USER']};"
        f"PWD={os.environ['MSSQL_PASSWORD']};"
        "Encrypt=yes;TrustServerCertificate=yes;"
        "ApplicationIntent=ReadOnly;"
    )

def execute_select(sql: str, max_rows: int = 200, timeout: int = 30, offset: int = 0):
    """Run a SELECT and return one page: rows [offset, offset+max_rows). `truncated` = more rows exist."""
    conn = pyodbc.connect(get_connection_str(), timeout=10)
    try:
        conn.timeout = timeout
        cursor = conn.cursor()
        cursor.execute(sql)
        columns = [d[0] for d in cursor.description]
        skipped = 0
        while skipped < offset:  # read-only skip; avoids rewriting the SQL with OFFSET/FETCH
            chunk = cursor.fetchmany(min(5000, offset - skipped))
            if not chunk:
                break
            skipped += len(chunk)
        rows = cursor.fetchmany(max_rows + 1)
        truncated = len(rows) > max_rows
        return columns, [[_clean(v) for v in r] for r in rows[:max_rows]], truncated
    finally:
        conn.rollback()
        conn.close()


def stream_select(sql: str, batch: int = 2000, timeout: int = 600):
    """Return (columns, generator of cleaned rows) for exporting large results without loading them all."""
    conn = pyodbc.connect(get_connection_str(), timeout=10)
    conn.timeout = timeout
    cursor = conn.cursor()
    try:
        cursor.execute(sql)
        columns = [d[0] for d in cursor.description]
    except Exception:
        conn.close()
        raise

    def rows():
        try:
            while True:
                chunk = cursor.fetchmany(batch)
                if not chunk:
                    break
                for r in chunk:
                    yield [_clean(v) for v in r]
        finally:
            conn.rollback()
            conn.close()

    return columns, rows()

def get_table_names() -> set[str]:
    rows = run_query("SELECT TABLE_NAME FROM INFORMATION_SCHEMA.TABLES WHERE TABLE_TYPE = 'BASE TABLE'")
    return {r[0].lower() for r in rows}


def run_query(sql: str, params=()):
    conn = None
    try:
        conn = pyodbc.connect(get_connection_str(), timeout=10)
        cursor = conn.cursor()
        cursor.execute(sql, params)
        return cursor.fetchall()

    except pyodbc.Error as err:
        print(f"Database connection failed: {err}")
        raise
    finally:
        if conn:
            conn.close()




@dataclass
class Column:
    name: str
    data_type: str
    nullable: bool


@dataclass
class ForeignKey:
    column: str
    ref_schema: str
    ref_table: str
    ref_column: str


@dataclass
class Table:
    schema: str
    name: str
    columns: list[Column] = field(default_factory=list)
    foreign_keys: list[ForeignKey] = field(default_factory=list)
    samples: list[dict] = field(default_factory=list)

    def to_dict(self):
        return asdict(self)



def _clean(v):
    if isinstance(v,decimal.Decimal):return float(v)
    if isinstance(v, (datetime.date, datetime.datetime, datetime.time)): return v.isoformat()
    if isinstance(v, (bytes, bytearray)): return "<binary>"
    return v if v is None or isinstance(v, (int, float, str, bool)) else str(v)

def get_samples(t: Table, n: int = 3) -> list[dict]:
    cols = [c.name for c in t.columns
            if not SENSITIVE.search(c.name) and c.data_type not in ("varbinary", "binary", "image", "xml")]
    if not cols:
        return []
    col_sql = ", ".join(f"[{c}]" for c in cols)
    try:
        rows = run_query(f"SELECT TOP {n} {col_sql} FROM [{t.schema}].[{t.name}]")
    except pyodbc.Error:
        return []
    return [{c: _clean(v) for c, v in zip(cols, r)} for r in rows]
def get_tables() -> list[Table]:
    tables: dict[tuple, Table] = {}

    # 1) tables + columns
    rows = run_query("""
        SELECT c.TABLE_SCHEMA, c.TABLE_NAME, c.COLUMN_NAME, c.DATA_TYPE, c.IS_NULLABLE
        FROM INFORMATION_SCHEMA.COLUMNS c
        JOIN INFORMATION_SCHEMA.TABLES t
          ON t.TABLE_SCHEMA = c.TABLE_SCHEMA AND t.TABLE_NAME = c.TABLE_NAME
        WHERE t.TABLE_TYPE = 'BASE TABLE'
        ORDER BY c.TABLE_SCHEMA, c.TABLE_NAME, c.ORDINAL_POSITION
    """)
    for schema, table, col, dtype, nullable in rows:
        t = tables.setdefault((schema, table), Table(schema, table))
        t.columns.append(Column(col, dtype, nullable == "YES"))

    # 2) foreign keys
    rows = run_query("""
        SELECT OBJECT_SCHEMA_NAME(fkc.parent_object_id), OBJECT_NAME(fkc.parent_object_id), pc.name,
               OBJECT_SCHEMA_NAME(fkc.referenced_object_id), OBJECT_NAME(fkc.referenced_object_id), rc.name
        FROM sys.foreign_key_columns fkc
        JOIN sys.columns pc ON pc.object_id = fkc.parent_object_id AND pc.column_id = fkc.parent_column_id
        JOIN sys.columns rc ON rc.object_id = fkc.referenced_object_id AND rc.column_id = fkc.referenced_column_id
    """)
    for schema, table, col, rschema, rtable, rcol in rows:
        t = tables.get((schema, table))
        if t:
            t.foreign_keys.append(ForeignKey(col, rschema, rtable, rcol))
    for t in tables.values():
        t.samples = get_samples(t)
    return list(tables.values())


if __name__ == "__main__":
   for t in get_tables():
    print(t.name, [c.name for c in t.columns])
