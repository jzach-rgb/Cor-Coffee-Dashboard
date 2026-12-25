from squareCall import squareCall
from ETL import ETL_main
from dotenv import load_dotenv
import os
import pandas as pd
from sqlalchemy import create_engine
import mysql.connector
from datetime import datetime, timedelta, date, time, timezone
import argparse

load_dotenv()



def log(message):
    with open("pipeline.log", "a") as f:
        f.write(f"{datetime.now()} | {message}\n")

def renameCol(df):
    df = df.rename(columns={
    "Date": "Sale_date",
    "Time": "Sale_time",
    "Category": "Category",
    "Item": "Item",
    "Modifiers Applied": "Modifiers_applied",
    "Gross Sales": "Gross_sales",
    "Discounts": "Discounts",
    "Net Sales": "Net_sales",
    "Transaction ID": "Transaction_id",
    "Line Item UID": "Line_item_uid",
    "Notes": "Notes",
    "Count": "Item_count",
    "Temp": "Temp",
    "Milk": "Milk",
    "To Go": "to_go",
    "Caffeine": "Caffeine",
    "Sweetness": "Sweetness",
    "Syrup": "Syrup"
})
    df = df.drop(columns=["Token", "PAN Suffix"], errors="ignore")
    return df




## Use this function to add historicaldata
def addRestOfIt(engine, filename):

    restofit = pd.read_csv(filename)

    # Clean the CSV
    restofit = ETL_main(restofit, True)

    # Rename columns to match MySQL
    restofit = renameCol(restofit)

    # Make date comparable
    restofit["Sale_date"] = pd.to_datetime(
    restofit["Sale_date"],
    format="mixed"
).dt.strftime("%Y-%m-%d")

    # Get existing rows from MySQL
    existing = pd.read_sql("""
        SELECT Transaction_id, Item, Sale_date, Sale_time
        FROM sales2
    """, engine)

    existing["Sale_date"] = pd.to_datetime(
        existing["Sale_date"]
    ).dt.date

    # Make time comparable
    restofit["Sale_time_key"] = pd.to_timedelta(
        restofit["Sale_time"].astype(str)
    ).dt.total_seconds()

    existing["Sale_time_key"] = pd.to_timedelta(
        existing["Sale_time"].astype(str)
    ).dt.total_seconds()

    # Only need these columns for duplicate checking
    existing = existing[
        [
            "Transaction_id",
            "Item",
            "Sale_date",
            "Sale_time_key"
        ]
    ].drop_duplicates()

    # Compare CSV against database
    restofit = restofit.merge(
        existing,
        on=[
            "Transaction_id",
            "Item",
            "Sale_date",
            "Sale_time_key"
        ],
        how="left",
        indicator=True
    )

    # Keep only rows that aren't already in MySQL
    restofit = restofit[
        restofit["_merge"] == "left_only"
    ]

    # Remove temporary columns
    restofit = restofit.drop(
        columns=["_merge", "Sale_time_key"]
    )

    print(f"{len(restofit)} new rows will be added")

    cols = ["Sale_date", "Sale_time", "Category", "Item", "Modifiers_applied",
        "Gross_sales", "Discounts", "Net_sales", "Transaction_id", "Notes",
        "Item_count", "Temp", "to_go", "Milk", "Caffeine", "Sweetness", "Syrup"]
    restofit = restofit[cols]

    if not restofit.empty:
        restofit.to_sql(
            "sales2",
            engine,
            if_exists="append",
            index=False
        )

        print("restOFIt.csv successfully added")
    else:
        print("No new rows found")



def deduplicate(df, engine, start_date):

    df = df.copy()

    # Remove duplicates inside the incoming pull itself
    df = df.drop_duplicates(
        subset=["Transaction_id", "Line_item_uid"]
    )

    existing = pd.read_sql(
        """
        SELECT Transaction_id, Line_item_uid
        FROM sales2
        WHERE Sale_date >= %s
        """,
        engine,
        params=(start_date.date(),)
    )

    existing_keys = set(
        zip(
            existing["Transaction_id"],
            existing["Line_item_uid"]
        )
    )

    df["_key"] = list(
        zip(
            df["Transaction_id"],
            df["Line_item_uid"]
        )
    )

    before = len(df)

    df = df[
        ~df["_key"].isin(existing_keys)
    ]

    df = df.drop(columns=["_key"])

    print(f"Pulled after internal dedup: {before}")
    print(f"Already in database: {before - len(df)}")
    print(f"New rows to insert: {len(df)}")

    return df






def main(start, end):
    df = squareCall(start.astimezone(timezone.utc), end.astimezone(timezone.utc))
    df = ETL_main(df)
    df = renameCol(df)
    df = deduplicate(df, engine, start)
    return df


if __name__ == "__main__":
    from zoneinfo import ZoneInfo   
    CT = ZoneInfo("America/Chicago")
    conn = mysql.connector.connect(
        host="127.0.0.1",
        port=3306,
        user="root",
        password=os.getenv("DB_PASSWORD"),
        database="cor_coffee",
        )
    engine = create_engine(os.getenv("EngineInfo"))    
    cursor = conn.cursor()


    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--csv",
        type=str,
        help="Optional CSV file to load into sales2"
    )

    args = parser.parse_args()


    if args.csv:
        print(f"CSV mode selected: {args.csv}")

        addRestOfIt(
            engine,
            args.csv
        )

    else:
        print(f"Live SQUARE API mode selected")
                
        last = pd.read_sql("SELECT MAX(sale_date) AS d FROM sales2", engine)["d"][0]
        last = pd.to_datetime(last).date()
        start = datetime.combine(last - timedelta(days=1), time.min, tzinfo=CT)
        end = datetime.now(CT)        
        
        df = main(start, end)
        if not df.empty:
            df.to_sql("sales2", engine, if_exists="append", index=False)
            log(f"Inserted {len(df)} new rows")
        else:
            log("No new rows found")
        
    cursor.close()
    conn.close()
