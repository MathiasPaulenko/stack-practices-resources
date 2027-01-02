db.getSiblingDB("app").runCommand({
  collMod: "users",
  index: { name: "status_lookup", hidden: true }
});

db.users.find({ status: "suspended" }).explain("executionStats");

db.getSiblingDB("app").runCommand({
  collMod: "users",
  index: { name: "status_lookup", hidden: false }
});
