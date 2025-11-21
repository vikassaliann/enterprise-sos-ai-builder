import sqlite3
import os
import sys

# --- FIX: Look for the DB in the SAME folder as this script ---
# This ensures it works regardless of where you run it from.
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_NAME = os.path.join(BASE_DIR, "nm_sos.db")

def clear_screen():
    # Clear command for Windows or Linux/Mac
    os.system('cls' if os.name == 'nt' else 'clear')

def print_header(text):
    print("\n" + "=" * 60)
    print(f"   {text}")
    print("=" * 60)

def get_db_connection():
    if not os.path.exists(DB_NAME):
        print(f"Error: Database not found at: {DB_NAME}")
        print("Run the scraper first!")
        sys.exit(1)
    return sqlite3.connect(DB_NAME)

def view_filings(cursor, business_id):
    # JOIN query to get filings for specific business
    cursor.execute("SELECT filing_type, filing_date, filing_num FROM filings WHERE business_id=?", (business_id,))
    rows = cursor.fetchall()
    
    print(f"\n   --- FILING HISTORY ({len(rows)} records) ---")
    print(f"   {'-'*55}")
    print(f"   | {'Date':<12} | {'Filing Type':<25} | {'File #':<10} |")
    print(f"   {'-'*55}")
    
    if not rows:
        print("   | (No filings found)                                  |")
    else:
        for r in rows:
            # Truncate long types to fit the table
            ftype = (r[0][:23] + '..') if len(r[0]) > 23 else r[0]
            print(f"   | {r[1]:<12} | {ftype:<25} | {r[2]:<10} |")
    print(f"   {'-'*55}")

def show_business_details(conn, business_id):
    cursor = conn.cursor()
    cursor.execute("SELECT name, status, nm_id, record_num, agent_address FROM businesses WHERE id=?", (business_id,))
    biz = cursor.fetchone()
    
    if not biz:
        print("Error: Business not found.")
        return

    clear_screen()
    print_header(f"DETAILS: {biz[0]}")
    print(f"Status:      {biz[1]}")
    print(f"Business ID: {biz[2]}")
    print(f"Record Num:  {biz[3]}")
    print(f"Agent Addr:  {biz[4]}")
    
    # Show the linked filings
    view_filings(cursor, business_id)
    
    input("\nPress Enter to go back to the main list...")

def main_menu():
    if not os.path.exists(DB_NAME):
        print(f"Database not found at: {DB_NAME}")
        print("Please run 'nm_api_scraper.py' first.")
        return

    conn = get_db_connection()
    cursor = conn.cursor()
    
    while True:
        clear_screen()
        print_header("NEW MEXICO BUSINESS VIEWER")
        
        # Fetch all businesses with a count of their filings
        query = """
        SELECT b.id, b.name, b.status, count(f.id) 
        FROM businesses b 
        LEFT JOIN filings f ON b.id = f.business_id 
        GROUP BY b.id
        """
        cursor.execute(query)
        businesses = cursor.fetchall()
        
        print(f"{'ID':<4} | {'NAME':<40} | {'STATUS':<10} | {'FILINGS'}")
        print("-" * 75)
        
        for biz in businesses:
            # Truncate long names
            bname = (biz[1][:37] + '..') if len(biz[1]) > 37 else biz[1]
            print(f"{biz[0]:<4} | {bname:<40} | {biz[2]:<10} | {biz[3]}")
        
        print("-" * 75)
        choice = input("Enter ID to view details (or 'q' to quit) > ")
        
        if choice.lower() == 'q':
            break
        
        if choice.isdigit():
            show_business_details(conn, int(choice))
    
    conn.close()
    print("Goodbye!")

if __name__ == "__main__":
    main_menu()