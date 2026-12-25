""" 
IMPORTANT: Each row repersents an item from an order
so if a customer orders more than one drink each drink will have its own row
BUT will have the same transaction ID.
"""


import os
from datetime import datetime, timedelta, timezone
import pandas as pd
from square import Square
from square.environment import SquareEnvironment
from dotenv import load_dotenv
from zoneinfo import ZoneInfo
CT = ZoneInfo("America/Chicago")

load_dotenv()

client = Square(
    token=os.environ.get("SQUARE_TOKEN"),
    environment=SquareEnvironment.PRODUCTION,  # swap to PRODUCTION when ready
)


#gets the store location of Cor
def test_locations():
    result = client.locations.list()
    for loc in result.locations:
        print(f"ID: {loc.id}, Name: {loc.name}")
    return result.locations

# pulls up recent orders of Cor
def get_recent_orders(location_id, start_utc, end_utc):
    """Pull orders created in the last `hours_back` hours."""
    all_orders = []
    cursor = None
    page = 1

    while True:
        result = client.orders.search(
            location_ids=[location_id],
            
            cursor=cursor,
            limit=1000,
            
            query={
                "filter": {
                    "date_time_filter": {
                        "closed_at": {
                            "start_at": start_utc.isoformat(),
                            "end_at": end_utc.isoformat()
                        }
                    },
                    "state_filter": {
                        "states": ["COMPLETED"]
                    }
                },
                "sort": {
                    "sort_field": "CLOSED_AT",
                    "sort_order": "DESC"
                }
            }
        )
        orders = result.orders or []
        all_orders.extend(orders)
        print(
            f"Page {page}: {len(orders)} orders"
        )

        cursor = result.cursor

        if not cursor:
            break
        
        page += 1
    print(f"Fetched {len(all_orders)} orders")
    return all_orders





def get_variation_category_map():
    """Map item variation ID -> category name using the Catalog API."""
    category_names = {}
    items = []
 
    for obj in client.catalog.list(types="ITEM,CATEGORY"):
        if obj.type == "CATEGORY":
            category_names[obj.id] = obj.category_data.name
        elif obj.type == "ITEM":
            items.append(obj)
 
    variation_to_category = {}
    for item in items:
        data = item.item_data
 
        # Reporting category is what Square's own sales reports group by
        cat_id = None
        if data.reporting_category:
            cat_id = data.reporting_category.id
        elif data.categories:
            cat_id = data.categories[0].id
        elif data.category_id:  # legacy field
            cat_id = data.category_id
 
        cat_name = category_names.get(cat_id, "Uncategorized")
        for v in data.variations or []:
            variation_to_category[v.id] = cat_name
 
    print(f"Loaded categories for {len(variation_to_category)} item variations")
    return variation_to_category
 
 
def get_last4(order):
    """Return last 4 digits of the card(s) used, or None (cash/gift card/etc.).
    Split card payments are joined with ', '."""
    digits = []
    for t in order.tenders or []:
        card_details = getattr(t, "card_details", None)
        card = getattr(card_details, "card", None) if card_details else None
        last_4 = getattr(card, "last_4", None) if card else None
        if last_4:
            digits.append(last_4)
    return ", ".join(digits) if digits else None






# turns JSONC file into DF
def flatten_orders_to_dataframe(orders, category_map):
    """One row per line item, matching your existing CSV-based cleaning shape."""
    rows = []
    for o in orders:

        if not o.line_items:
            continue
        closed = datetime.fromisoformat(
            o.closed_at.replace("Z", "+00:00")
        ).astimezone(CT)

        date_part = closed.date().isoformat()
        time_part = closed.strftime("%H:%M:%S")
        last4 = get_last4(o)
        for item in o.line_items:
            rows.append({
                "Date": date_part,
                "Time": time_part,
                "Item": item.name,
                "Category": category_map.get(item.catalog_object_id, "Uncategorized"),
                "Modifiers Applied": ", ".join([m.name for m in item.modifiers]) if item.modifiers else None,
                "Gross Sales": item.gross_sales_money.amount / 100 if item.gross_sales_money else None,
                "Discounts": item.total_discount_money.amount / 100 if item.total_discount_money else None,
                "Net Sales": item.total_money.amount / 100 if item.total_money else None,
                "Transaction ID": o.id,
                "Line Item UID": item.uid,
                "Notes": item.note,
                "Count": int(item.quantity) if item.quantity else None,
                "Token": item.catalog_object_id,
                "PAN Suffix": last4,
            })
                
    return pd.DataFrame(rows)


def squareCall(start, end):
    locations = test_locations()
    if locations:
        location_id = locations[0].id
        orders = get_recent_orders(location_id, start, end)
        category_map = get_variation_category_map()
        df = flatten_orders_to_dataframe(orders, category_map)
        print(f"\n{len(df)} line items pulled")
    else:
        print("No locations found — check your token/environment.")
        df = pd.DataFrame()
    return df
