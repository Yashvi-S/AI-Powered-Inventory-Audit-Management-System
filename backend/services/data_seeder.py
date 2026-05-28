"""Synthetic inventory data generator - Olist-inspired structure adapted for Indian logistics."""
import random
import hashlib
from datetime import datetime, timedelta
from services.database import get_db, execute_write, execute_query
import logging

logger = logging.getLogger(__name__)

# Indian warehouses as per spec
WAREHOUSES = [
    {"warehouse_id": "MUM_DC_01", "warehouse_name": "Mumbai_DC_01", "city": "Mumbai", "state": "Maharashtra", "capacity": 50000, "manager": "Rajesh Sharma"},
    {"warehouse_id": "PUN_FC_02", "warehouse_name": "Pune_FC_02", "city": "Pune", "state": "Maharashtra", "capacity": 35000, "manager": "Anjali Patil"},
    {"warehouse_id": "BLR_HUB_01", "warehouse_name": "Bengaluru_Hub_01", "city": "Bengaluru", "state": "Karnataka", "capacity": 60000, "manager": "Karthik Iyer"},
    {"warehouse_id": "DEL_NCR_WH_01", "warehouse_name": "Delhi_NCR_WH_01", "city": "Gurugram", "state": "Haryana", "capacity": 75000, "manager": "Vikram Singh"},
    {"warehouse_id": "HYD_DC_03", "warehouse_name": "Hyderabad_DC_03", "city": "Hyderabad", "state": "Telangana", "capacity": 40000, "manager": "Priya Reddy"},
    {"warehouse_id": "CHE_FC_04", "warehouse_name": "Chennai_FC_04", "city": "Chennai", "state": "Tamil Nadu", "capacity": 45000, "manager": "Arjun Kumar"},
]

# Olist-inspired categories (Portuguese categories translated to Indian e-commerce context)
CATEGORIES = [
    "electronics", "home_appliances", "furniture_decor", "sports_leisure",
    "health_beauty", "toys", "baby_kids", "fashion_bags",
    "watches_gifts", "computers_accessories", "books_general",
    "auto_accessories", "kitchen_dining", "construction_tools",
    "musical_instruments", "office_supplies", "garden_tools", "pet_supplies",
]

# Product templates - Indian e-commerce style
PRODUCT_TEMPLATES = {
    "electronics": ["Bluetooth Speaker", "Wireless Earbuds", "Power Bank 20000mAh", "USB-C Cable", "HDMI Adapter", "Smart Bulb", "WiFi Router", "Webcam HD"],
    "home_appliances": ["Mixer Grinder", "Induction Cooktop", "Electric Kettle", "Air Fryer", "Microwave Oven", "Water Purifier", "Iron Box", "Vacuum Cleaner"],
    "furniture_decor": ["Wooden Chair", "Office Desk", "Bookshelf", "Wall Clock", "Photo Frame Set", "Cushion Cover", "Floor Lamp", "Storage Box"],
    "sports_leisure": ["Yoga Mat", "Dumbbell Set 10kg", "Cricket Bat", "Football", "Badminton Racket", "Resistance Bands", "Skipping Rope", "Sports Bottle"],
    "health_beauty": ["Face Wash", "Hair Oil 200ml", "Sunscreen SPF50", "Body Lotion", "Shampoo 500ml", "Perfume 100ml", "Hand Sanitizer", "Vitamin C Serum"],
    "toys": ["Building Blocks", "Remote Car", "Puzzle 500pc", "Stuffed Bear", "Action Figure", "Board Game", "Coloring Set", "Educational Toy"],
    "baby_kids": ["Baby Diapers L", "Baby Wipes", "Feeding Bottle", "Baby Lotion", "Kids Backpack", "Crib Sheet", "Baby Carrier", "Pacifier Set"],
    "fashion_bags": ["Leather Wallet", "Travel Backpack", "Laptop Sleeve", "Tote Bag", "Belt", "Sling Bag", "Duffel Bag", "Cosmetic Pouch"],
    "watches_gifts": ["Analog Watch", "Smart Watch", "Gift Hamper", "Photo Mug", "Greeting Card", "Wall Calendar", "Diary 2026", "Pen Set"],
    "computers_accessories": ["Wireless Mouse", "Mechanical Keyboard", "Laptop Stand", "USB Hub", "Monitor 24inch", "SSD 512GB", "RAM 8GB", "Cooling Pad"],
    "books_general": ["Self Help Book", "Fiction Novel", "Cookbook", "Children Story", "Business Book", "Comic Set", "Magazine Pack", "Notebook A4"],
    "auto_accessories": ["Car Charger", "Phone Holder", "Car Vacuum", "Seat Cover", "Floor Mat", "Air Freshener", "Tyre Inflator", "Dash Cam"],
    "kitchen_dining": ["Cookware Set", "Dinner Set", "Knife Set", "Cutting Board", "Storage Container", "Water Bottle", "Tiffin Box", "Spice Rack"],
    "construction_tools": ["Power Drill", "Screwdriver Set", "Measuring Tape", "Hammer", "Tool Box", "Safety Helmet", "Work Gloves", "Wrench Set"],
    "musical_instruments": ["Acoustic Guitar", "Keyboard Piano", "Harmonica", "Drum Sticks", "Guitar Strings", "Tabla Set", "Flute", "Music Stand"],
    "office_supplies": ["A4 Paper Ream", "Stapler", "File Folder", "Whiteboard", "Sticky Notes", "Pen Pack", "Marker Set", "Calculator"],
    "garden_tools": ["Garden Hose", "Pruning Shears", "Plant Pots", "Seeds Pack", "Fertilizer", "Watering Can", "Garden Gloves", "Shovel"],
    "pet_supplies": ["Dog Food 5kg", "Cat Litter", "Pet Bed", "Chew Toy", "Pet Carrier", "Grooming Brush", "Pet Collar", "Fish Food"],
}

