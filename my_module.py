import sqlite3
from datetime import datetime

# --- Database Setup ---
def init_db(db_name="trip_planner_v2.db"):
    """Initializes the SQLite database and creates tables if they don't exist."""
    conn = sqlite3.connect(db_name)
    cursor = conn.cursor()

    # Create Trips table with a destinations field and a simple weather note
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS Trips (
            trip_id INTEGER PRIMARY KEY AUTOINCREMENT,
            trip_name TEXT NOT NULL,
            destinations TEXT NOT NULL,
            start_date TEXT,
            end_date TEXT,
            estimated_cost_usd REAL,
            weather_note TEXT
        )
    ''')

    # Create ItineraryItems table with currency and original_cost fields
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS ItineraryItems (
            item_id INTEGER PRIMARY KEY AUTOINCREMENT,
            trip_id INTEGER,
            date TEXT,
            time TEXT,
            category TEXT,
            activity TEXT NOT NULL,
            location TEXT,
            original_cost REAL,
            currency TEXT,
            cost_usd REAL,
            travel_time TEXT,
            notes TEXT,
            FOREIGN KEY (trip_id) REFERENCES Trips(trip_id) ON DELETE CASCADE
        )
    ''')

    # Create a table for exchange rates (hardcoded for simplicity)
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS ExchangeRates (
            currency_code TEXT PRIMARY KEY,
            rate_to_usd REAL NOT NULL
        )
    ''')

    # Add example exchange rates
    cursor.execute("INSERT OR IGNORE INTO ExchangeRates VALUES (?, ?)", ('EUR', 1.09))
    cursor.execute("INSERT OR IGNORE INTO ExchangeRates VALUES (?, ?)", ('GBP', 1.25))
    cursor.execute("INSERT OR IGNORE INTO ExchangeRates VALUES (?, ?)", ('JPY', 0.0065))
    cursor.execute("INSERT OR IGNORE INTO ExchangeRates VALUES (?, ?)", ('USD', 1.00))

    conn.commit()
    conn.close()
    print(f"Database '{db_name}' initialized successfully.")


# --- Currency and Cost Functions ---
def get_exchange_rate(db_name, currency_code):
    """Retrieves the exchange rate for a given currency code."""
    conn = sqlite3.connect(db_name)
    cursor = conn.cursor()
    cursor.execute('SELECT rate_to_usd FROM ExchangeRates WHERE currency_code = ?', (currency_code,))
    rate = cursor.fetchone()
    conn.close()
    return rate[0] if rate else None

def calculate_total_cost_usd(db_name, trip_id):
    """Calculates the total estimated cost in USD for a given trip."""
    conn = sqlite3.connect(db_name)
    cursor = conn.cursor()
    cursor.execute('SELECT SUM(cost_usd) FROM ItineraryItems WHERE trip_id = ?', (trip_id,))
    total_cost = cursor.fetchone()[0]
    conn.close()
    return total_cost if total_cost is not None else 0.0


# --- Trip Management Functions ---
def add_trip(db_name, trip_name, destinations, start_date=None, end_date=None, weather_note=None):
    """Adds a new trip to the database."""
    conn = sqlite3.connect(db_name)
    cursor = conn.cursor()
    cursor.execute('''
        INSERT INTO Trips (trip_name, destinations, start_date, end_date, estimated_cost_usd, weather_note)
        VALUES (?, ?, ?, ?, ?, ?)
    ''', (trip_name, destinations, start_date, end_date, 0.0, weather_note))
    conn.commit()
    trip_id = cursor.lastrowid
    conn.close()
    print(f"\nTrip '{trip_name}' added with ID: {trip_id}")
    return trip_id

def update_trip(db_name, trip_id, trip_name=None, destinations=None, start_date=None, end_date=None, weather_note=None):
    """Updates an existing trip's information."""
    conn = sqlite3.connect(db_name)
    cursor = conn.cursor()
    
    updates = []
    params = []
    if trip_name is not None:
        updates.append("trip_name = ?")
        params.append(trip_name)
    if destinations is not None:
        updates.append("destinations = ?")
        params.append(destinations)
    if start_date is not None:
        updates.append("start_date = ?")
        params.append(start_date)
    if end_date is not None:
        updates.append("end_date = ?")
        params.append(end_date)
    if weather_note is not None:
        updates.append("weather_note = ?")
        params.append(weather_note)
    
    if updates:
        query = f"UPDATE Trips SET {', '.join(updates)} WHERE trip_id = ?"
        params.append(trip_id)
        cursor.execute(query, tuple(params))
        conn.commit()
        print(f"Trip ID {trip_id} updated.")
    else:
        print("No updates provided for the trip.")
    conn.close()

def delete_trip(db_name, trip_id):
    """Deletes a trip and all its associated itinerary items."""
    conn = sqlite3.connect(db_name)
    cursor = conn.cursor()
    cursor.execute('DELETE FROM Trips WHERE trip_id = ?', (trip_id,))
    conn.commit()
    conn.close()
    print(f"Trip ID {trip_id} and its itinerary items deleted.")


# --- Itinerary Item Management Functions ---
def add_itinerary_item(db_name, trip_id, date, category, activity, time=None, location=None, original_cost=0.0, currency='USD', travel_time=None, notes=None):
    """
    Adds a new itinerary item to a specific trip.
    It automatically converts the cost to USD using the stored exchange rates.
    """
    conn = sqlite3.connect(db_name)
    cursor = conn.cursor()
    
    # Get exchange rate and calculate cost in USD
    rate = get_exchange_rate(db_name, currency)
    cost_usd = original_cost * rate if rate else original_cost
    
    cursor.execute('''
        INSERT INTO ItineraryItems (trip_id, date, time, category, activity, location, original_cost, currency, cost_usd, travel_time, notes)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    ''', (trip_id, date, time, category, activity, location, original_cost, currency, cost_usd, travel_time, notes))
    conn.commit()
    
    # Update the total estimated cost for the trip
    total_cost_usd = calculate_total_cost_usd(db_name, trip_id)
    cursor.execute('UPDATE Trips SET estimated_cost_usd = ? WHERE trip_id = ?', (total_cost_usd, trip_id))
    conn.commit()
    
    item_id = cursor.lastrowid
    conn.close()
    print(f"Itinerary item '{activity}' added for Trip ID {trip_id} with ID: {item_id}")
    return item_id

def update_itinerary_item(db_name, item_id, date=None, time=None, category=None, activity=None, location=None, original_cost=None, currency=None, travel_time=None, notes=None):
    """Updates an existing itinerary item, re-calculating the USD cost if needed."""
    conn = sqlite3.connect(db_name)
    cursor = conn.cursor()

    updates = []
    params = []
    
    # Check for currency or cost changes that would require a re-calculation
    cost_updated = False
    new_currency = currency
    new_original_cost = original_cost

    if original_cost is not None:
        updates.append("original_cost = ?")
        params.append(original_cost)
        cost_updated = True
    if currency is not None:
        updates.append("currency = ?")
        params.append(currency)
        cost_updated = True

    # Get current values if not provided
    if cost_updated:
        cursor.execute("SELECT original_cost, currency FROM ItineraryItems WHERE item_id = ?", (item_id,))
        current_item = cursor.fetchone()
        if new_original_cost is None:
            new_original_cost = current_item[0]
        if new_currency is None:
            new_currency = current_item[1]
        
        rate = get_exchange_rate(db_name, new_currency)
        cost_usd = new_original_cost * rate if rate else new_original_cost
        updates.append("cost_usd = ?")
        params.append(cost_usd)

    if date is not None:
        updates.append("date = ?")
        params.append(date)
    if time is not None:
        updates.append("time = ?")
        params.append(time)
    if category is not None:
        updates.append("category = ?")
        params.append(category)
    if activity is not None:
        updates.append("activity = ?")
        params.append(activity)
    if location is not None:
        updates.append("location = ?")
        params.append(location)
    if travel_time is not None:
        updates.append("travel_time = ?")
        params.append(travel_time)
    if notes is not None:
        updates.append("notes = ?")
        params.append(notes)
    
    if updates:
        query = f"UPDATE ItineraryItems SET {', '.join(updates)} WHERE item_id = ?"
        params.append(item_id)
        cursor.execute(query, tuple(params))
        conn.commit()

        # Update the total estimated cost for the trip
        cursor.execute("SELECT trip_id FROM ItineraryItems WHERE item_id = ?", (item_id,))
        trip_id = cursor.fetchone()[0]
        total_cost_usd = calculate_total_cost_usd(db_name, trip_id)
        cursor.execute('UPDATE Trips SET estimated_cost_usd = ? WHERE trip_id = ?', (total_cost_usd, trip_id))
        conn.commit()

        print(f"Itinerary item ID {item_id} updated.")
    else:
        print("No updates provided for the itinerary item.")
    conn.close()

def delete_itinerary_item(db_name, item_id):
    """Deletes a specific itinerary item and updates the trip's total cost."""
    conn = sqlite3.connect(db_name)
    cursor = conn.cursor()
    cursor.execute("SELECT trip_id FROM ItineraryItems WHERE item_id = ?", (item_id,))
    result = cursor.fetchone()
    if result:
        trip_id = result[0]
        cursor.execute('DELETE FROM ItineraryItems WHERE item_id = ?', (item_id,))
        conn.commit()
        
        total_cost_usd = calculate_total_cost_usd(db_name, trip_id)
        cursor.execute('UPDATE Trips SET estimated_cost_usd = ? WHERE trip_id = ?', (total_cost_usd, trip_id))
        conn.commit()
        print(f"Itinerary item ID {item_id} deleted.")
    else:
        print(f"Itinerary item ID {item_id} not found.")
    conn.close()


def get_itinerary_for_trip(db_name, trip_id):
    """Retrieves all itinerary items for a given trip."""
    conn = sqlite3.connect(db_name)
    cursor = conn.cursor()
    cursor.execute('SELECT * FROM ItineraryItems WHERE trip_id = ? ORDER BY date, time', (trip_id,))
    items = cursor.fetchall()
    conn.close()
    return items

def finalize_and_print_itinerary(db_name, trip_id):
    """Generates a nicely formatted and printable itinerary."""
    conn = sqlite3.connect(db_name)
    cursor = conn.cursor()
    cursor.execute('SELECT * FROM Trips WHERE trip_id = ?', (trip_id,))
    trip = cursor.fetchone()
    
    if not trip:
        print("Trip not found.")
        conn.close()
        return

    trip_id, trip_name, destinations, start_date, end_date, estimated_cost_usd, weather_note = trip
    
    print("=" * 80)
    print(f" FINALIZED TRIP ITINERARY ".center(80, '='))
    print("=" * 80)
    print(f" Trip Name: {trip_name}")
    print(f" Destinations: {destinations}")
    print(f" Dates: {start_date} to {end_date}")
    print(f" Estimated Total Cost: ${estimated_cost_usd:.2f} (USD)")
    if weather_note:
        print(f" Weather Note: {weather_note}")
    print("-" * 80)
    
    items = get_itinerary_for_trip(db_name, trip_id)
    if not items:
        print("No itinerary items found for this trip.")
    else:
        current_date = ""
        for item in items:
            item_id, trip_id, date, time, category, activity, location, original_cost, currency, cost_usd, travel_time, notes = item
            if date != current_date:
                print(f"\n- DAY: {date} -")
                current_date = date
            
            print(f"  Time: {time if time else 'N/A'}")
            print(f"  Activity: {activity} ({category})")
            if location:
                print(f"  Location: {location}")
            print(f"  Travel Time: {travel_time if travel_time else 'N/A'}")
            print(f"  Cost: {original_cost:.2f} {currency} (${cost_usd:.2f} USD)")
            if notes:
                print(f"  Notes: {notes}")
            print("")
    
    print("=" * 80)
    conn.close()


# --- Interactive Command-Line Interface ---
if __name__ == "__main__":
    DB_FILE = "my_trips.db"
    init_db(DB_FILE)

    print("\n--- Welcome to the Trip Planner! ---")
    trip_name = input("Enter trip name: ")
    destinations = input("Enter destinations (e.g., 'Paris, France; Rome, Italy'): ")
    start_date = input("Enter start date (YYYY-MM-DD): ")
    end_date = input("Enter end date (YYYY-MM-DD): ")
    weather_note = input("Enter a weather note (e.g., 'Expect rain in London'): ")
    
    my_trip_id = add_trip(DB_FILE, trip_name, destinations, start_date, end_date, weather_note)

    while True:
        print("\n--- Add Itinerary Items ---")
        item_date = input("Enter date for activity (YYYY-MM-DD) or 'done' to finish: ")
        if item_date.lower() == 'done':
            break

        item_time = input("Enter time (HH:MM, or leave blank): ")
        item_category = input("Enter category (e.g., 'Flight', 'Hotel', 'Activity'): ")
        item_activity = input("Enter activity description: ")
        item_location = input("Enter location (or leave blank): ")
        
        item_cost_str = input("Enter cost (e.g., 50.00): ")
        item_cost = float(item_cost_str) if item_cost_str else 0.0
        
        item_currency = input("Enter currency code (e.g., 'EUR', 'GBP', 'USD'): ").upper()
        item_travel_time = input("Enter travel time (e.g., '2 hours', '30 min walk', or leave blank): ")
        item_notes = input("Enter any notes (e.g., 'Check in 2 hours before flight'): ")

        add_itinerary_item(
            DB_FILE, 
            my_trip_id, 
            item_date, 
            item_category, 
            item_activity, 
            item_time, 
            item_location, 
            item_cost, 
            item_currency, 
            item_travel_time, 
            item_notes
        )

    print("\n--- Finalizing Trip Plan ---")
    finalize_and_print_itinerary(DB_FILE, my_trip_id)
    print("Your final itinerary has been printed. You can save or print this from your terminal.")
