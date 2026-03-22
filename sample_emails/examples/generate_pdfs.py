"""Generate sample PO PDF files for testing."""
from fpdf import FPDF
import os

OUTPUT_DIR = os.path.dirname(os.path.abspath(__file__))


def create_po_pdf(filename, po_data):
    pdf = FPDF()
    pdf.add_page()
    pdf.set_auto_page_break(auto=True, margin=15)

    # Header
    pdf.set_font("Helvetica", "B", 18)
    pdf.cell(0, 12, "PURCHASE ORDER", align="C", new_x="LMARGIN", new_y="NEXT")
    if po_data.get("urgent"):
        pdf.set_font("Helvetica", "B", 12)
        pdf.set_text_color(200, 0, 0)
        pdf.cell(0, 8, "*** RUSH ORDER ***", align="C", new_x="LMARGIN", new_y="NEXT")
        pdf.set_text_color(0, 0, 0)
    pdf.ln(4)

    # PO Info
    pdf.set_font("Helvetica", "B", 10)
    info_fields = [
        ("PO Number:", po_data["po_number"]),
        ("Date:", po_data["date"]),
        ("Supplier:", po_data["supplier"]),
        ("Supplier Address:", po_data["supplier_address"]),
        ("Buyer:", po_data["buyer"]),
        ("Buyer Company:", po_data["buyer_company"]),
        ("Ship To:", po_data["ship_to"]),
        ("Payment Terms:", po_data["payment_terms"]),
        ("Delivery Date:", po_data["delivery_date"]),
    ]
    for label, value in info_fields:
        pdf.set_font("Helvetica", "B", 10)
        pdf.cell(40, 7, label)
        pdf.set_font("Helvetica", "", 10)
        pdf.cell(0, 7, value, new_x="LMARGIN", new_y="NEXT")
    pdf.ln(4)

    # Line items table header
    pdf.set_font("Helvetica", "B", 9)
    pdf.set_fill_color(220, 220, 220)
    col_widths = [12, 65, 15, 15, 25, 25, 30]
    headers = ["#", "Description", "Qty", "Unit", "Unit Price", "Total", "Code"]
    for w, h in zip(col_widths, headers):
        pdf.cell(w, 8, h, border=1, fill=True)
    pdf.ln()

    # Line items
    pdf.set_font("Helvetica", "", 9)
    for item in po_data["items"]:
        vals = [
            str(item["num"]),
            item["description"],
            str(item["qty"]),
            item["unit"],
            f"${item['unit_price']:.2f}",
            f"${item['total']:.2f}",
            item.get("code", ""),
        ]
        for w, v in zip(col_widths, vals):
            pdf.cell(w, 7, v, border=1)
        pdf.ln()
    pdf.ln(4)

    # Totals
    pdf.set_font("Helvetica", "B", 10)
    for label, amount in po_data["totals"]:
        pdf.cell(130, 7, "")
        pdf.cell(30, 7, label)
        pdf.set_font("Helvetica", "", 10)
        pdf.cell(0, 7, f"${amount:,.2f}", new_x="LMARGIN", new_y="NEXT")
        pdf.set_font("Helvetica", "B", 10)

    # Notes
    if po_data.get("notes"):
        pdf.ln(6)
        pdf.set_font("Helvetica", "B", 10)
        pdf.cell(0, 7, "Notes:", new_x="LMARGIN", new_y="NEXT")
        pdf.set_font("Helvetica", "", 10)
        pdf.multi_cell(0, 6, po_data["notes"])

    path = os.path.join(OUTPUT_DIR, filename)
    pdf.output(path)
    print(f"Created: {path}")


# --- PDF 1: TechParts Electronics (approved) ---
create_po_pdf("po_techparts_electronics.pdf", {
    "po_number": "PO-2026-0090",
    "date": "2026-03-21",
    "supplier": "TechParts Global Inc.",
    "supplier_address": "880 Innovation Dr, San Jose, CA 95134",
    "buyer": "Li Chen",
    "buyer_company": "Meridian Manufacturing LLC",
    "ship_to": "500 Factory Rd, Dallas, TX 75201",
    "payment_terms": "Net 45",
    "delivery_date": "2026-04-10",
    "items": [
        {"num": 1, "description": "ARM Cortex-M4 Microcontroller Board", "qty": 150, "unit": "EA", "unit_price": 28.50, "total": 4275.00, "code": "ELC-MCU-300"},
        {"num": 2, "description": "Ceramic Capacitor 100uF Pack", "qty": 300, "unit": "PK", "unit_price": 12.75, "total": 3825.00, "code": "ELC-CAP-301"},
    ],
    "totals": [("Subtotal:", 8100.00), ("Tax (8.25%):", 668.25), ("Total:", 8768.25)],
    "notes": "Standard restock for electronics lab. RoHS compliance docs on file. Deliver to Building C receiving.",
})

