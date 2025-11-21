import sqlite3
import os
import sys

# --- FIX: Look for the DB in the SAME folder as this script ---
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
            # --- FIX: Handle None values safely ---
            ftype_raw = r[0] if r[0] is not None else "Unknown"
            fdate_raw = r[1] if r[1] is not None else "N/A"
            fnum_raw = r[2] if r[2] is not None else "N/A"

            # Truncate long types to fit the table
            ftype = (ftype_raw[:23] + '..') if len(ftype_raw) > 23 else ftype_raw
            
            # Print safely
            print(f"   | {fdate_raw:<12} | {ftype:<25} | {fnum_raw:<10} |")
    print(f"   {'-'*55}")

def show_business_details(conn, business_id):
    cursor = conn.cursor()
    cursor.execute("SELECT name, status, nm_id, record_num, agent_address FROM businesses WHERE id=?", (business_id,))
    biz = cursor.fetchone()
    
    if not biz:
        print("Error: Business not found.")
        return

    # --- FIX: Handle None values in main details ---
    name = biz[0] if biz[0] else "Unknown"
    status = biz[1] if biz[1] else "N/A"
    nm_id = biz[2] if biz[2] else "N/A"
    rec_num = biz[3] if biz[3] else "N/A"
    agent = biz[4] if biz[4] else "N/A"

    clear_screen()
    print_header(f"DETAILS: {name}")
    print(f"Status:      {status}")
    print(f"Business ID: {nm_id}")
    print(f"Record Num:  {rec_num}")
    print(f"Agent Addr:  {agent}")
    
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
            b_id = biz[0]
            # Handle None values for list display
            b_name_raw = biz[1] if biz[1] else "Unknown"
            b_status_raw = biz[2] if biz[2] else "N/A"
            b_filings = biz[3]

            # Truncate long names
            bname = (b_name_raw[:37] + '..') if len(b_name_raw) > 37 else b_name_raw
            # Truncate status
            bstatus = b_status_raw[:10]
            
            print(f"{b_id:<4} | {bname:<40} | {bstatus:<10} | {b_filings}")
        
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