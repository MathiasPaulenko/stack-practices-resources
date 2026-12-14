// Sequelize paranoid soft-delete harness.
// Runs against the disposable PostgreSQL service from docker-compose and writes
// results/orm_javascript.json plus a text log.
const fs = require("node:fs");
const path = require("node:path");
const assert = require("node:assert/strict");
const { Sequelize, DataTypes, Model, QueryTypes } = require("sequelize");

const statements = [];
const sequelize = new Sequelize(
  process.env.DATABASE_URL || "postgresql://demo:demo_pass@localhost:5432/soft_deletes_demo",
  {
    dialect: "postgres",
    logging: (sql) => statements.push(String(sql).replace(/^Executing \(default\):\s*/, "")),
  }
);

class User extends Model {}
class Post extends Model {}

const paranoidOptions = {
  sequelize,
  paranoid: true,
  timestamps: true,
  createdAt: false,
  updatedAt: false,
  underscored: true,
};

User.init(
  {
    id: { type: DataTypes.BIGINT, primaryKey: true, autoIncrement: true },
    email: { type: DataTypes.STRING(255), allowNull: false },
    name: { type: DataTypes.STRING(255), allowNull: true },
    deletedAt: { type: DataTypes.DATE, field: "deleted_at", allowNull: true },
    deletedBy: { type: DataTypes.STRING(100), field: "deleted_by", allowNull: true },
  },
  { ...paranoidOptions, modelName: "User", tableName: "users" }
);

Post.init(
  {
    id: { type: DataTypes.BIGINT, primaryKey: true, autoIncrement: true },
    userId: { type: DataTypes.BIGINT, field: "user_id", allowNull: false },
    title: { type: DataTypes.STRING(255), allowNull: false },
    body: { type: DataTypes.TEXT, allowNull: true },
    deletedAt: { type: DataTypes.DATE, field: "deleted_at", allowNull: true },
    deletedBy: { type: DataTypes.STRING(100), field: "deleted_by", allowNull: true },
  },
  { ...paranoidOptions, modelName: "Post", tableName: "posts" }
);

User.hasMany(Post, { foreignKey: "userId" });
Post.belongsTo(User, { foreignKey: "userId" });

function pickSql(statements, startsWith, ...needles) {
  return statements.find((statement) => {
    const normalized = statement.trim().toLowerCase();
    return normalized.startsWith(startsWith.toLowerCase())
      && needles.every((needle) => normalized.includes(needle.toLowerCase()));
  }) || "";
}

function resultsDir() {
  const dir = process.env.RESULTS_DIR || "results";
  fs.mkdirSync(dir, { recursive: true });
  return dir;
}

async function main() {
  await sequelize.authenticate();

  const ana = await User.create({ email: "ana@example.com", name: "Ana" });
  const carlos = await User.create({ email: "carlos@example.com", name: "Carlos" });
  await Post.create({ userId: carlos.id, title: "active post" });
  const deletedPost = await Post.create({ userId: carlos.id, title: "deleted post" });
  const temp = await User.create({ email: "temp@example.com", name: "Temp" });

  await ana.update({ deletedBy: "admin" });
  await ana.destroy();
  await deletedPost.update({ deletedBy: "admin" });
  await deletedPost.destroy();
  await temp.destroy({ force: true });

  const visibleUsers = await User.findAll({ order: [["id", "ASC"]] });
  const carlosRow = await User.findOne({
    where: { email: "carlos@example.com" },
    include: [{ model: Post }],
  });
  const activePostsForCarlos = carlosRow.Posts.length;
  const includeDeletedUsers = await User.findAll({ paranoid: false });
  const rawRows = await sequelize.query("SELECT count(*) AS count FROM users", {
    type: QueryTypes.SELECT,
  });
  const rawSqlUsers = Number(rawRows[0].count);
  const actorRowsResult = await sequelize.query(
    "SELECT (SELECT count(*) FROM users WHERE email = 'ana@example.com' AND deleted_by = 'admin')"
      + " + (SELECT count(*) FROM posts WHERE title = 'deleted post' AND deleted_by = 'admin') AS count",
    { type: QueryTypes.SELECT }
  );
  const actorRows = Number(actorRowsResult[0].count);

  const selectStatements = statements.filter((sql) => sql.trim().toUpperCase().startsWith("SELECT"));
  const updateStatements = statements.filter((sql) => sql.trim().toUpperCase().startsWith("UPDATE"));
  const deleteStatements = statements.filter((sql) => sql.trim().toUpperCase().startsWith("DELETE"));

  const evidence = {
    orm: "Sequelize",
    version: require("sequelize/package.json").version,
    visible_users_after_delete: visibleUsers.length,
    active_posts_for_carlos: activePostsForCarlos,
    include_deleted_users: includeDeletedUsers.length,
    raw_sql_users: rawSqlUsers,
    actor_rows: actorRows,
    select_filter_passed: visibleUsers.length === 1 && selectStatements.some((sql) => sql.includes("deleted_at") && sql.includes("IS NULL")),
    relationship_filter_passed: activePostsForCarlos === 1,
    escape_hatch_passed: includeDeletedUsers.length === 2,
    raw_sql_bypassed: rawSqlUsers === 2,
    hard_delete_observed: deleteStatements.some((sql) => sql.includes("users")),
    actor_recorded: actorRows === 2,
    soft_delete_mode: "destroy()",
    actor_write_mode: "separate update() before destroy()",
    escape_hatch_mode: "paranoid:false",
    hard_delete_mode: "destroy({ force:true })",
    select_sql: selectStatements.slice(-2),
    update_sql: updateStatements,
    delete_sql: deleteStatements,
    sql_statements: statements,
  };

  const out = resultsDir();
  assert.equal(evidence.select_filter_passed, true);
  assert.equal(evidence.relationship_filter_passed, true);
  assert.equal(evidence.escape_hatch_passed, true);
  assert.equal(evidence.raw_sql_bypassed, true);
  assert.equal(evidence.hard_delete_observed, true);
  assert.equal(evidence.actor_recorded, true);

  fs.writeFileSync(path.join(out, "orm_javascript.json"), JSON.stringify(evidence, null, 2));
  const logLines = [
    `Sequelize ${evidence.version}`,
    `visible_users_after_delete=${visibleUsers.length}`,
    `active_posts_for_carlos=${activePostsForCarlos}`,
    `include_deleted_users=${includeDeletedUsers.length}`,
    `raw_sql_users=${rawSqlUsers}`,
    `actor_rows=${actorRows}`,
    "",
    "Representative SQL:",
    pickSql(statements, "update", '"users"', "deleted_at"),
    pickSql(statements, "select", 'from "users"', "deleted_at", "is null"),
    pickSql(statements, "delete", '"users"'),
  ];
  fs.writeFileSync(path.join(out, "orm-javascript.log"), logLines.join("\n"));
  console.log(logLines.join("\n"));

  await sequelize.close();
}

main().catch((error) => {
  console.error(error);
  process.exitCode = 1;
});
