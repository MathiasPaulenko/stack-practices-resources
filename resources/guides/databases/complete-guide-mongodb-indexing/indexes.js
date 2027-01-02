// Index creation patterns used by the guide.
// Run against a scratch database: mongosh --file indexes.js

// Unique constraint, not just a lookup accelerator.
db.users.createIndex({ email: 1 }, { unique: true, name: "users_email_unique" });

// ESR for this shape:
// filter: { status: "paid", total: { $gte: 700 } }
// sort:   { createdAt: -1 }
db.orders.createIndex(
  { status: 1, createdAt: -1, total: 1 },
  { name: "esr_status_created_total" }
);

// Covered projection: email and lastLogin can come from the index.
db.users.createIndex(
  { status: 1, email: 1, lastLogin: -1 },
  { name: "covered_status_email_lastlogin" }
);

// Partial index: smaller, but usable only when the query guarantees the predicate.
db.users.createIndex(
  { email: 1 },
  {
    name: "partial_active_email",
    partialFilterExpression: { status: "active" }
  }
);

// TTL: expiry is asynchronous; the sweeper is not a precise deletion timer.
db.sessions.createIndex(
  { createdAt: 1 },
  { name: "sessions_created_ttl", expireAfterSeconds: 86400 }
);

// Narrow-use types.
db.articles.createIndex(
  { title: "text", body: "text" },
  { name: "articles_text", weights: { title: 10, body: 1 }, default_language: "english" }
);
db.stores.createIndex({ location: "2dsphere" }, { name: "stores_location_2dsphere" });
db.products.createIndex({ "attributes.$**": 1 }, { name: "products_attributes_wildcard" });
db.events.createIndex({ shardUser: "hashed" }, { name: "events_sharduser_hashed" });
