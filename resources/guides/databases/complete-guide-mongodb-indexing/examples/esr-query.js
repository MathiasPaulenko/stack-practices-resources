db.orders.createIndex(
  { status: 1, createdAt: -1, total: 1 },
  { name: "esr_status_created_total" }
);

db.orders.find({
  status: "paid",
  total: { $gte: 700 }
}).sort({ createdAt: -1 }).limit(200)
  .hint("esr_status_created_total")
  .explain("executionStats");