# --- PDF 2: Pacific Raw Materials (approved) ---
create_po_pdf("po_pacific_raw_materials.pdf", {
    "po_number": "PO-2026-0102",
    "date": "2026-03-21",
    "supplier": "Pacific Raw Materials",
    "supplier_address": "3400 Harbor Way, Long Beach, CA 90802",
    "buyer": "David Park",
    "buyer_company": "Meridian Manufacturing LLC",
    "ship_to": "500 Factory Rd, Dallas, TX 75201",
    "payment_terms": "Net 30",
    "delivery_date": "2026-04-03",
    "items": [
        {"num": 1, "description": "Stainless Steel Sheet 4x8 ft", "qty": 15, "unit": "SH", "unit_price": 185.00, "total": 2775.00, "code": "RAW-STL-400"},
        {"num": 2, "description": "Aluminum Rod 1in Diameter", "qty": 60, "unit": "FT", "unit_price": 22.30, "total": 1338.00, "code": "RAW-ALU-401"},
    ],
    "totals": [("Subtotal:", 4113.00), ("Tax (8.25%):", 339.32), ("Total:", 4452.32)],
    "notes": "CoC reference #PRM-COC-2026-458. For Q2 production batch 7B.",
})

# --- PDF 3: GreenBuild Construction (approved) ---
create_po_pdf("po_greenbuild_construction.pdf", {
    "po_number": "PO-2026-0124",
    "date": "2026-03-21",
    "supplier": "GB Materials",
    "supplier_address": "210 Eco Lane, Portland, OR 97201",
    "buyer": "Mike Torres",
    "buyer_company": "Meridian Manufacturing LLC",
    "ship_to": "750 Industrial Pkwy, Dallas, TX 75220",
    "payment_terms": "Net 30",
    "delivery_date": "2026-04-08",
    "items": [
        {"num": 1, "description": "Structural Lumber 2x4x8", "qty": 300, "unit": "PC", "unit_price": 8.50, "total": 2550.00, "code": "CON-LBR-600"},
        {"num": 2, "description": "Eco Insulation Roll R-30", "qty": 25, "unit": "RL", "unit_price": 67.00, "total": 1675.00, "code": "CON-INS-601"},
    ],
    "totals": [("Subtotal:", 4225.00), ("Tax (8.25%):", 348.56), ("Total:", 4573.56)],
    "notes": "Warehouse expansion phase 2. Building code ref #DBC-2026-TX-4412. Deliver to site B.",
})

# --- PDF 4: High value order (flagged - VP/CFO approval needed) ---
create_po_pdf("po_high_value_order.pdf", {
    "po_number": "PO-2026-0131",
    "date": "2026-03-21",
    "supplier": "Acme Industrial Supply",
    "supplier_address": "1200 Commerce Blvd, Austin, TX 78701",
    "buyer": "Sarah Johnson",
    "buyer_company": "Meridian Manufacturing LLC",
    "ship_to": "500 Factory Rd, Dallas, TX 75201",
    "payment_terms": "Net 30",
    "delivery_date": "2026-04-20",
    "items": [
        {"num": 1, "description": "Industrial Welding Kit Pro", "qty": 50, "unit": "EA", "unit_price": 349.99, "total": 17499.50, "code": "IND-WLD-100"},
        {"num": 2, "description": "Safety Helmet Class A", "qty": 500, "unit": "EA", "unit_price": 45.00, "total": 22500.00, "code": "IND-PPE-200"},
    ],
    "totals": [("Subtotal:", 39999.50), ("Tax (8.25%):", 3299.96), ("Total:", 43299.46)],
    "notes": "Large order for new facility buildout. Requires VP approval per procurement policy.",
})

