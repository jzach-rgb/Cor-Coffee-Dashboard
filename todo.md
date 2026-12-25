TODO:
# ~add catagory~  ## DONE
# Add dedup to avoid duplication ## DONE DONE
# add logging ### DONE
# incremental pull  ### DONE
# scheduling  ###  DONE

# Backups 
# Add local LLM
# Pie chart of syrups **Priorty 1
# Log in inventory **Priorty 2
# Log in activity and Discounts somehow **Priorty 3
# ML model to predict best syrups
# some syrups are 'NA' and other NULL see why and fix 
# In catagories Check appears when it shouldn't
# FIX SOME SALES ERORR square doesn't match my dashboard in some spots


    Created new tables sales_v2 with new column line_item_uid and created constraint on table where each row has unique line_item_uid and transaction_id and sql will reject anything with same of both


LOG 
COR COFFEE DATA PIPELINE — PROJECT HISTORY / ISSUES / SOLUTIONS

Project goal: Build an end-to-end data pipeline for Cor Coffee using roughly 7 years and 48,000+ Square POS records, combine historical data with live Square API data, clean and engineer useful features with Pandas, store the results in SQL, and eventually power an automatically updating dashboard.

Overall pipeline: Square API / historical Square CSVs → Python extraction → Pandas ETL → schema normalization → deduplication → MySQL database → SQL analysis/dashboard.

Historical data: I started with several years of inconsistent Square exports and had to combine and clean them. The raw data included different item names, categories, modifiers, transaction IDs, times, and missing values.

Feature engineering: I turned Square's messy Modifiers Applied field into useful columns including Temp, Milk, Syrup, Caffeine, Sweetness, and To_go so the data could actually be analyzed.

Modifier overwrite problem: Some of my ETL logic accidentally overwrote previously detected modifiers instead of preserving them. I fixed this by changing the order/logic of modifier assignments so features did not erase each other.

Half-Caf problem: Half-Caf drinks were sometimes classified as normal Cafe drinks because the generic caffeine logic ran after or over the specific rule. I fixed this by prioritizing the specific Half-Caf case.

Breve / Half & Half problem: Half & Half could be detected and then overwritten later in the ETL. I fixed the assignment order so the final milk value stayed correct.

Caramel Apple problem: Caramel Apple was being detected as Apple because the generic Apple rule matched it. The fix is to check for the more specific "Caramel Apple" before checking for "Apple."

Square API authentication problem: I initially had problems getting the Square token/environment to work correctly. The solution was using load_dotenv(), reading SQUARE_TOKEN from the environment, and making sure the Production token was being used with SquareEnvironment.PRODUCTION.

dotenv suddenly stopped working: I got ModuleNotFoundError: No module named 'dotenv' even though it worked before. The problem was that PowerShell was using Python outside my virtual environment. Activating myenv with myenv\Scripts\activate fixed it.

Hardcoded credentials: I was loading .env but still had my MySQL password directly inside Main.py. A better version keeps SQUARE_TOKEN and DB_PASSWORD inside .env and reads them with os.getenv().

Database connection cleanup: I originally created both a mysql.connector connection/cursor and a SQLAlchemy engine even though df.to_sql() only needed SQLAlchemy. The manual cursor/connection was unnecessary unless I wanted to execute separate SQL commands.

Schema mismatch problem: Pandas tried inserting Date, Time, Count, Gross Sales, etc., while MySQL expected Sale_date, Sale_time, Item_count, Gross_sales, etc. This caused Unknown column errors. I fixed it with a renameCol() method before loading into SQL.

Extra-column problem: My DataFrame still contained Token and PAN Suffix even though the sales SQL table did not. This caused Unknown column 'Token' errors. I fixed it by dropping Token and PAN Suffix before df.to_sql().

Historical restOFIt.csv import: I needed to add older data without knowing exactly where it overlapped with the existing table. I created a temporary process that cleaned restOFIt.csv, renamed its columns, compared it with SQL, removed overlap, and inserted only new records.

