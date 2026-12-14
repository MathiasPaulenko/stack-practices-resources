# ORM behavior matrix

Generated: 2026-12-14T06:02:14+00:00. Each row comes from the harness outputs in this directory; the raw JSON and SQL logs are beside it.

| Behavior verified on PostgreSQL 16 | SQLAlchemy 2.1.10 | Sequelize 6.37.8 | Hibernate 7.4.17.Final |
|---|---|---|---|
| Soft-delete write | domain_method | destroy() | EntityManager.remove() |
| Normal ORM select | filtered | filtered | filtered |
| Eager relationship load | filtered | filtered | filtered |
| Intentional include-deleted read | execution_options(include_deleted=True) | paranoid:false | native SQL only; @SoftDelete has no ORM-level include-deleted switch |
| Raw SQL against the table | bypassed | bypassed | bypassed |
| deleted_by write | same ORM flush as deleted_at | separate update() before destroy() | separate JPQL UPDATE before EntityManager.remove() |
| Hard delete path | session.delete() remains a hard delete | destroy({ force:true }) | native DELETE or a separate unfiltered admin mapping |