# --- PDF 5: Unknown supplier (flagged) ---
create_po_pdf("po_unknown_supplier.pdf", {
    "po_number": "PO-2026-0143",
    "date": "2026-03-21",
    "supplier": "Delta Precision Tools LLC",
    "supplier_address": "720 Machine Shop Rd, Detroit, MI 48201",
    "buyer": "Tom Martinez",
    "buyer_company": "Meridian Manufacturing LLC",
    "ship_to": "500 Factory Rd, Dallas, TX 75201",
    "payment_terms": "Net 30",
    "delivery_date": "2026-04-05",
    "items": [
        {"num": 1, "description": "CNC End Mill 1/2in Carbide 4-Flute", "qty": 20, "unit": "EA", "unit_price": 34.50, "total": 690.00},
        {"num": 2, "description": "Drill Bit Set HSS 1-13mm", "qty": 10, "unit": "SET", "unit_price": 65.00, "total": 650.00},
        {"num": 3, "description": "Cutting Fluid 5 Gallon", "qty": 4, "unit": "EA", "unit_price": 89.00, "total": 356.00},
    ],
    "totals": [("Subtotal:", 1696.00), ("Tax (8.25%):", 139.92), ("Total:", 1835.92)],
    "notes": "Trial order from new vendor. Recommended by shop floor team. Please initiate supplier onboarding.",
})

# --- PDF 6: Price mismatch (flagged - >5% deviation) ---
create_po_pdf("po_price_mismatch.pdf", {
    "po_number": "PO-2026-0156",
    "date": "2026-03-21",
    "supplier": "Acme Industrial",
    "supplier_address": "1200 Commerce Blvd, Austin, TX 78701",
    "buyer": "Karen Wright",
    "buyer_company": "Meridian Manufacturing LLC",
    "ship_to": "500 Factory Rd, Dallas, TX 75201",
    "payment_terms": "Net 30",
    "delivery_date": "2026-04-10",
    "items": [
        {"num": 1, "description": "Industrial Welding Kit Pro", "qty": 8, "unit": "EA", "unit_price": 389.99, "total": 3119.92, "code": "IND-WLD-100"},
        {"num": 2, "description": "Safety Helmet Class A", "qty": 30, "unit": "EA", "unit_price": 51.50, "total": 1545.00, "code": "IND-PPE-200"},
    ],
    "totals": [("Subtotal:", 4664.92), ("Tax (8.25%):", 384.86), ("Total:", 5049.78)],
    "notes": "Supplier notified of Q2 price increase. Prices shown are from updated quote #AIS-Q2026-774.",
})

# --- PDF 7: Rush order (flagged - <3 business days) ---
create_po_pdf("po_rush_order.pdf", {
    "po_number": "PO-2026-0162",
    "date": "2026-03-21",
    "supplier": "Acme Industrial Supply",
    "supplier_address": "1200 Commerce Blvd, Austin, TX 78701",
    "buyer": "James Reed",
    "buyer_company": "Meridian Manufacturing LLC",
    "ship_to": "500 Factory Rd, Dallas, TX 75201",
    "payment_terms": "Net 30",
    "delivery_date": "2026-03-23",
    "urgent": True,
    "items": [
        {"num": 1, "description": "Industrial Welding Kit Pro", "qty": 3, "unit": "EA", "unit_price": 349.99, "total": 1049.97, "code": "IND-WLD-100"},
        {"num": 2, "description": "Safety Helmet Class A", "qty": 20, "unit": "EA", "unit_price": 45.00, "total": 900.00, "code": "IND-PPE-200"},
    ],
    "totals": [("Subtotal:", 1949.97), ("Rush (15%):", 292.50), ("Tax (8.25%):", 185.00), ("Total:", 2427.47)],
    "notes": "EMERGENCY: Production line 4 shutdown. Need immediate delivery. Authorize rush surcharge. Contact James Reed ext 3305.",
})

# --- PDF 8: Suspended supplier (flagged) ---
create_po_pdf("po_suspended_supplier.pdf", {
    "po_number": "PO-2026-0170",
    "date": "2026-03-21",
    "supplier": "Redline Logistics Parts",
    "supplier_address": "9100 Freight Ave, Memphis, TN 38118",
    "buyer": "Tom Martinez",
    "buyer_company": "Meridian Manufacturing LLC",
    "ship_to": "500 Factory Rd, Dallas, TX 75201",
    "payment_terms": "Prepaid",
    "delivery_date": "2026-04-01",
    "items": [
        {"num": 1, "description": "Conveyor Belt Roller Assembly", "qty": 6, "unit": "EA", "unit_price": 215.00, "total": 1290.00},
        {"num": 2, "description": "Drive Chain Heavy Duty 10ft", "qty": 4, "unit": "EA", "unit_price": 178.00, "total": 712.00},
    ],
    "totals": [("Subtotal:", 2002.00), ("Tax:", 0.00), ("Total:", 2002.00)],
    "notes": "Replacement parts for conveyor system. Prepaid via wire transfer as required by vendor terms.",
})

print("\nAll PDFs generated successfully!")