Sale_time merge error: The CSV represented time as an object while MySQL TIME came back through Pandas as timedelta64, so Pandas refused to merge them. I fixed this by converting both versions of Sale_time to a comparable number of seconds.

Transaction ID problem: I originally considered using Transaction_id as the unique identifier, but one Square transaction can contain several items, meaning multiple legitimate rows share the same transaction ID.

Line item UID solution: Square gives every line item inside an order a uid. I decided that Transaction_id + Line_item_uid should identify an individual sales row because two items from the same order can share the transaction ID but have different line item UIDs.

Square UID coding mistake: I initially wrote o.uid, which produced AttributeError: 'Order' object has no attribute 'uid'. The order uses o.id, while the individual line item uses item.uid. The correct mapping is Transaction ID = o.id and Line Item UID = item.uid.

Schema sequencing problem: I enabled deduplication using Line_item_uid before the SQL table actually contained that column. The dedup query therefore failed with Unknown column 'Line_item_uid'. The correct order is: add the SQL column → extract item.uid from Square → rename it to Line_item_uid → verify the DataFrame contains it → enable deduplication → add the SQL UNIQUE constraint.

Old-data UID problem: Existing historical rows do not have line item UIDs, so simply adding Line_item_uid to the old table would leave old records as NULL. This is one major reason I considered rebuilding into a cleaner sales_v2 table.

sales_v2 plan: Keep the original sales table as a backup, create sales_v2 with the correct schema including Line_item_uid, reload clean historical/API data, validate counts/date ranges/revenue, add the uniqueness rule, and only then replace the old sales table.

Database uniqueness solution: The new table should have UNIQUE(transaction_id, line_item_uid). This lets MySQL itself prevent the same Square line item from being inserted twice even if my Python deduplication fails.

Repeated append problem: df.to_sql(..., if_exists="append") blindly inserts whatever it receives. Repeatedly running Main.py over overlapping Square date ranges therefore created duplicates because MySQL had no reason to reject them.

Dedup layer design: Before each normal API pull, query the newest successfully stored date/timestamp, intentionally go back around one day, pull Square data for that overlapping period, clean it, compare Transaction_id + Line_item_uid against records already stored in that overlap window, remove matches, and insert only genuinely new rows.

Why an overlap window helps: Going back a day gives the pipeline protection against boundary problems, failed previous runs, delayed records, or updated orders without requiring the program to reload the entire database.

Why not compare entire rows: A customer can legitimately buy two identical lattes with the same transaction, item, modifiers, price, and time, so whole-row deduplication could accidentally delete a real item. Stable Square identifiers are safer.

Dedup performance: Instead of loading every historical SQL row and comparing everything, I can query only Transaction_id and Line_item_uid from the overlapping date range, turn those pairs into a Python set, and check incoming keys against that set.

Square 500-order issue: My API repeatedly printed exactly "Fetched 500 orders." I realized I was only retrieving one page of SearchOrders results instead of following Square's pagination cursor, meaning older orders in a large search range were being silently excluded.

Pagination solution: SearchOrders needs to repeatedly request the next cursor until Square no longer returns one. Each page can be processed and inserted instead of assuming the first 500 orders are the complete result.

created_at vs closed_at: created_at represents when Square created the order record, while closed_at represents when the order reached its terminal/closed state. For sales reporting I considered using closed_at because it better represents when the transaction was finished.

Timezone problem: Some copies of the same transactions appeared several hours apart, strongly suggesting different runs handled UTC and America/Chicago time differently.

Timezone solution: Pick one Square timestamp, consistently parse its timezone-aware value, convert it exactly once using ZoneInfo("America/Chicago"), and derive both Sale_date and Sale_time from that converted value.

Sunday-data problem: My SQL table contained records dated on a Sunday even though Cor was closed and Square did not show orders for that Sunday. This indicates those dates were probably introduced by an older ingestion/timezone bug rather than representing actual Sunday sales.

500 suspicious transactions: A suspicious group contained exactly 500 transactions, matching the size of one Square API page from an earlier version of the pipeline. This strongly suggested one of my testing runs appended an entire overlapping API page without duplicate protection.

