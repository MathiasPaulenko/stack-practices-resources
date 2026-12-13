"""Copy-paste safe query patterns for PostgreSQL with psycopg."""

ALLOWED_SORT_COLUMNS = {
    "name": "name",
    "email": "email",
    "created_at": "created_at",
}


def find_active_users(conn, email):
    """Bind the email value instead of concatenating it into SQL."""
    return conn.execute(
        "SELECT id, name, email FROM users WHERE email = %s AND active = %s",
        (email, True),
    ).fetchall()


def get_users_sorted(conn, sort_by="created_at", sort_dir="desc", limit=20, offset=0):
    """Sort dynamically without accepting arbitrary SQL identifiers."""
    column = ALLOWED_SORT_COLUMNS.get(sort_by)
    if column is None:
        raise ValueError(f"Invalid sort column: {sort_by}")

    normalized_dir = sort_dir.upper()
    if normalized_dir not in {"ASC", "DESC"}:
        raise ValueError(f"Invalid sort direction: {sort_dir}")
    direction = normalized_dir
    query = (
        "SELECT id, name, email, created_at FROM users "
        f"WHERE active = true ORDER BY {column} {direction} "
        "LIMIT %s OFFSET %s"
    )
    return conn.execute(query, (limit, offset)).fetchall()


def escape_like_term(term):
    """Escape LIKE wildcards in a user-controlled search term."""
    return term.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


def search_users_by_name(conn, search_term):
    """Treat % and _ in user input as literal characters."""
    escaped_term = escape_like_term(search_term)
    return conn.execute(
        "SELECT id, name, email FROM users "
        "WHERE name LIKE %s ESCAPE '\\' "
        "ORDER BY name LIMIT %s",
        (f"%{escaped_term}%", 20),
    ).fetchall()
