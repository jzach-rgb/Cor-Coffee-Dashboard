import pandas as pd  # helpful imports
import numpy as np
import plotly.express as px
from datetime import datetime, date


pd.set_option('display.max_columns', None)  # shows all columns




def dropColumns(df):
    df = df.drop(columns=['Time Zone', 'Price Point Name', 'Tax', 'Customer ID',
                                'Qty',  'Payment ID', 'SKU',
                                'Customer Name', 'Customer Reference ID', 'Device Name',
                                'Unit', 'Details', 'Event Type',
                                'Channel', 'Location', 'Fulfillment Note', 'Dining Option',
                                'Itemization Type', 'Card Brand'])
    return df


def convertDate(df):
    df['Date'] = pd.to_datetime(df['Date'])
    return df
    


def convertTime(df):
    df['Time'] = pd.to_datetime(df['Time'], format='mixed').dt.time
    return df

def fixFormat(df):
    for col in ['Gross Sales', 'Discounts', 'Net Sales']:
        df[col] = df[col].replace(r'[\$,]', '', regex=True).astype(float)
    df['Category'] = df['Category'].astype('category')
    df['Item'] = df['Item'].astype('category')
    return df

def createColumns(df):
    # Creates temp column and fixes the temp depending on item
    df['Temp'] = np.where(df['Modifiers Applied'].str.contains(
        "iced", case=False, na=False), "Iced", "Hot")
    df.loc[df["Item"] == 'Iced Latte', "Temp"] = "Iced"
    df.loc[df["Item"] == 'Iced Latte', "Item"] = "Latte"

    df.loc[df["Item"] == 'Iced Americano', "Temp"] = "Iced"
    df.loc[df["Item"] == 'Iced Americano', "Item"] = "Americano"

    df.loc[df["Item"] == 'Iced Mocha', "Temp"] = "Iced"
    df.loc[df["Item"] == 'Iced Mocha', "Item"] = "Mocha"

    df.loc[df["Item"] == 'Iced Tea', "Temp"] = "Iced"
    df.loc[df["Item"] == 'Iced Tea', "Item"] = "Tea"

    df.loc[df["Item"] == 'Iced Espresso', "Temp"] = "Iced"
    df.loc[df["Item"] == 'Iced Espresso', "Item"] = "Espresso"

    df.loc[df["Item"] == 'Iced Chai Latte', "Temp"] = "Iced"
    df.loc[df["Item"] == 'Iced Chai Latte', "Item"] = "Chai Latte"
    return df


