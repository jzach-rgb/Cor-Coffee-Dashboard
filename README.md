# Cor Coffee — Sales Analytics & Data Pipeline

An end-to-end data engineering and analytics project for Cor Coffee, a nonprofit coffee shop at the Newman Center at the University of Illinois Chicago (UIC).

## Abstract

Cor Coffee generates transaction-level data through its Square point-of-sale system. Although this data is available through sales exports and the Square API, inconsistencies in product names, modifiers, and categories make it difficult to analyze customer preferences and sales trends across multiple years.

This project develops an automated ETL (Extract, Transform, Load) pipeline that integrates historical CSV sales exports with new transaction data obtained through the Square API. Python and pandas are used to clean, standardize, and engineer features from the raw data before storing it in a centralized MySQL database. An interactive dashboard built with Dash and Plotly retrieves the processed data and visualizes sales performance, ordering patterns, product popularity, and customer preferences.

The goal is to provide Cor Coffee with a more accessible way to understand its sales data and support data-driven decisions related to menu offerings, staffing, and inventory planning.

<!-- Add a screenshot of the full dashboard here.
![Cor Coffee dashboard overview](screenshots/dashboard-overview.png)
-->

## Data Pipeline

The pipeline integrates two sources of data into a common database schema: historical Square CSV exports and new orders retrieved from the Square API.

```mermaid
flowchart TD
    A[Historical Square CSV exports] --> C[Python ETL and feature engineering]
    B[Square Orders and Catalog APIs] --> C
    C --> D[Schema alignment and duplicate checking]
    D --> E[(MySQL: sales2)]
    E --> F[Dash and Plotly dashboard]
    G[Windows Task Scheduler] -. Triggers API ingestion .-> B
```

### 1. Extraction

- Historical transaction exports can be imported through the CSV mode of the pipeline, allowing past sales to be incorporated alongside new transactions.
- The Square Orders API retrieves completed orders within a specified time window. Cursor-based pagination allows multiple pages of orders to be collected.
- The Square Catalog API maps item variations to product categories.
- Nested order objects are converted into a pandas DataFrame at the line-item level. A transaction can contain multiple line items, each of which may have a quantity greater than one.

### 2. Transformation

The transformation layer converts both data sources into a consistent, analysis-ready format.

- Standardizes dates, times, monetary values, product names, and categories.
- Normalizes timestamps from the live API to Central Time.
- Resolves inconsistent naming conventions across historical menu items and modifiers.
- Engineers drink-specific features from product names and modifiers.

| Engineered feature | Description |
| --- | --- |
| Temperature | Hot or iced |
| Milk | Whole, oat, almond, soy, and other milk options |
| To go | Whether the order is marked for takeaway |
| Caffeine | Regular, decaf, or half-caf |
| Sweetness | Regular or sweet |
| Syrup | Identified syrup or flavor |

Drink-specific attributes are set to missing for food and merchandise, where they do not apply. Sensitive or unnecessary fields, including card suffixes and catalog tokens, are excluded from the final database load.

### 3. Loading and Incremental Updates

The cleaned records are mapped to the MySQL schema and appended to the `sales2` table, which serves as the shared data source for the dashboard.

Rather than retrieving the entire transaction history on every run, the live pipeline determines its extraction window from the most recent sale date already stored in the database. It intentionally overlaps the previous date to reduce the risk of missing transactions.

Incoming API records are checked for duplicates using the combination of transaction ID and line-item UID. Historical CSV imports use a separate comparison based on transaction ID, item, date, and time.

### 4. Automation

A Windows Task Scheduler configuration is included to execute the live pipeline at hourly intervals on weekdays. Each run retrieves recent data, processes it, checks for existing records, and inserts new line items. Insertion results are recorded in a pipeline log.

This separates data collection and processing from visualization, allowing the dashboard to query the database without directly requesting transaction data from Square.

## Interactive Dashboard

The dashboard provides an interactive view of the processed sales data using Python, Dash, and Plotly. Users can select a date range, filter product categories, and switch between three measures: net sales, items sold, and distinct orders. Time-series charts can be grouped by day, week, or month.

### Sales Overview

Five key performance indicators (KPIs) summarize performance over the selected period:

- Net sales
- Number of orders
- Items sold
- Average order value
- Discounts given

Each KPI is compared with the preceding period of the same length, where a comparable value exists.

