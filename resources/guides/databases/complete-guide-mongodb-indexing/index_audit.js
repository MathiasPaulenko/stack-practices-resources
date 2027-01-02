// Index operations audit: usage, size, and hide-before-drop rehearsal.
// Run with mongosh against a scratch or pre-production deployment.

// Usage counters since server start or last index build.
db.users.aggregate([{ $indexStats: {} }]);

// Inventory and approximate per-index sizes.
db.users.getIndexes();
db.users.stats().indexSizes;

// Hide the index before dropping it. The index is still maintained,
// so unhiding is instant if the planner regression is worse than expected.
db.getSiblingDB("app").runCommand({
  collMod: "users",
  index: { name: "status_lookup", hidden: true }
});

// Measure the affected query shapes here, then either drop or restore.
db.getSiblingDB("app").runCommand({
  collMod: "users",
  index: { name: "status_lookup", hidden: false }
});
