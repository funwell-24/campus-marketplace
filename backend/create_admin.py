import mysql.connector
from werkzeug.security import generate_password_hash

# Database configuration
DB_CONFIG = {
    'host': 'localhost',
    'user': 'root',
    'password': 'root123',
    'database': 'campus_marketplace'
}

def create_admin():
    try:
        # Connect to database
        conn = mysql.connector.connect(**DB_CONFIG)
        cursor = conn.cursor(dictionary=True)
        
        # Admin details
        admin_data = {
            'full_name': 'System Administrator',
            'username': 'admin',
            'email': 'admin@campusmarket.com',
            'phone': '0712345678',
            'password': 'Admin@123',
            'university': 'System',
            'campus': 'Main Campus'
        }
        
        # Generate password hash
        password_hash = generate_password_hash(admin_data['password'])
        
        # Check if admin already exists
        cursor.execute("SELECT id FROM users WHERE email = %s", (admin_data['email'],))
        existing = cursor.fetchone()
        
        if existing:
            print(f"Admin user already exists with ID: {existing['id']}")
            # Update existing user to admin
            cursor.execute("""
                UPDATE users 
                SET is_admin = 1, 
                    is_verified = 1, 
                    verification_status = 'verified'
                WHERE email = %s
            """, (admin_data['email'],))
            print("Updated existing user to admin!")
        else:
            # Insert new admin
            query = """
                INSERT INTO users (
                    full_name, username, email, phone, password_hash, 
                    university, campus, is_admin, is_verified, verification_status, created_at
                ) VALUES (%s, %s, %s, %s, %s, %s, %s, 1, 1, 'verified', NOW())
            """
            cursor.execute(query, (
                admin_data['full_name'],
                admin_data['username'],
                admin_data['email'],
                admin_data['phone'],
                password_hash,
                admin_data['university'],
                admin_data['campus']
            ))
            print("Admin user created successfully!")
        
        conn.commit()
        print("\n=== Admin Login Credentials ===")
        print(f"Email: {admin_data['email']}")
        print(f"Password: {admin_data['password']}")
        print("================================")
        
        cursor.close()
        conn.close()
        
    except mysql.connector.Error as err:
        print(f"Database error: {err}")
    except Exception as e:
        print(f"Error: {e}")

if __name__ == "__main__":
    create_admin()