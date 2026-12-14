# Emitted SQL excerpts

Generated: 2026-12-14T06:02:14+00:00. Statements captured by the three harnesses.

## SQLAlchemy 2.1.10

```sql
UPDATE users SET deleted_at=%(deleted_at)s::TIMESTAMP WITH TIME ZONE, deleted_by=%(deleted_by)s::VARCHAR WHERE users.id = %(users_id)s::INTEGER
SELECT users.id, users.email, users.name, users.deleted_at, users.deleted_by
FROM users
WHERE users.deleted_at IS NULL ORDER BY users.id
DELETE FROM users WHERE users.id = %(id)s::INTEGER
```

## Sequelize 6.37.8

```sql
UPDATE "users" SET "deleted_at"=$1 WHERE "id" = $2
SELECT "id", "email", "name", "deleted_at" AS "deletedAt", "deleted_by" AS "deletedBy" FROM "users" AS "User" WHERE ("User"."deleted_at" IS NULL) ORDER BY "User"."id" ASC;
DELETE FROM "users" WHERE "id" = '3'
```

## Hibernate 7.4.17.Final

```sql
update users set deleted_at=localtimestamp where id=? and deleted_at is null
select ue1_0.id,ue1_0.deleted_by,ue1_0.email,ue1_0.name from users ue1_0 where ue1_0.deleted_at is null order by ue1_0.id
DELETE FROM users WHERE email = 'temp@example.com'
```
