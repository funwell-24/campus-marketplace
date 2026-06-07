import mysql.connector

DB_CONFIG = {
    'host': 'localhost',
    'user': 'root',
    'password': 'root123',
    'database': 'campus_marketplace'
}

def add_columns():
    try:
        conn = mysql.connector.connect(**DB_CONFIG)
        cursor = conn.cursor()
        
        # Columns to add to users table
        users_columns = [
            ("verified_by", "INT NULL"),
            ("verified_at", "TIMESTAMP NULL"),
            ("ban_reason", "TEXT NULL")
        ]
        
        # Columns to add to verification_requests table
        verification_columns = [
            ("reviewed_by", "INT NULL"),
            ("reviewed_at", "TIMESTAMP NULL"),
            ("admin_notes", "TEXT NULL")
        ]
        
        # Add columns to users table
        for col_name, col_type in users_columns:
            try:
                cursor.execute(f"ALTER TABLE users ADD COLUMN {col_name} {col_type}")
                print(f"✅ Added column '{col_name}' to users table")
            except mysql.connector.Error as err:
                if err.errno == 1060:  # Duplicate column
                    print(f"⚠️ Column '{col_name}' already exists in users table")
                else:
                    print(f"❌ Error adding '{col_name}': {err}")
        
        # Add columns to verification_requests table
        for col_name, col_type in verification_columns:
            try:
                cursor.execute(f"ALTER TABLE verification_requests ADD COLUMN {col_name} {col_type}")
                print(f"✅ Added column '{col_name}' to verification_requests table")
            except mysql.connector.Error as err:
                if err.errno == 1060:  # Duplicate column
                    print(f"⚠️ Column '{col_name}' already exists in verification_requests table")
                else:
                    print(f"❌ Error adding '{col_name}': {err}")
        
        conn.commit()
        cursor.close()
        conn.close()
        print("\n✅ Database update completed!")
        
    except Exception as e:
        print(f"❌ Connection error: {e}")

if __name__ == "__main__":
    add_columns()