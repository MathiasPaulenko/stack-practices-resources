"""Blatant SRP and OCP violations: one module validates, prices with an
if/elif chain that grows per release, notifies and persists. No static
dependency rule will ever fire here — there is nothing cross-module
about being a mess."""


class OrderService:
    def __init__(self):
        self.orders = []

    def checkout(self, customer: dict, items: list[dict]) -> float:
        if not customer.get("email"):
            raise ValueError("email required")
        subtotal = sum(i["price"] * i["qty"] for i in items)
        coupon = customer.get("coupon")
        if coupon == "percent10":
            total = subtotal * 0.9
        elif coupon == "flat200":
            total = subtotal - 200
        elif coupon == "vip15":
            total = subtotal * 0.85
        elif coupon == "bulk300":
            total = subtotal - 300
        else:
            total = subtotal
        self.orders.append({"customer": customer["name"], "total": total})
        print(f"SMTP -> {customer['email']}: Order confirmed")
        print(f"INSERT INTO orders ... {total}")
        report = "\n".join(f"{o['customer']}: {o['total']}" for o in self.orders)
        print(report)
        return total
