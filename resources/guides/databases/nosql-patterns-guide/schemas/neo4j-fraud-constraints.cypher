CREATE CONSTRAINT customer_id_unique IF NOT EXISTS
FOR (c:Customer) REQUIRE c.id IS UNIQUE;
CREATE CONSTRAINT device_id_unique IF NOT EXISTS
FOR (d:Device) REQUIRE d.id IS UNIQUE;
CREATE CONSTRAINT address_id_unique IF NOT EXISTS
FOR (a:Address) REQUIRE a.id IS UNIQUE;
CREATE CONSTRAINT payment_instrument_id_unique IF NOT EXISTS
FOR (p:PaymentInstrument) REQUIRE p.id IS UNIQUE;

// Example neighborhood probe used in the guide:
// MATCH (o:Order {id: "order-1000"})-[:PLACED_BY]->(c:Customer)
// MATCH path = (c)-[:USED_DEVICE|SHIPPED_TO|PAID_WITH*1..3]-(shared)
// RETURN shared, length(path) AS distance LIMIT 25;

// Browser visualization variant:
// MATCH path = (o:Order {id: "order-1000"})-[:PLACED_BY]->(c:Customer)-[:USED_DEVICE|SHIPPED_TO|PAID_WITH*1..3]-(shared)
// RETURN path LIMIT 25;