def cleanColumns(df):
    # gets rid of the emoji
    df.loc[df["Item"] == 'Breve Special 😘', "Item"] = 'Breve Special'

    # Fix rows that say blank flavor instead of a drink
    df = df.reset_index(drop=True)
    # create a list of indexes with rows of flavor aka n
    flavorRows = df[df["Item"].str.contains("flavor", case=False)].index
    # this is indexes of hypthetical drinks without flavor
    flavorSyrupRows = flavorRows + 1

    paired_with = {}  # i -> the index of its paired drink row

    for i in flavorRows:
        has_next = (i + 1) in df.index
        has_prev = (i - 1) in df.index and i - 1 >= 0

        diff_next = None
        diff_prev = None

        if has_next:
            t_i = datetime.combine(date.today(), df.loc[i, 'Time'])
            t_next = datetime.combine(date.today(), df.loc[i + 1, 'Time'])
            diff_next = abs((t_next - t_i).total_seconds())

        if has_prev:
            t_prev = datetime.combine(date.today(), df.loc[i - 1, 'Time'])
            t_i = datetime.combine(date.today(), df.loc[i, 'Time'])
            diff_prev = abs((t_i - t_prev).total_seconds())

        # decide which neighbor (if any) is the actual pair
        candidates = []
        if diff_next is not None and diff_next < 2:
            candidates.append((diff_next, i + 1))
        if diff_prev is not None and diff_prev < 2:
            candidates.append((diff_prev, i - 1))

        if candidates:
            candidates.sort()               # smallest gap first
            paired_with[i] = candidates[0][1]  # take the closer one

    matched_indices = set()
    for i in flavorRows:
        has_next = (i + 1) in df.index
        has_prev = (i - 1) in df.index and i - 1 >= 0
        matched = False
        if has_next:
            t_i = datetime.combine(date.today(), df.loc[i, 'Time'])
            t_next = datetime.combine(date.today(), df.loc[i + 1, 'Time'])
            if abs((t_next - t_i).total_seconds()) < 2:
                matched = True
        if has_prev:
            t_prev = datetime.combine(date.today(), df.loc[i - 1, 'Time'])
            t_i = datetime.combine(date.today(), df.loc[i, 'Time'])
            if abs((t_i - t_prev).total_seconds()) < 2:
                matched = True
        if matched:
            matched_indices.add(i)

    unmatched = flavorRows.difference(matched_indices)

    df.drop(index=unmatched, inplace=True)

    flavor = ""
    for key, value in paired_with.items():  # This changes all those drinks to have the flavorings and updates its sales info as well
        flavor = df.loc[key, "Item"][:-7]
        gSales = df.loc[key, "Gross Sales"] + df.loc[value, "Gross Sales"]
        discount = df.loc[key, "Discounts"] + df.loc[value, "Discounts"]
        nSales = df.loc[key, "Net Sales"] + df.loc[value, "Net Sales"]

        df.loc[value, "Modifiers Applied"] = str(
            df.loc[value, "Modifiers Applied"]) + ", " + flavor

        df.loc[value, "Gross Sales"] = gSales
        df.loc[value, "Discounts"] = discount
        df.loc[value, "Net Sales"] = nSales

    df.drop(index=paired_with.keys(), inplace=True)

    # Fix item names
    df.loc[df["Item"] == "Taos Granola Bar", "Item"] = "Taos Bar"
    df.loc[df["Item"] == "Mexican Mocha", "Item"] = "Mocha"
    df.loc[df["Item"] == "Mexican Hot Cocoa", "Item"] = "Hot Chocolate"
    # Im going to get rid of baked good since we never really use it again and theres only 32 points of data and it was sold for a dollar
    len(df[df['Item'] == 'Baked good'])
    df.drop(index=df[df['Item'] == 'Baked good'].index, inplace=True)
    df.loc[(df["Item"] == "Chai Latte") & (df["Modifiers Applied"].str.contains(
        "Shot", case=False, na=False)), "Item"] = "Dirty Chai"

    # Fixing drinks names

    # Fixing Lavender latte to just be latte w lavender

    # len(df.loc[df['Item'] == "Lavender Latte", "Modifiers Applied"]) # 52 LL
    # df.loc[df['Item'] == "Lavender Latte", "Modifiers Applied"].isna().sum() # 52 NAs so instead of appending i can just replace modifers applied
    df.loc[df['Item'] == "Lavender Latte", "Modifiers Applied"] = "Lavender"
    df.loc[df['Item'] == "Lavender Latte"]
    df.loc[df['Item'] == "Lavender Latte", "Item"] = "Latte"

    # Fixing Lavlem to be Lemonade w lavender

    df.loc[df['Item'] == "Lavlem", "Modifiers Applied"] = "Lavender"
    df.loc[df['Item'] == "Lavlem", "Item"] = "Lemonade"

    # Fixing Cafe Miel to be latte with Cafe Miel

    # df.loc[df['Item'] == "Cafe Miel", "Modifiers Applied"].isna().sum() # 52 NA
    # len(df.loc[df['Item'] == "Cafe Miel", "Modifiers Applied"]) # 52 total so i can just replace
    df.loc[df['Item'] == "Cafe Miel", "Modifiers Applied"] = "Cafe Miel"
    df.loc[df['Item'] == "Cafe Miel", "Item"] = "Latte"

    # Fixing Peppermint hot cocoa to be Hot Chocolate with Peppermind

    # df.loc[df['Item'] == "Peppermint Hot Cocoa", "Modifiers Applied"].isna().sum() # 18 Nas
    # len(df.loc[df['Item'] == "Peppermint Hot Cocoa", "Modifiers Applied"]) # 18 total
    df.loc[df['Item'] == "Peppermint Hot Cocoa",
           "Modifiers Applied"] = "Peppermint"
    df.loc[df['Item'] == "Peppermint Hot Cocoa", "Item"] = "Hot Chocolate"

    # Fixing peppermint mocha to be mocha with pepermint

    # df.loc[df['Item'] == "Peppermint Mocha", "Modifiers Applied"].isna().sum() # 37 Nas
    # len(df.loc[df['Item'] == "Peppermint Mocha", "Modifiers Applied"]) # 138 need to make sure i don't replace important stuff
    mask = df['Item'] == "Peppermint Mocha"

    mask = df['Item'] == "Peppermint Mocha"
    mods = df.loc[mask, "Modifiers Applied"]

    df.loc[mask, "Modifiers Applied"] = np.where(
        mods.isna() | mods.str.contains("Peppermint", case=False, na=False),
        mods.fillna("Peppermint"),  # covers the NaN case
        mods + ", Peppermint"        # covers "doesn't have it yet" case
    )
    df.loc[df['Item'] == "Peppermint Mocha", "Item"] = "Mocha"

    # Fixing Gingerbread latte to be latte with Gingerbread
    # df.loc[df['Item'] == "Gingerbread Latte"] # these have modfiers

    mask = df['Item'] == "Gingerbread Latte"
    mods = df.loc[mask, "Modifiers Applied"]

    df.loc[mask, "Modifiers Applied"] = np.where(
        mods.isna() | mods.str.contains("Gingerbread", case=False, na=False),
        mods.fillna("Gingerbread"),  # covers the NaN case
        mods + ", Gingerbread"        # covers "doesn't have it yet" case
    )

    df.loc[df['Item'] == "Gingerbread Latte", "Item"] = "Latte"

    # Fixing Pumpking pie Latte to be Latte with Pumpkin

    # df.loc[df['Item'] == "Pumpkin Pie Latte"]  same thing with modifiers
    mask = df['Item'] == "Pumpkin Pie Latte"
    mods = df.loc[mask, "Modifiers Applied"]

    df.loc[mask, "Modifiers Applied"] = np.where(
        mods.isna() | mods.str.contains("Pumpkin", case=False, na=False),
        mods.fillna("Pumpkin"),  # covers the NaN case
        mods + ", Pumpkin"        # covers "doesn't have it yet" case
    )
    df.loc[df['Item'] == "Pumpkin Pie Latte", "Item"] = "Latte"

    # Fixing Peppermint Hot Chocolate to be Hot chocolate with Peppermint

    mask = df['Item'] == "Peppermint Hot Chocolate"
    mods = df.loc[mask, "Modifiers Applied"]

    df.loc[mask, "Modifiers Applied"] = np.where(
        mods.isna() | mods.str.contains("Peppermint", case=False, na=False),
        mods.fillna("Peppermint"),  # covers the NaN case
        mods + ", Peppermint"        # covers "doesn't have it yet" case
    )
    df.loc[df['Item'] == "Peppermint Hot Chocolate", "Item"] = "Hot Chocolate"

    # Fixing SUmmit smores latte to be latte with marshmellow
    # df.loc[df['Item'] == "Summit S'mores Latte"]  Theres a lot of modifiers

    mask = df['Item'] == "Summit S'mores Latte"
    mods = df.loc[mask, "Modifiers Applied"]

    df.loc[mask, "Modifiers Applied"] = np.where(
        mods.isna() | mods.str.contains("S'mores", case=False, na=False),
        mods.fillna("S'mores"),  # covers the NaN case
        mods + ", S'mores"        # covers "doesn't have it yet" case
    )
    df.loc[df['Item'] == "Summit S'mores Latte", "Item"] = "Latte"

    # fixing modifers

    # Fixing Almond milk
    for i in df[df['Item'] == 'Almond Milk'].index:
        drinkRow = df[(df['Transaction ID'] == df.loc[i, 'Transaction ID']) & (
            df.index != i)].index
        df.loc[drinkRow, 'Modifiers Applied'] = df.loc[drinkRow,
                                                                         'Modifiers Applied'] + ", Almond"
        df.loc[drinkRow, 'Milk'] = "Almond"

        gSale = df.loc[i, 'Gross Sales']
        discount = df.loc[i, 'Discounts']
        nSale = df.loc[i, 'Net Sales']

        df.loc[drinkRow, 'Gross Sales'] += gSale
        df.loc[drinkRow, 'Discounts'] += discount
        df.loc[drinkRow, 'Net Sales'] += nSale

    df = df.drop(
        index=df[df['Item'] == 'Almond Milk'].index)

    # Fixing oat milk
    for i in df[df['Item'] == 'Oat milk'].index:
        drinkRow = df[(df['Transaction ID'] == df.loc[i, 'Transaction ID']) & (
            df.index != i)].index
        df.loc[drinkRow, 'Modifiers Applied'] = df.loc[drinkRow,
                                                                         'Modifiers Applied'] + ", Oat"
        df.loc[drinkRow, 'Milk'] = "Oat"

        gSale = df.loc[i, 'Gross Sales']
        discount = df.loc[i, 'Discounts']
        nSale = df.loc[i, 'Net Sales']

        df.loc[drinkRow, 'Gross Sales'] += gSale
        df.loc[drinkRow, 'Discounts'] += discount
        df.loc[drinkRow, 'Net Sales'] += nSale

    df = df.drop(
        index=df[df['Item'] == 'Oat milk'].index)
    df = df.reset_index(drop=True)


    # Fixing Extra shot

    for i in df[df['Item'] == 'Extra shot'].index:
        drinkRow = df[(df['Transaction ID'] == df.loc[i, 'Transaction ID']) & (
            df.index != i)].index

        df.loc[drinkRow, 'Modifiers Applied'] = df.loc[drinkRow,
                                                                         'Modifiers Applied'].fillna('') + ", Extra shot"

        gSale = df.loc[i, 'Gross Sales']
        discount = df.loc[i, 'Discounts']
        nSale = df.loc[i, 'Net Sales']

        df.loc[drinkRow, 'Gross Sales'] += gSale
        df.loc[drinkRow, 'Discounts'] += discount
        df.loc[drinkRow, 'Net Sales'] += nSale

    df = df.drop(
        index=df[df['Item'] == 'Extra shot'].index)

    # Fixing cappuccino
    df.loc[df['Item'] == "Capuccino", "Item"] = "Cappuccino"

    # To go/Here
    df['To Go'] = np.where(df['Modifiers Applied'].str.contains(
        "Here", case=False, na=False), False, True)
    df.tail(50)

    # Milk types
    milk_types = ['Oat', 'Almond', 'Soy', 'Coconut', 'Half&Half', 'Whole']

    conditions = [df['Modifiers Applied'].str.contains(
        milk, case=False, na=False) for milk in milk_types]
    choices = milk_types

    # default is Whole since baristas won't select whole if thats what customer wants
    df['Milk'] = np.select(conditions, choices, default='Whole')
    # df['Milk'].unique() #['Unknown', 'Whole', 'Oat', 'Almond', 'Soy', 'Coconut']
    df.loc[df['Item'] ==
                    "Breve Special", 'Milk'] = 'Half&Half'

    # Cafe vs Decaf

    cafe_type = ['Decaf', 'Half-Caf', 'Cafe']
    conditions = [df['Modifiers Applied'].str.contains(
        sweet, case=False, na=False) for sweet in cafe_type]
    choices = cafe_type
    df["Caffeine"] = np.select(conditions, choices, default='Cafe')

    # Sweet/Regular
    sweet_type = ['Regular', 'Sweet']
    conditions = [df['Modifiers Applied'].str.contains(
        sweet, case=False, na=False) for sweet in sweet_type]
    choices = sweet_type
    df["Sweetness"] = np.select(
        conditions, choices, default='Regular')

    # Syrup
    syrup_types = ['Vanilla', 'Lavender', 'Hazelnut', 'Strawberry', 'Rose', 'Ube', 'Pistachio', 'Peppermint', 'Cookie Butter'
                   'Gingerbread', 'Pumpkin', 'Caramel Apple', 'Cinnamon Roll', 'Blueberry', 'Apple', 'Sugar cookie', 'Ganache', 'Miel',  'Cor De Hanoi', 'S\'mores']
    conditions = [df['Modifiers Applied'].str.contains(
        syrup, case=False, na=False) for syrup in syrup_types]
    choices = syrup_types
    df['Syrup'] = np.select(conditions, choices, default="NA")

    df['Syrup'].value_counts()

    df.loc[(df['Item'] == 'Hot Chocolate') | (
        df['Item'] == 'Mocha'), 'Syrup'] = 'Ganache'  # hot chocolate

    df.loc[(df['Item'] == 'London Fog'),
                    'Syrup'] = 'Vanilla'  # London Fog

    #   Spelling mistakes

    df.loc[df["Item"] ==
                    "Hot chocolate", 'Item'] = "Hot Chocolate"
    df.loc[df["Item"] ==
                    "Hot Chocolate ", 'Item'] = "Hot Chocolate"
    df.loc[df["Item"] ==
                    "Hot Cocoa", 'Item'] = "Hot Chocolate"

    df.loc[df['Item'] == "Affagado", "Item"] = "Affogato"

    # df.loc[df['Item'].str.contains("cookie", case = False)]["Item"].unique() ['3 cookie deal', 'Cookie', '2 cookie deal', 'LiaP Cookie']
    df.loc[df['Item'] == "3 cookie deal", "Count"] = 3
    df.loc[df['Item'] == "3 cookie deal", "Item"] = "Cookie"

    df.loc[df['Item'] == "2 cookie deal", "Count"] = 2
    df.loc[df['Item'] == "2 cookie deal", "Item"] = "Cookie"

    df.loc[df['Item'] == "LiaP Cookie", "Item"] = "Cookie"

    # merch
    df.loc[df['Item'] == "T-shirt", "Item"] = "Tshirt"
    df.loc[df['Item'] ==
                    "Pullover Sweater", "Item"] = "Pullover"

    # Fixing catagories
    # ['Drinks', 'Espresso Drinks', NaN, 'Coffee Drinks', 'Teas', 'Food', 'Merch', 'Other Drinks']
    df["Category"].unique()

    espresso_drinks = ['Latte', 'Cappuccino', 'Americano', 'Espresso', 'Flat White',
                       'Mocha', 'Dirty Chai', 'Macchiato', 'Affogato', 'Cortado',
                       'Cafe Au Lait', 'Red Eye', 'Breve Special']

    food_items = ['Kind Bar', 'Cookie', 'Taos Bar', 'Baked good']

    merch_items = ['Sticker', 'Beanie', 'Tshirt', 'Pullover', 'Travel Mug', 'Tote bag',
                   'Catholic Flames Shirt', 'Flowers', 'Cap']

    non_espresso_drinks = ['Coffee', 'Chai Latte', 'Matcha Latte', 'Tea', 'Hot Chocolate', 'Lemonade', 'Steamer', 'Cold Brew',
                           'London Fog', 'Matcha lemonade', 'Soda', 'Hojicha', 'Blue planet']

    conditions = [
        df['Item'].isin(espresso_drinks),
        df['Item'].isin(food_items),
        df['Item'].isin(merch_items),
        df['Item'].isin(non_espresso_drinks),
    ]
    choices = ['Espresso Drinks', 'Food', 'Merch', 'Non-Espresso Drinks']

    df['Category'] = np.select(conditions, choices, default='CHECK')
    #df['Item'] = df['Item'].cat.remove_unused_categories()
    return df


def fixCataogories(df):

    nonApplicableColumns = [
        'Temp',
        'Milk',
        'Caffeine',
        'Sweetness',
        'Syrup'
    ]

    df.loc[
        df['Category'].isin(['Merch', 'Food']),
        nonApplicableColumns
    ] = pd.NA

    df['To Go'] = df['To Go'].astype('boolean')

    df.loc[
        df['Category'].isin(['Merch', 'Food']),
        'To Go'
    ] = pd.NA

    return df

def ETL_main(df, drop_columns=False):

    print("BEFORE DROP:")
    print(df.columns.tolist())
    
    if drop_columns:
        df = dropColumns(df)

    print("\nAFTER DROP:")
    print(df.columns.tolist())

    
    df = convertDate(df)
    df = convertTime(df)
    df = createColumns(df)
    df = cleanColumns(df)
    df = fixFormat(df)
    df = fixCataogories(df)
    
    
    print("\nFINAL:")
    print(df.columns.tolist())
    
    return df
