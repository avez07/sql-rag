import re
import sqlglot
from sqlglot import exp

FORBIDDEN = (exp.Insert, exp.Update, exp.Delete, exp.Drop, exp.Create,
             exp.Alter, exp.Merge, exp.Command, exp.TruncateTable)

class UnsafeSQL(Exception):
    pass


def extract_sql(text: str) -> str:
    m = re.search(r"```(?:sql)?\s*(.*?)```", text, re.S | re.I)
    return (m.group(1) if m else text).strip().rstrip(";")


def validate(sql: str, allowed_tables: set[str]) -> str:
    try:
        statements = sqlglot.parse(sql, dialect="tsql")
    except sqlglot.errors.ParseError as e:
        raise UnsafeSQL(f"SQL could not be parsed: {e}")

    statements = [s for s in statements if s is not None]
    if len(statements) != 1:
        raise UnsafeSQL("Exactly one statement is allowed")

    tree = statements[0]
    if not isinstance(tree, (exp.Select, exp.Union, exp.With)) and tree.find(exp.Select) is None:
        raise UnsafeSQL("Only SELECT queries are allowed")
    if tree.find(*FORBIDDEN):
        raise UnsafeSQL("Data-changing statements are not allowed")
    if tree.find(exp.Into):
        raise UnsafeSQL("SELECT INTO is not allowed")

    cte_names = {c.alias_or_name.lower() for c in tree.find_all(exp.CTE)}
    for t in tree.find_all(exp.Table):
        name = t.name.lower()
        if t.catalog or (t.db and t.db.lower() != "dbo"):
            raise UnsafeSQL("Only tables in this database's dbo schema are allowed")
        if name not in cte_names and name not in allowed_tables:
            raise UnsafeSQL(f"Table not allowed: {t.name}")

    return sql