"""Produz o user_data de inicialização para uma VM Ubuntu 24.04 nova."""
from pathlib import Path

root = Path(__file__).resolve().parent
template = (root / "bootstrap.sh").read_text()
sql = "\n".join((root / name).read_text() for name in ("schema.sql", "test.sql"))
assert template.count("#SQL_FILES") == 1 and "SQL" not in sql.splitlines()
print(template.replace("#SQL_FILES", sql), end="")
