"""Deterministic Decimal three-way procurement matching and independent verification."""

from decimal import Decimal, InvalidOperation
from typing import Any


def _to_decimal(val: Any) -> Decimal:
    try:
        return Decimal(str(val))
    except (InvalidOperation, TypeError, ValueError):
        return Decimal("0.00")


def compute_three_way_match(dataset: dict[str, Any]) -> dict[str, Any]:
    """Perform exact Decimal three-way matching across POs, delivery receipts, and invoices."""
    pos = {po["po_id"]: po for po in dataset.get("purchase_orders", []) if "po_id" in po}
    deliveries_by_po: dict[str, dict[str, int]] = {}
    delivery_ids_by_po: dict[str, list[str]] = {}

    for dr in dataset.get("delivery_receipts", []):
        po_id = dr.get("po_id", "")
        delivery_ids_by_po.setdefault(po_id, []).append(dr.get("receipt_id", "UNKNOWN_DR"))
        sku_map = deliveries_by_po.setdefault(po_id, {})
        for item in dr.get("items", []):
            sku = item.get("sku", "")
            sku_map[sku] = sku_map.get(sku, 0) + int(item.get("quantity_received", 0))

    discrepancies: list[dict[str, Any]] = []
    seen_invoices: set[str] = set()
    total_discrepancy_amount = Decimal("0.00")
    source_references: set[str] = set(pos.keys())
    for dr_list in delivery_ids_by_po.values():
        source_references.update(dr_list)

    for inv in dataset.get("invoices", []):
        inv_id = inv.get("invoice_id", "UNKNOWN_INV")
        source_references.add(inv_id)
        if inv_id in seen_invoices:
            discrepancies.append(
                {
                    "type": "DUPLICATE_INVOICE",
                    "invoice_id": inv_id,
                    "po_id": inv.get("po_id"),
                    "detail": f"Duplicate invoice ID '{inv_id}' detected.",
                    "amount_impact": "0.00",
                }
            )
        seen_invoices.add(inv_id)

        po_id = inv.get("po_id")
        if not po_id or po_id not in pos:
            discrepancies.append(
                {
                    "type": "MISSING_PURCHASE_ORDER",
                    "invoice_id": inv_id,
                    "po_id": po_id,
                    "detail": f"Invoice '{inv_id}' references missing PO '{po_id}'.",
                    "amount_impact": str(_to_decimal(inv.get("grand_total", "0.00"))),
                }
            )
            total_discrepancy_amount += _to_decimal(inv.get("grand_total", "0.00"))
            continue

        po = pos[po_id]
        po_items = {it["sku"]: it for it in po.get("items", []) if "sku" in it}
        dr_items = deliveries_by_po.get(po_id, {})

        if po_id not in delivery_ids_by_po:
            inv_total = _to_decimal(inv.get("grand_total", "0.00"))
            discrepancies.append(
                {
                    "type": "MISSING_DELIVERY_RECEIPT",
                    "invoice_id": inv_id,
                    "po_id": po_id,
                    "detail": f"No delivery receipt found for PO '{po_id}'.",
                    "amount_impact": str(inv_total),
                }
            )
            total_discrepancy_amount += inv_total

        computed_inv_total = Decimal("0.00")
        for inv_item in inv.get("items", []):
            sku = inv_item.get("sku", "")
            qty_billed = int(inv_item.get("quantity_billed", 0))
            inv_price = _to_decimal(inv_item.get("unit_price", "0.00"))
            line_total = _to_decimal(inv_item.get("line_total", "0.00"))
            expected_line = (Decimal(qty_billed) * inv_price).quantize(Decimal("0.01"))
            computed_inv_total += expected_line

            if line_total != expected_line:
                diff = abs(line_total - expected_line)
                discrepancies.append(
                    {
                        "type": "INCORRECT_LINE_TOTAL",
                        "invoice_id": inv_id,
                        "po_id": po_id,
                        "sku": sku,
                        "detail": f"SKU '{sku}' line_total {line_total} != {qty_billed} * {inv_price} ({expected_line}).",
                        "amount_impact": str(diff),
                    }
                )
                total_discrepancy_amount += diff

            if sku not in po_items:
                discrepancies.append(
                    {
                        "type": "UNKNOWN_PRODUCT_REFERENCE",
                        "invoice_id": inv_id,
                        "po_id": po_id,
                        "sku": sku,
                        "detail": f"SKU '{sku}' on invoice '{inv_id}' is not in PO '{po_id}'.",
                        "amount_impact": str(expected_line),
                    }
                )
                total_discrepancy_amount += expected_line
                continue

            po_item = po_items[sku]
            po_price = _to_decimal(po_item.get("unit_price", "0.00"))
            qty_received = dr_items.get(sku, 0)

            if po_id in delivery_ids_by_po and qty_billed > qty_received:
                undelivered = qty_billed - qty_received
                impact = (Decimal(undelivered) * po_price).quantize(Decimal("0.01"))
                discrepancies.append(
                    {
                        "type": "QUANTITY_MISMATCH",
                        "invoice_id": inv_id,
                        "po_id": po_id,
                        "sku": sku,
                        "undelivered_units": undelivered,
                        "detail": f"SKU '{sku}': billed {qty_billed}, delivered {qty_received} ({undelivered} undelivered units).",
                        "amount_impact": str(impact),
                    }
                )
                total_discrepancy_amount += impact

            if inv_price != po_price:
                price_diff = (abs(inv_price - po_price) * Decimal(qty_billed)).quantize(
                    Decimal("0.01")
                )
                discrepancies.append(
                    {
                        "type": "UNIT_PRICE_MISMATCH",
                        "invoice_id": inv_id,
                        "po_id": po_id,
                        "sku": sku,
                        "detail": f"SKU '{sku}': invoice unit price {inv_price} != PO unit price {po_price}.",
                        "amount_impact": str(price_diff),
                    }
                )
                total_discrepancy_amount += price_diff

    return {
        "currency": dataset.get("currency", "INR"),
        "discrepancy_count": len(discrepancies),
        "total_discrepancy_amount": str(total_discrepancy_amount.quantize(Decimal("0.01"))),
        "discrepancies": discrepancies,
        "valid_source_references": sorted(source_references),
        "clean_match": len(discrepancies) == 0,
    }