DISCREPANCY_TYPES = ["missing_inventory", "damaged_goods", "wrong_rack_placement", "duplicate_sku_scan", "unrecorded_movement"]
SEVERITIES = ["low", "medium", "critical"]


def generate_sku_id(category: str, index: int) -> str:
    """Generate SKU ID with category prefix."""
    prefix = category[:3].upper()
    return f"{prefix}-{str(index).zfill(6)}"


def generate_rack_location() -> str:
    """Generate a rack location like A1-R12-S04."""
    aisle = random.choice("ABCDEFGH")
    row = random.randint(1, 20)
    shelf = random.randint(1, 8)
    return f"{aisle}{row}-R{str(row).zfill(2)}-S{str(shelf).zfill(2)}"


def seed_data(num_products: int = 300, force: bool = False) -> dict:
    """Seed the database with synthetic Olist-style inventory data."""
    # Check if already seeded
    existing = execute_query("SELECT COUNT(*) as cnt FROM products")
    if existing and existing[0]["cnt"] > 0 and not force:
        logger.info(f"Database already has {existing[0]['cnt']} products, skipping seed")
        return {"status": "already_seeded", "products": existing[0]["cnt"]}

    if force:
        with get_db() as conn:
            cur = conn.cursor()
            for tbl in ["discrepancy_logs", "audits", "inventory_movements", "inventory", "products", "warehouses", "activity_feed"]:
                cur.execute(f"DELETE FROM {tbl}")

    with get_db() as conn:
        cursor = conn.cursor()

        # Seed warehouses
        for wh in WAREHOUSES:
            cursor.execute(
                "INSERT OR REPLACE INTO warehouses (warehouse_id, warehouse_name, city, state, capacity, manager) VALUES (?, ?, ?, ?, ?, ?)",
                (wh["warehouse_id"], wh["warehouse_name"], wh["city"], wh["state"], wh["capacity"], wh["manager"]),
            )

        # Seed products
        products = []
        idx = 1
        for category in CATEGORIES:
            templates = PRODUCT_TEMPLATES.get(category, ["Generic Product"])
            for template in templates:
                for variant in range(random.randint(1, 3)):
                    sku_id = generate_sku_id(category, idx)
                    name = f"{template} - Model {chr(65 + variant)}" if variant > 0 else template
                    price = round(random.uniform(99, 9999), 2)
                    cursor.execute(
                        "INSERT INTO products (sku_id, product_name, category, unit_price, description) VALUES (?, ?, ?, ?, ?)",
                        (sku_id, name, category, price, f"High-quality {name} for retail")
                    )
                    products.append({"sku_id": sku_id, "category": category, "price": price})
                    idx += 1
                    if idx > num_products:
                        break
                if idx > num_products:
                    break
            if idx > num_products:
                break

        # Seed inventory across warehouses
        total_inv = 0
        total_discrepancies = 0
        for product in products:
            # Each product appears in 2-4 warehouses
            wh_count = random.randint(2, 4)
            selected_whs = random.sample(WAREHOUSES, wh_count)
            for wh in selected_whs:
                system_qty = random.randint(10, 500)
                # 25% chance of discrepancy
                if random.random() < 0.25:
                    discrepancy_amount = random.choice([-1, 1]) * random.randint(1, max(10, system_qty // 4))
                    physical_qty = max(0, system_qty + discrepancy_amount)
                    total_discrepancies += 1
                else:
                    physical_qty = system_qty
                discrepancy = physical_qty - system_qty

                cursor.execute(
                    """INSERT INTO inventory 
                    (sku_id, warehouse_id, rack_location, system_quantity, physical_quantity, discrepancy, last_updated)
                    VALUES (?, ?, ?, ?, ?, ?, ?)""",
                    (product["sku_id"], wh["warehouse_id"], generate_rack_location(),
                     system_qty, physical_qty, discrepancy,
                     (datetime.now() - timedelta(days=random.randint(0, 30))).isoformat()),
                )
                total_inv += 1

        # Seed inventory movements (last 30 days)
        for _ in range(500):
            product = random.choice(products)
            wh = random.choice(WAREHOUSES)
            mov_type = random.choice(["inbound", "outbound", "transfer", "return"])
            qty = random.randint(1, 50)
            timestamp = (datetime.now() - timedelta(days=random.randint(0, 30), hours=random.randint(0, 23))).isoformat()
            cursor.execute(
                "INSERT INTO inventory_movements (sku_id, warehouse_id, movement_type, quantity, timestamp, notes) VALUES (?, ?, ?, ?, ?, ?)",
                (product["sku_id"], wh["warehouse_id"], mov_type, qty, timestamp, f"{mov_type.title()} operation")
            )

        # Seed historical audits and discrepancy logs
        for wh in WAREHOUSES:
            for audit_num in range(random.randint(3, 6)):
                start_dt = datetime.now() - timedelta(days=random.randint(1, 60))
                duration_hrs = random.randint(2, 8)
                end_dt = start_dt + timedelta(hours=duration_hrs)
                is_completed = audit_num < random.randint(2, 5)
                total_items = random.randint(50, 200)
                items_audited = total_items if is_completed else random.randint(10, total_items - 10)
                discrepancies = random.randint(2, 15)

                cursor.execute(
                    """INSERT INTO audits 
                    (warehouse_id, auditor_name, status, progress_pct, start_time, end_time, 
                     total_items, items_audited, discrepancies_found, notes)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                    (wh["warehouse_id"], wh["manager"],
                     "completed" if is_completed else random.choice(["in_progress", "paused"]),
                     100.0 if is_completed else (items_audited / total_items * 100),
                     start_dt.isoformat(), end_dt.isoformat() if is_completed else None,
                     total_items, items_audited, discrepancies,
                     f"Routine audit cycle for {wh['warehouse_name']}")
                )
                audit_id = cursor.lastrowid

                # Add discrepancy logs for this audit
                for _ in range(discrepancies):
                    product = random.choice(products)
                    disc_type = random.choice(DISCREPANCY_TYPES)
                    severity = random.choices(SEVERITIES, weights=[0.5, 0.35, 0.15])[0]
                    sys_qty = random.randint(20, 200)
                    variance = random.choice([-1, 1]) * random.randint(1, 50)
                    phys_qty = max(0, sys_qty + variance)
                    cursor.execute(
                        """INSERT INTO discrepancy_logs 
                        (audit_id, sku_id, warehouse_id, discrepancy_type, severity, 
                         system_qty, physical_qty, variance, value_impact, notes, resolved, created_at)
                        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                        (audit_id, product["sku_id"], wh["warehouse_id"], disc_type, severity,
                         sys_qty, phys_qty, variance, abs(variance) * product["price"],
                         f"Detected during audit: {disc_type.replace('_', ' ')}",
                         is_completed and random.random() < 0.6,
                         (start_dt + timedelta(hours=random.randint(0, duration_hrs))).isoformat())
                    )

        # Activity feed seed
        for _ in range(20):
            wh = random.choice(WAREHOUSES)
            event_type = random.choice(["audit_started", "discrepancy_found", "audit_completed", "inventory_update", "alert"])
            cursor.execute(
                "INSERT INTO activity_feed (event_type, warehouse_id, description, severity, timestamp) VALUES (?, ?, ?, ?, ?)",
                (event_type, wh["warehouse_id"],
                 f"{event_type.replace('_', ' ').title()} at {wh['warehouse_name']}",
                 random.choice(["info", "warning", "critical"]),
                 (datetime.now() - timedelta(hours=random.randint(0, 72))).isoformat())
            )

    summary = {
        "status": "seeded",
        "warehouses": len(WAREHOUSES),
        "products": len(products),
        "inventory_records": total_inv,
        "discrepancies_initial": total_discrepancies,
    }
    logger.info(f"Seed complete: {summary}")
    return summary
