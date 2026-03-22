# Example Email Texts for PO Processing

Use these as the sender, subject, and body fields when submitting to the webhook.
Each scenario has both a CSV and PDF version. Use either format.

---

## 1. po_techparts_electronics (.csv / .pdf) - Should be APPROVED
- **Sender:** li.chen@meridianmfg.com
- **Subject:** PO-2026-0089 Electronics components restock
- **Body:** Hi, please find attached our monthly electronics restock order. Standard delivery timeline is fine. Thanks, Li.

## 2. po_pacific_raw_materials (.csv / .pdf) - Should be APPROVED
- **Sender:** david.park@meridianmfg.com
- **Subject:** PO-2026-0101 Steel and aluminum order
- **Body:** Attached is the PO for raw materials needed for the Q2 production run. CoC references included. Please confirm lead times. - David

## 3. po_office_supplies (.csv only) - Should be APPROVED (auto-approve under $1000)
- **Sender:** anna.beck@meridianmfg.com
- **Subject:** PO-2026-0115 Office supply reorder
- **Body:** Routine office supplies reorder. Please ship to main office as usual.

## 4. po_greenbuild_construction (.csv / .pdf) - Should be APPROVED
- **Sender:** mike.torres@meridianmfg.com
- **Subject:** PO-2026-0123 Building materials for warehouse expansion
- **Body:** Please process the attached PO for the warehouse expansion project. Delivery to site B loading dock. Contact Jim at ext 2210 for access.

## 5. po_high_value_order (.csv / .pdf) - Should be FLAGGED (exceeds $10k, needs VP approval)
- **Sender:** sarah.johnson@meridianmfg.com
- **Subject:** PO-2026-0130 Large production run materials
- **Body:** Urgent - we need this large order processed for the upcoming production ramp. Please expedite review. - Sarah

## 6. po_unknown_supplier (.csv / .pdf) - Should be FLAGGED (unknown supplier)
- **Sender:** tom.martinez@meridianmfg.com
- **Subject:** PO-2026-0142 New vendor trial order
- **Body:** We're trying out a new supplier for fasteners. Please process and flag for onboarding if needed.

## 7. po_price_mismatch (.csv / .pdf) - Should be FLAGGED (prices deviate >5%)
- **Sender:** karen.wright@meridianmfg.com
- **Subject:** PO-2026-0155 Welding supplies reorder
- **Body:** Attached PO for welding supplies. Note: supplier quoted new pricing this quarter. Please verify against catalog.

## 8. po_rush_order (.csv / .pdf) - Should be FLAGGED (rush delivery <3 business days)
- **Sender:** james.reed@meridianmfg.com
- **Subject:** URGENT PO-2026-0161 Emergency parts needed
- **Body:** RUSH - Production line down. Need these parts delivered ASAP. Authorize any expedite fees necessary. - James

## 9. po_suspended_supplier (.pdf only) - Should be FLAGGED (suspended supplier + prepaid terms)
- **Sender:** tom.martinez@meridianmfg.com
- **Subject:** PO-2026-0170 Conveyor replacement parts
- **Body:** Need replacement parts for the conveyor system. Vendor requires prepaid wire transfer. Please process. - Tom
