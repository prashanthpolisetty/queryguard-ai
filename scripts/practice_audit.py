"""Independent practice-only checks for extra monetary and inventory claims."""

import re
from decimal import ROUND_HALF_UP, Decimal

from openpyxl import load_workbook


class Audit:
    def __init__(self, path):
        book = load_workbook(path, read_only=True, data_only=True)

        def rows(name):
            it = book[name].values
            fields = next(it)
            return [dict(zip(fields, row)) for row in it]

        products = {r["product_id"]: r for r in rows("products")}
        self.variants = [dict(products[v["product_id"]], **v) for v in rows("variants")]
        self.stores = rows("stores")
        self.stock = {
            (r["store_id"], r["variant_id"]): r["qty_available"] for r in rows("stock")
        }
        self.orders = {r["order_id"]: r for r in rows("orders")}
        self.lines = rows("order_items")
        book.close()

    def check(self, answer):
        a = re.sub(r"(?<=\d),(?=\d)", "", answer.lower())
        order = re.search(r"\border (\d+)", a)
        if order:
            oid = int(order[1])
            if oid not in self.orders:
                return "unknown order"
            for label, value in re.findall(r"\b(unit price|total) (\d+)", a):
                actual = (
                    {r["unit_price"] for r in self.lines if r["order_id"] == oid}
                    if label == "unit price"
                    else {self.orders[oid]["order_total"]}
                )
                if int(value) not in actual:
                    return "transaction amount"
        for part in a.split(". "):
            price = re.search(r"(?<!unit )\bprice (\d+)", part)
            availability = re.search(r"\b(\d+) available", part)
            if not price and not availability:
                continue
            candidates = [
                v
                for v in self.variants
                if v["product_name"].lower() in part and v["size"].lower() in part
            ]
            if price:
                candidates = [
                    v
                    for v in candidates
                    if v["sale_price"] == int(price[1])
                    and v["colour"].lower() in part
                    and v["is_sellable"]
                    and v["status"] == "active"
                ]
                if not candidates:
                    return "variant or price"
                multiple = re.search(r"(\d+) [^\d ] (\d+) = (\d+)", part)
                if multiple and int(multiple[1]) * int(multiple[2]) != int(multiple[3]):
                    return "extended total"
                discount = re.search(r"(\d+) off (\d+) \((\d+)%\)", part)
                if discount:
                    delta, base, pct = map(int, discount.groups())
                    if (
                        not any(v["mrp"] == base for v in candidates)
                        or delta != base - int(price[1])
                        or not base
                        or pct
                        != (Decimal(delta) * 100 / base).quantize(
                            Decimal(1), rounding=ROUND_HALF_UP
                        )
                    ):
                        return "discount"
                if "no discount" in part and not any(
                    v["mrp"] == v["sale_price"] for v in candidates
                ):
                    return "discount"
            if availability:
                stores = [
                    s["store_id"]
                    for s in self.stores
                    if s["store_name"].lower() in part
                ]
                if not any(
                    self.stock.get((store, v["variant_id"])) == int(availability[1])
                    for store in stores
                    for v in candidates
                ):
                    return "stock by store and variant"
        return None