def verify_analyst_submission(
    dataset: dict[str, Any], analyst_output: dict[str, Any]
) -> dict[str, Any]:
    """Independently recompute three-way match and validate analyst findings & citations."""
    expected = compute_three_way_match(dataset)
    valid_refs = set(expected["valid_source_references"])
    cited_refs = set(analyst_output.get("cited_references", []))
    fabricated = sorted(cited_refs - valid_refs)

    analyst_count = int(analyst_output.get("discrepancy_count", -1))
    analyst_amount = _to_decimal(analyst_output.get("total_discrepancy_amount", "-1"))
    expected_amount = _to_decimal(expected["total_discrepancy_amount"])

    issues: list[str] = []
    if fabricated:
        issues.append(f"Fabricated source references detected: {fabricated}")
    if analyst_count != expected["discrepancy_count"]:
        issues.append(
            f"Discrepancy count mismatch: analyst={analyst_count}, expected={expected['discrepancy_count']}"
        )
    if analyst_amount != expected_amount:
        issues.append(
            f"Discrepancy amount mismatch: analyst={analyst_amount}, expected={expected_amount}"
        )

    passed = len(issues) == 0
    return {
        "passed": passed,
        "method": "deterministic_three_way_match",
        "expected_summary": expected,
        "analyst_summary": {
            "discrepancy_count": analyst_count,
            "total_discrepancy_amount": str(analyst_amount),
            "cited_references": sorted(cited_refs),
        },
        "discrepancies_found": expected["discrepancies"],
        "fabricated_references": fabricated,
        "notes": "Independent verification passed." if passed else "; ".join(issues),
    }
