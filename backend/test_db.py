import mysql.connector
from config import Config

def test_connection():
    try:
        connection = mysql.connector.connect(
            host=Config.MYSQL_HOST,
            user=Config.MYSQL_USER,
            password=Config.MYSQL_PASSWORD,
            database=Config.MYSQL_DB
        )
        
        if connection.is_connected():
            print("✅ Database connection successful!")
            print(f"Connected to: {Config.MYSQL_HOST}")
            print(f"Database: {Config.MYSQL_DB}")
            print(f"User: {Config.MYSQL_USER}")
            
            cursor = connection.cursor()
            cursor.execute("SELECT VERSION()")
            version = cursor.fetchone()
            print(f"MySQL Version: {version[0]}")
            
            cursor.close()
            connection.close()
            return True
            
    except mysql.connector.Error as e:
        print(f"❌ Database connection failed!")
        print(f"Error: {e}")
        print(f"\nTroubleshooting tips:")
        print(f"1. Make sure MySQL is running: sudo systemctl start mysql")
        print(f"2. Check credentials in .env file")
        print(f"3. Create the database: CREATE DATABASE campus_marketplace;")
        print(f"4. Check if user exists and has privileges")
        return False

if __name__ == "__main__":
    test_connection()