import mysql.connector
from werkzeug.security import generate_password_hash

# Database configuration
DB_CONFIG = {
    'host': 'localhost',
    'user': 'root',
    'password': 'root123',
    'database': 'campus_marketplace'
}

def fix_admin_password():
    try:
        # Connect to database
        conn = mysql.connector.connect(**DB_CONFIG)
        cursor = conn.cursor()
        
        # Generate proper password hash for 'Admin@123'
        new_password = 'Admin@123'
        password_hash = generate_password_hash(new_password)
        
        print(f"Generated hash for password '{new_password}':")
        print(f"{password_hash}\n")
        
        # Update admin user
        cursor.execute("""
            UPDATE users 
            SET password_hash = %s 
            WHERE email = 'admin@campusmarket.com' OR username = 'admin'
        """, (password_hash,))
        
        conn.commit()
        
        if cursor.rowcount > 0:
            print(f"✅ Admin password updated successfully!")
            print(f"   Email: admin@campusmarket.com")
            print(f"   Password: {new_password}")
        else:
            print("❌ Admin user not found. Creating new admin...")
            
            # Insert new admin if not exists
            cursor.execute("""
                INSERT INTO users (
                    full_name, username, email, phone, password_hash, 
                    university, campus, is_admin, is_verified, verification_status
                ) VALUES (%s, %s, %s, %s, %s, %s, %s, 1, 1, 'verified')
            """, ('System Administrator', 'admin', 'admin@campusmarket.com', 
                  '0712345678', password_hash, 'System', 'Main Campus'))
            conn.commit()
            print(f"✅ New admin created successfully!")
            print(f"   Email: admin@campusmarket.com")
            print(f"   Password: {new_password}")
        
        cursor.close()
        conn.close()
        
    except mysql.connector.Error as err:
        print(f"Database error: {err}")
    except Exception as e:
        print(f"Error: {e}")

if __name__ == "__main__":
    fix_admin_password()