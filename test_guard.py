import pytest
from guard import validate, extract_sql, UnsafeSQL
ALLOWED = {"customers", "orders", "orderitems"}

def test_ok():
    validate("SELECT TOP 5 * FROM Customers", ALLOWED)

@pytest.mark.parametrize("bad", [
    "DELETE FROM Customers",
    "SELECT 1; DROP TABLE Customers",
    "SELECT * FROM Secrets",
    "SELECT * INTO x FROM Customers",
    "EXEC xp_cmdshell 'dir'",
])
def test_blocked(bad):
    with pytest.raises(UnsafeSQL):
        validate(bad, ALLOWED)

def test_extract():
    assert extract_sql("text\n```sql\nSELECT 1;\n```") == "SELECT 1"