Wrong-clock duplicate cleanup: Some transactions had one copy around the expected business time and another copy around five hours later. A proposed cleanup was to back up the database, identify these paired transactions, verify that the early and late versions contain the same items, preview the number of rows that would be removed, and only then delete the shifted copy inside a SQL transaction.

Important cleanup lesson: Never delete suspicious data just because it looks wrong. First back up the table, inspect real transaction examples, compare items/modifiers/prices/counts, compare against Square, preview the affected row count, and use START TRANSACTION / ROLLBACK / COMMIT when possible.

Current intended production-style pipeline: Determine last successful timestamp → subtract an overlap window → paginate through Square SearchOrders → extract order.id and item.uid → convert timestamps consistently to Chicago time → flatten one row per line item → run ETL → normalize SQL column names → deduplicate using Transaction_id + Line_item_uid → insert remaining records → let the SQL UNIQUE constraint provide a final safety layer → log how many orders were pulled, duplicates removed, and rows inserted → dashboard reads the cleaned SQL table.

Main lessons learned: APIs require pagination and understanding nested request objects; Pandas and SQL schemas must agree; virtual environments matter; credentials belong in environment variables; transaction IDs and line-item IDs serve different purposes; append operations do not automatically deduplicate; database constraints are important; timezone handling must be consistent; pipelines need validation and observability; and rebuilding a clean table can be safer than continuously patching a corrupted one.




11/07
created sales2 and had to reload all the data so got my compressed csv files from 2019-april 2026 and got new data 
from april 2026 - end of last week and cleaned both and combined
problems i faced:

I finished cleaning and combining the historical Cor Coffee sales data through November 2. While checking the final dataset, I found a few items without categories—Hojicha, Soda, Custom Amount, and Blue Planet—so I updated the ETL rules to handle them correctly. Some newer rows had already been partially cleaned, so I temporarily skipped the parts of the ETL that would cause problems if run twice and reran only the pieces needed to finish standardizing the data.


I simplified the historical CSV loading process by making ETL_main() handle column dropping only when a CSV import is being processed, while leaving the live Square API path unchanged. I also removed a redundant date-conversion step from addRestOfIt() because the ETL already standardizes the date column, which keeps the pipeline cleaner and avoids doing the same transformation twice.

Since the last update, I finished loading the historical sales data into the new sales2 table and worked through several issues with inconsistent date formats, duplicate column names, table naming mismatches, and missing line_item_uid support. I also verified that the historical and live data line up correctly, fixed the SQL date/time columns to use proper DATE and TIME types, confirmed the deduplication layer works, added API pagination so large pulls do not get cut off, and set up the pipeline to run automatically on an hourly schedule.


11/9
noticed that the task scheduler wasn't working automatically today even though i had it set to work on weedays hourly
but it was because the condition was set to only if the laptop was connected to AC power so i turned that off

Dashboard looks great

Noticed that on 11/05 there was an unusual sales on 11/05 so i checked my_sql bench and there was exactly double
the sale price as listed on square and i skimmed each row and noticed there was double of each row.
I also noticed that half the rows had NULL line_item_uid so that means final_historical.csv loaded 11/05
but the API call also loaded it in by accident, so to get rid of the duplicats i deleted when line_item_uid
was null.



11/16
Added cookie butter to the syrups list
Forgot to add cookie butter and peppermint buttons and it got added late so the first hour and a half uses pumpkin pie and caramel apple which messes up stuff so i tried to replace the text with cookie butter but i ended up replace all the PP and CA in modifiers applied so i am getting rid all the october- november sales and getting it via csv


11/17
Fixed the caramel apple and pumpkin by using REPLACE() and using the SYRUP column since that remained unchanged

12/03
there was an issue where days would be off by 5-10 and i couldnt figure out why but i finally realized its because my db doesn't hold refunds and they're held differntly and i found out by using R and realizing that the funds were off by 5.50 which was exactly how much we refunded on this day