<img width="1845" height="940" alt="KPISS" src="https://github.com/user-attachments/assets/bc1c719b-707a-4a08-b9e5-4a0e6926d189" />

### When Customers Buy

Sales over time, average activity by hour, and average activity by weekday help identify busy periods and changes in demand. The daily time-series view also includes a seven-day rolling average.

These visualizations can help inform staffing and preparation decisions.

<img width="1855" height="932" alt="SalesSS" src="https://github.com/user-attachments/assets/b3a4ea62-8c89-48dd-9c62-95b68d7670bd" />

### What Customers Order

The dashboard ranks products and categories by the selected sales measure, identifies popular drink configurations, and analyzes which different items frequently appear together in the same transaction.

These charts provide insight into product popularity and purchasing patterns beyond individual sales totals.

<img width="1837" height="886" alt="OrderSS" src="https://github.com/user-attachments/assets/011379db-dbaa-4176-a67e-eca6b6e11e20" />

### How Customers Customize Their Drinks

Additional visualizations break down modifiers, syrup popularity, and milk preferences. A cumulative syrup sales chart allows multiple syrups to be compared by their associated net sales over a selected date range. Each series starts accumulating at the beginning of that range.

This can be used to compare seasonal flavor performance and inform future menu decisions.

<img width="1830" height="892" alt="CustomizeSS" src="https://github.com/user-attachments/assets/94f938fb-6d42-4bdd-ae3a-eb6863928953" />

<img width="1832" height="891" alt="SyrupsSS" src="https://github.com/user-attachments/assets/42659e10-76ec-49e8-bace-24f5fbb9f41a" />


The dashboard reads from MySQL and caches data for up to ten minutes before reloading on a subsequent request. It reflects periodically ingested sales data rather than a continuous real-time stream.

## Technologies Used

| Technology | Purpose |
| --- | --- |
| Python | Pipeline development and dashboard logic |
| pandas & NumPy | Data cleaning, transformation, feature engineering, and aggregation |
| Square Python SDK | Order retrieval and product catalog lookup |
| MySQL | Centralized relational storage |
| SQLAlchemy & MySQL Connector | Database connectivity and data loading |
| Dash & Plotly | Interactive data visualization |
| Windows Task Scheduler | Recurring pipeline execution |
| python-dotenv | Environment-based configuration |

## Repository Structure

| File | Purpose |
| --- | --- |
| [`squareCall.py`](squareCall.py) | Extracts and flattens Square orders and retrieves catalog categories |
| [`ETL.py`](ETL.py) | Cleans records and engineers analytical features |
| [`Main.py`](Main.py) | Coordinates extraction, transformation, deduplication, and loading; supports CSV imports |
| [`cor_coffee_dashboard_with_cumulative_syrups.py`](cor_coffee_dashboard_with_cumulative_syrups.py) | Dash application, charts, filters, and KPI calculations |
| [`Cor Coffee Hourly Pipeline.xml`](Cor%20Coffee%20Hourly%20Pipeline.xml) | Windows Task Scheduler configuration |
| [`requirements.txt`](requirements.txt) | Python dependency list |

## Running the Project Locally

This project requires authorized access to the Square account for live ingestion and access to a MySQL database containing the `sales2` table. It is not a standalone public demo.

Install dependencies in a virtual environment:

```bash
pip install -r requirements.txt
pip install dash mysql-connector-python
```

Configure the required environment variables in a local, untracked `.env` file:

- `SQUARE_TOKEN` — Square API access token
- `EngineInfo` — SQLAlchemy database connection URL
- `DB_PASSWORD` — MySQL password used by the pipeline

The database and its schema must be provisioned separately. The live ingestion command expects a populated `sales2` table with an existing sale date. The scheduler's executable and working-directory paths must also be adapted to the local installation.

Start the ingestion pipeline:

```bash
python Main.py
```

Or import a historical Square CSV export:

```bash
python Main.py --csv path/to/sales.csv
```

Launch the dashboard:

```bash
python cor_coffee_dashboard_with_cumulative_syrups.py
```

Then open `http://127.0.0.1:8050` in a browser.

## Future Improvements

- Add automated data-quality checks and tests for transformation rules.
- Include reproducible database schema migrations and a sanitized sample dataset.
- Improve pipeline monitoring and failure notifications.
- Expand analytics to support demand forecasting and inventory planning.

[GitHub Profile](https://github.com/jzach-rgb)
