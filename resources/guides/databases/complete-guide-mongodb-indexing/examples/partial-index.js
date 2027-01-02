db.users.createIndex(
  { email: 1 },
  {
    name: "partial_active_email",
    partialFilterExpression: { status: "active" }
  }
);

db.users.find({
  status: "active",
  email: "user0@example.test"
}).explain("executionStats");

db.users.find({
  email: "user0@example.test"
}).explain("executionStats");
