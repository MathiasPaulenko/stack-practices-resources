db.users.createIndex(
  { status: 1, email: 1, lastLogin: -1 },
  { name: "covered_status_email_lastlogin" }
);

db.users.find(
  { status: "active" },
  { email: 1, lastLogin: 1, _id: 0 }
).explain("executionStats");
