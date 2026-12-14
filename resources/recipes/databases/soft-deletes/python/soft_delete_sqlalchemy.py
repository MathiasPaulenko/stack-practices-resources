"""SQLAlchemy soft-delete harness.

Runs against the disposable PostgreSQL service from docker-compose and writes
results/orm_python.json plus a text log. The model and filter below are the
same implementation quoted in the article.
"""
from __future__ import annotations

import datetime as dt
import json
import os
from pathlib import Path

import sqlalchemy
from sqlalchemy import Column, DateTime, ForeignKey, Integer, String, create_engine, event, select, text
from sqlalchemy.orm import Session, declarative_base, relationship, selectinload, sessionmaker, with_loader_criteria

Base = declarative_base()


class SoftDeleteMixin:
    deleted_at = Column(DateTime(timezone=True), nullable=True)
    deleted_by = Column(String(100), nullable=True)

    def soft_delete(self, deleted_by: str = "system") -> None:
        self.deleted_at = dt.datetime.now(dt.UTC)
        self.deleted_by = deleted_by

    def restore(self) -> None:
        self.deleted_at = None
        self.deleted_by = None


class User(SoftDeleteMixin, Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True)
    email = Column(String(255), nullable=False)
    name = Column(String(255))
    posts = relationship("Post", back_populates="user")


class Post(SoftDeleteMixin, Base):
    __tablename__ = "posts"

    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    title = Column(String(255), nullable=False)
    body = Column(String)
    user = relationship("User", back_populates="posts")


@event.listens_for(Session, "do_orm_execute")
def _hide_deleted_rows(execute_state) -> None:
    if (
        execute_state.is_select
        and not execute_state.is_column_load
        and not execute_state.is_relationship_load
        and not execute_state.execution_options.get("include_deleted", False)
    ):
        execute_state.statement = execute_state.statement.options(
            with_loader_criteria(
                SoftDeleteMixin,
                lambda cls: cls.deleted_at.is_(None),
                include_aliases=True,
            )
        )


def display_sql(statement: str) -> str:
    return chr(10).join(line.rstrip() for line in statement.strip().splitlines())


def pick_sql(statements: list[str], starts_with: str, *needles: str) -> str:
    for statement in statements:
        normalized = statement.strip().lower()
        if normalized.startswith(starts_with.lower()) and all(needle.lower() in normalized for needle in needles):
            return display_sql(statement)
    return ""


def results_dir() -> Path:
    configured = Path(os.environ.get("RESULTS_DIR", "results"))
    configured.mkdir(parents=True, exist_ok=True)
    return configured


def main() -> None:
    database_url = os.environ.get(
        "DATABASE_URL",
        "postgresql+psycopg://demo:demo_pass@localhost:5432/soft_deletes_demo",
    )
    engine = create_engine(database_url)
    statements: list[str] = []

    @event.listens_for(engine, "before_cursor_execute")
    def capture_sql(conn, cursor, statement, parameters, context, executemany) -> None:
        statements.append(statement)

    SessionLocal = sessionmaker(bind=engine, expire_on_commit=False)

    with SessionLocal() as session:
        ana = User(email="ana@example.com", name="Ana")
        carlos = User(email="carlos@example.com", name="Carlos")
        active_post = Post(user=carlos, title="active post")
        deleted_post = Post(user=carlos, title="deleted post")
        temp = User(email="temp@example.com", name="Temp")
        session.add_all([ana, carlos, active_post, deleted_post, temp])
        session.commit()

        ana.soft_delete(deleted_by="admin")
        deleted_post.soft_delete(deleted_by="admin")
        session.commit()

        # SQLAlchemy does not redefine session.delete: this is a real DELETE.
        session.delete(temp)
        session.commit()

    with SessionLocal() as session:
        visible_users = session.scalars(select(User).order_by(User.id)).all()

        carlos_row = session.scalar(
            select(User)
            .where(User.email == "carlos@example.com")
            .options(selectinload(User.posts))
        )
        active_posts_for_carlos = len(carlos_row.posts)

        include_deleted_users = len(
            session.scalars(
                select(User).execution_options(include_deleted=True)
            ).all()
        )
        raw_sql_users = session.execute(text("SELECT count(*) FROM users")).scalar_one()
        actor_rows = session.execute(text(
            "SELECT (SELECT count(*) FROM users WHERE email = 'ana@example.com' AND deleted_by = 'admin')"
            " + (SELECT count(*) FROM posts WHERE title = 'deleted post' AND deleted_by = 'admin')"
        )).scalar_one()

    select_statements = [sql for sql in statements if sql.lstrip().upper().startswith("SELECT")]
    update_statements = [sql for sql in statements if sql.lstrip().upper().startswith("UPDATE")]
    delete_statements = [sql for sql in statements if sql.lstrip().upper().startswith("DELETE")]

    evidence = {
        "orm": "SQLAlchemy",
        "version": sqlalchemy.__version__,
        "visible_users_after_delete": len(visible_users),
        "active_posts_for_carlos": active_posts_for_carlos,
        "include_deleted_users": include_deleted_users,
        "raw_sql_users": raw_sql_users,
        "actor_rows": actor_rows,
        "select_filter_passed": len(visible_users) == 1 and any("deleted_at IS NULL" in sql for sql in select_statements),
        "relationship_filter_passed": active_posts_for_carlos == 1,
        "escape_hatch_passed": include_deleted_users == 2,
        "raw_sql_bypassed": raw_sql_users == 2,
        "hard_delete_observed": any("DELETE FROM users" in sql for sql in delete_statements),
        "actor_recorded": actor_rows == 2,
        "soft_delete_mode": "domain_method",
        "actor_write_mode": "same ORM flush as deleted_at",
        "escape_hatch_mode": "execution_options(include_deleted=True)",
        "hard_delete_mode": "session.delete() remains a hard delete",
        "select_sql": select_statements[-2:],
        "update_sql": update_statements,
        "delete_sql": delete_statements,
        "sql_statements": statements,
    }

    required = [
        evidence["select_filter_passed"],
        evidence["relationship_filter_passed"],
        evidence["escape_hatch_passed"],
        evidence["raw_sql_bypassed"],
        evidence["hard_delete_observed"],
        evidence["actor_recorded"],
    ]
    if not all(required):
        raise AssertionError(f"SQLAlchemy harness failed: {evidence}")

    out = results_dir()
    (out / "orm_python.json").write_text(json.dumps(evidence, indent=2), encoding="utf-8")
    log_lines = [
        f"SQLAlchemy {sqlalchemy.__version__}",
        f"visible_users_after_delete={len(visible_users)}",
        f"active_posts_for_carlos={active_posts_for_carlos}",
        f"include_deleted_users={include_deleted_users}",
        f"raw_sql_users={raw_sql_users}",
        f"actor_rows={actor_rows}",
        "",
        "Representative SQL:",
        pick_sql(statements, "update", "users", "deleted_at"),
        pick_sql(statements, "select", "from users", "deleted_at is null"),
        pick_sql(statements, "delete", "users"),
    ]
    (out / "orm-python.log").write_text("\n".join(log_lines), encoding="utf-8")
    print("\n".join(log_lines))


if __name__ == "__main__":
    main()
