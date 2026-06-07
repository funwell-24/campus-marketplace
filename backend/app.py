from flask import Flask, send_from_directory, jsonify, request
from flask_cors import CORS
from flask_jwt_extended import JWTManager, create_access_token, jwt_required, get_jwt_identity
from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.utils import secure_filename
import mysql.connector
from datetime import timedelta, datetime
import os
import re

app = Flask(__name__, static_folder='../frontend', static_url_path='')

# Configuration
app.config['SECRET_KEY'] = 'dev-secret-key-change-in-production'
app.config['JWT_SECRET_KEY'] = 'jwt-secret-key-change-this'
app.config['JWT_ACCESS_TOKEN_EXPIRES'] = timedelta(days=7)

# File upload configuration
UPLOAD_FOLDER = 'uploads'
ALLOWED_EXTENSIONS = {'png', 'jpg', 'jpeg', 'gif', 'pdf'}
app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER
app.config['MAX_CONTENT_LENGTH'] = 16 * 1024 * 1024

# Create upload folder if it doesn't exist
os.makedirs(UPLOAD_FOLDER, exist_ok=True)

# Database configuration
DB_CONFIG = {
    'host': 'localhost',
    'user': 'root',
    'password': 'root123',
    'database': 'campus_marketplace'
}

# CORS configuration
CORS(app, resources={
    r"/api/*": {
        "origins": ["http://localhost:5000", "http://127.0.0.1:5000", "*"],
        "methods": ["GET", "POST", "PUT", "DELETE", "OPTIONS"],
        "allow_headers": ["Content-Type", "Authorization"]
    }
})

jwt = JWTManager(app)

def get_db():
    try:
        return mysql.connector.connect(**DB_CONFIG)
    except mysql.connector.Error as err:
        print(f"Database connection error: {err}")
        return None

def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

def validate_email(email):
    pattern = r'^[\w\.-]+@[\w\.-]+\.\w+$'
    return re.match(pattern, email) is not None

def validate_phone(phone):
    pattern = r'^(\+254|0)[0-9]{9}$'
    return re.match(pattern, phone) is not None

# ============ AUTH ROUTES ============

@app.route('/api/auth/register-with-verification', methods=['POST'])
def register_with_verification():
    try:
        full_name = request.form.get('full_name')
        username = request.form.get('username')
        email = request.form.get('email')
        phone = request.form.get('phone')
        password = request.form.get('password')
        university = request.form.get('university')
        campus = request.form.get('campus')
        student_id = request.form.get('student_id')
        
        if not all([full_name, username, email, phone, password, university, campus]):
            return jsonify({'error': 'All fields are required'}), 400
        
        student_id_file = request.files.get('student_id_image')
        school_id_file = request.files.get('school_id_image')
        
        if not student_id_file or not school_id_file:
            return jsonify({'error': 'Both Student ID and School ID are required'}), 400
        
        if not validate_email(email):
            return jsonify({'error': 'Invalid email format'}), 400
        
        if not validate_phone(phone):
            return jsonify({'error': 'Invalid phone number. Use format: 0712345678 or +254712345678'}), 400
        
        if len(password) < 6:
            return jsonify({'error': 'Password must be at least 6 characters'}), 400
        
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        student_id_filename = secure_filename(f"studentid_{username}_{timestamp}_{student_id_file.filename}")
        school_id_filename = secure_filename(f"schoolid_{username}_{timestamp}_{school_id_file.filename}")
        
        student_id_path = os.path.join(app.config['UPLOAD_FOLDER'], student_id_filename)
        school_id_path = os.path.join(app.config['UPLOAD_FOLDER'], school_id_filename)
        
        student_id_file.save(student_id_path)
        school_id_file.save(school_id_path)
        
        db = get_db()
        if not db:
            return jsonify({'error': 'Database connection failed'}), 500
        
        cursor = db.cursor(dictionary=True)
        
        cursor.execute("SELECT id FROM users WHERE email = %s OR username = %s", (email, username))
        if cursor.fetchone():
            return jsonify({'error': 'User already exists'}), 409
        
        password_hash = generate_password_hash(password)
        query = """
            INSERT INTO users (full_name, username, email, phone, password_hash, 
                              university, campus, student_id, verification_status,
                              student_id_image, school_id_image, submitted_at)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, 'pending', %s, %s, NOW())
        """
        cursor.execute(query, (full_name, username, email, phone, password_hash,
                              university, campus, student_id, student_id_path, school_id_path))
        
        user_id = cursor.lastrowid
        
        cursor.execute("""
            INSERT INTO verification_requests (user_id, student_id_image, school_id_image, status)
            VALUES (%s, %s, %s, 'pending')
        """, (user_id, student_id_path, school_id_path))
        
        db.commit()
        cursor.close()
        db.close()
        
        return jsonify({'message': 'Registration successful! Your account is pending admin verification.'}), 201
        
    except Exception as e:
        print(f"Registration error: {str(e)}")
        return jsonify({'error': str(e)}), 500

@app.route('/api/auth/login', methods=['POST'])
def login():
    data = request.json
    email = data.get('email')
    password = data.get('password')
    
    if not email or not password:
        return jsonify({'error': 'Email and password required'}), 400
    
    db = get_db()
    if not db:
        return jsonify({'error': 'Database connection failed'}), 500
    
    cursor = db.cursor(dictionary=True)
    
    try:
        cursor.execute("SELECT * FROM users WHERE email = %s", (email,))
        user = cursor.fetchone()
        
        if not user or not check_password_hash(user['password_hash'], password):
            return jsonify({'error': 'Invalid credentials'}), 401
        
        if user['verification_status'] == 'pending':
            return jsonify({'error': 'ACCOUNT_NOT_VERIFIED', 'message': 'Your account is pending verification. Please wait for admin approval.'}), 401
        elif user['verification_status'] == 'rejected':
            return jsonify({'error': 'ACCOUNT_REJECTED', 'message': f"Your account was rejected. Reason: {user['verification_reason']}"}), 401
        elif user['verification_status'] != 'verified':
            return jsonify({'error': 'ACCOUNT_NOT_VERIFIED', 'message': 'Please wait for admin verification'}), 401
        
        if user['is_banned']:
            return jsonify({'error': 'Account is banned'}), 403
        
        cursor.execute("UPDATE users SET last_login = NOW() WHERE id = %s", (user['id'],))
        db.commit()
        
        access_token = create_access_token(identity=str(user['id']))
        
        return jsonify({
            'access_token': access_token,
            'user': {
                'id': user['id'],
                'username': user['username'],
                'email': user['email'],
                'full_name': user['full_name'],
                'university': user['university'],
                'is_verified': bool(user['is_verified']),
                'is_admin': bool(user['is_admin']),
                'rating': float(user['rating']) if user['rating'] else 0
            }
        })
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500
    finally:
        cursor.close()
        db.close()

# ============ USER PROFILE ROUTE (MOST IMPORTANT - THIS WAS MISSING) ============

@app.route('/api/users/profile', methods=['GET', 'OPTIONS'])
@jwt_required()
def get_profile():
    """Get current user profile"""
    if request.method == 'OPTIONS':
        return jsonify({'message': 'OK'}), 200
    
    try:
        user_id = get_jwt_identity()
        print(f"Fetching profile for user_id: {user_id}")  # Debug log
        
        db = get_db()
        if not db:
            return jsonify({'error': 'Database connection failed'}), 500
        
        cursor = db.cursor(dictionary=True)
        
        cursor.execute("""
            SELECT id, full_name, username, email, phone, university, campus, 
                   student_id, profile_photo, is_verified, is_admin, rating, 
                   total_sales, created_at, last_login, verification_status
            FROM users WHERE id = %s
        """, (user_id,))
        
        user = cursor.fetchone()
        cursor.close()
        db.close()
        
        if not user:
            return jsonify({'error': 'User not found'}), 404
        
        if user['rating']:
            user['rating'] = float(user['rating'])
        
        print(f"Profile found: {user['username']}")  # Debug log
        return jsonify(user)
        
    except Exception as e:
        print(f"Error in get_profile: {str(e)}")
        return jsonify({'error': str(e)}), 500

# ============ IMAGE UPLOAD ROUTE ============

@app.route('/api/upload-images', methods=['POST', 'OPTIONS'])
@jwt_required()
def upload_images():
    """Upload product images"""
    if request.method == 'OPTIONS':
        return jsonify({'message': 'OK'}), 200
    
    try:
        print("Upload request received")  # Debug log
        print(f"Files: {request.files}")  # Debug log
        
        if 'images' not in request.files:
            return jsonify({'error': 'No images provided'}), 400
        
        files = request.files.getlist('images')
        
        if len(files) == 0:
            return jsonify({'error': 'No images selected'}), 400
        
        if len(files) > 5:
            return jsonify({'error': 'Maximum 5 images allowed'}), 400
        
        uploaded_urls = []
        
        for file in files:
            if file and file.filename and allowed_file(file.filename):
                # Generate unique filename
                timestamp = datetime.now().strftime('%Y%m%d_%H%M%S_%f')
                filename = secure_filename(f"product_{timestamp}_{file.filename}")
                filepath = os.path.join(app.config['UPLOAD_FOLDER'], filename)
                file.save(filepath)
                image_url = f"/uploads/{filename}"
                uploaded_urls.append(image_url)
                print(f"Uploaded: {image_url}")  # Debug log
            else:
                print(f"Invalid file: {file.filename if file else 'None'}")  # Debug log
                return jsonify({'error': f'Invalid file type. Allowed: png, jpg, jpeg, gif, pdf'}), 400
        
        if not uploaded_urls:
            return jsonify({'error': 'No valid images uploaded'}), 400
        
        return jsonify({
            'message': f'Successfully uploaded {len(uploaded_urls)} images',
            'image_urls': uploaded_urls
        }), 200
        
    except Exception as e:
        print(f"Upload error: {str(e)}")
        return jsonify({'error': str(e)}), 500

# ============ PRODUCT ROUTES ============

@app.route('/api/products', methods=['GET'])
def get_products():
    page = request.args.get('page', 1, type=int)
    per_page = 12
    offset = (page - 1) * per_page
    
    db = get_db()
    cursor = db.cursor(dictionary=True)
    
    try:
        query = """
            SELECT p.*, u.username, u.full_name, u.rating as seller_rating,
                   u.is_verified as seller_verified,
                   (SELECT image_url FROM product_images WHERE product_id = p.id AND is_primary = TRUE LIMIT 1) as primary_image
            FROM products p
            JOIN users u ON p.seller_id = u.id
            WHERE p.product_status = 'active' AND u.verification_status = 'verified'
            ORDER BY p.created_at DESC
            LIMIT %s OFFSET %s
        """
        
        cursor.execute(query, (per_page, offset))
        products = cursor.fetchall()
        
        for product in products:
            if product['price']:
                product['price'] = float(product['price'])
        
        cursor.execute("SELECT COUNT(*) as total FROM products p JOIN users u ON p.seller_id = u.id WHERE p.product_status = 'active' AND u.verification_status = 'verified'")
        total = cursor.fetchone()['total']
        
        cursor.close()
        db.close()
        
        return jsonify({
            'products': products,
            'total': total,
            'page': page,
            'per_page': per_page,
            'total_pages': (total + per_page - 1) // per_page
        })
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/api/my-products', methods=['GET'])
@jwt_required()
def get_my_products():
    try:
        user_id = get_jwt_identity()
        db = get_db()
        cursor = db.cursor(dictionary=True)
        
        cursor.execute("""
            SELECT p.*, 
                   (SELECT image_url FROM product_images WHERE product_id = p.id AND is_primary = TRUE LIMIT 1) as image
            FROM products p
            WHERE p.seller_id = %s
            ORDER BY p.created_at DESC
        """, (user_id,))
        
        products = cursor.fetchall()
        
        for product in products:
            if product['price']:
                product['price'] = float(product['price'])
        
        cursor.close()
        db.close()
        
        return jsonify(products)
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/api/products', methods=['POST'])
@jwt_required()
def create_product():
    user_id = get_jwt_identity()
    data = request.json
    
    required_fields = ['title', 'description', 'category', 'price', 'university']
    missing_fields = [field for field in required_fields if field not in data]
    if missing_fields:
        return jsonify({'error': f'Missing fields: {", ".join(missing_fields)}'}), 400
    
    db = get_db()
    if not db:
        return jsonify({'error': 'Database connection failed'}), 500
    
    cursor = db.cursor()
    
    try:
        query = """
            INSERT INTO products (seller_id, title, description, category, 
                                product_condition, price, is_negotiable, university, 
                                location, delivery_option, product_status)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, 'pending')
        """
        
        cursor.execute(query, (
            user_id, data['title'], data['description'], data['category'],
            data.get('condition', 'used'), data['price'], 
            data.get('is_negotiable', False), data['university'],
            data.get('location'), data.get('delivery_option', 'pickup')
        ))
        
        product_id = cursor.lastrowid
        
        if 'images' in data and data['images']:
            for i, image_url in enumerate(data['images']):
                cursor.execute(
                    "INSERT INTO product_images (product_id, image_url, is_primary) VALUES (%s, %s, %s)",
                    (product_id, image_url, i == 0)
                )
        
        db.commit()
        cursor.close()
        db.close()
        
        return jsonify({'message': 'Product created successfully', 'product_id': product_id}), 201
        
    except Exception as e:
        db.rollback()
        return jsonify({'error': str(e)}), 500

# ============ DASHBOARD STATS ============

@app.route('/api/dashboard/stats', methods=['GET'])
@jwt_required()
def get_dashboard_stats():
    try:
        user_id = get_jwt_identity()
        db = get_db()
        cursor = db.cursor(dictionary=True)
        
        cursor.execute("""
            SELECT 
                COUNT(*) as total_products,
                SUM(CASE WHEN product_status = 'active' THEN 1 ELSE 0 END) as active_products,
                SUM(CASE WHEN product_status = 'sold' THEN 1 ELSE 0 END) as sold_products,
                SUM(CASE WHEN product_status = 'pending' THEN 1 ELSE 0 END) as pending_products
            FROM products WHERE seller_id = %s
        """, (user_id,))
        product_stats = cursor.fetchone()
        
        cursor.execute("""
            SELECT 
                COUNT(*) as total_sales,
                COALESCE(SUM(amount), 0) as total_earnings
            FROM orders WHERE seller_id = %s AND order_status = 'delivered'
        """, (user_id,))
        sales_data = cursor.fetchone()
        
        cursor.close()
        db.close()
        
        return jsonify({
            'products': {
                'total': product_stats['total_products'] or 0,
                'active': product_stats['active_products'] or 0,
                'sold': product_stats['sold_products'] or 0,
                'pending': product_stats['pending_products'] or 0
            },
            'sales': {
                'total': sales_data['total_sales'] or 0,
                'earnings': float(sales_data['total_earnings'] or 0)
            }
        })
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500

# ============ PUBLIC STATS ============

@app.route('/api/stats', methods=['GET'])
def get_stats():
    db = get_db()
    cursor = db.cursor(dictionary=True)
    
    try:
        cursor.execute("SELECT COUNT(*) as total FROM products WHERE product_status = 'active'")
        total_products = cursor.fetchone()['total']
        
        cursor.execute("SELECT COUNT(DISTINCT seller_id) as total FROM products WHERE product_status = 'active'")
        active_sellers = cursor.fetchone()['total']
        
        cursor.execute("SELECT COUNT(DISTINCT university) as total FROM users WHERE verification_status = 'verified'")
        universities = cursor.fetchone()['total']
        
        cursor.execute("SELECT COUNT(*) as total FROM products WHERE product_status = 'sold'")
        products_sold = cursor.fetchone()['total']
        
        cursor.close()
        db.close()
        
        return jsonify({
            'total_products': total_products,
            'active_sellers': active_sellers,
            'universities': universities,
            'products_sold': products_sold
        })
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500

# ============ CATEGORIES ============

@app.route('/api/categories', methods=['GET'])
def get_categories():
    db = get_db()
    cursor = db.cursor(dictionary=True)
    
    try:
        cursor.execute("SELECT * FROM categories WHERE parent_id IS NULL")
        categories = cursor.fetchall()
        cursor.close()
        db.close()
        return jsonify(categories)
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500

# ============ ADMIN DASHBOARD STATS ============

@app.route('/api/admin/dashboard/stats', methods=['GET'])
@jwt_required()
def get_admin_dashboard_stats():
    user_id = get_jwt_identity()
    db = get_db()
    cursor = db.cursor(dictionary=True)
    
    cursor.execute("SELECT is_admin FROM users WHERE id = %s", (user_id,))
    user = cursor.fetchone()
    if not user or not user['is_admin']:
        return jsonify({'error': 'Admin access required'}), 403
    
    cursor.execute("SELECT COUNT(*) as total FROM users WHERE is_admin = 0")
    total_users = cursor.fetchone()['total']
    
    cursor.execute("SELECT COUNT(*) as total FROM users WHERE verification_status = 'pending'")
    pending_users = cursor.fetchone()['total']
    
    cursor.execute("SELECT COUNT(*) as total FROM products")
    total_products = cursor.fetchone()['total']
    
    cursor.execute("SELECT COUNT(*) as total FROM products WHERE product_status = 'pending'")
    pending_products = cursor.fetchone()['total']
    
    cursor.execute("SELECT COUNT(*) as total FROM orders")
    total_orders = cursor.fetchone()['total']
    
    cursor.execute("SELECT COALESCE(SUM(amount), 0) as revenue FROM orders WHERE order_status = 'delivered'")
    revenue = cursor.fetchone()
    
    cursor.close()
    db.close()
    
    return jsonify({
        'users': {
            'total': total_users,
            'pending_verification': pending_users
        },
        'products': {
            'total': total_products,
            'pending': pending_products
        },
        'orders': {
            'total': total_orders,
            'revenue': float(revenue['revenue']) if revenue['revenue'] else 0
        }
    })

# ============ SERVE FRONTEND ============

@app.route('/')
def serve_index():
    return send_from_directory('../frontend', 'index.html')

@app.route('/login.html')
def serve_login():
    return send_from_directory('../frontend', 'login.html')

@app.route('/register.html')
def serve_register():
    return send_from_directory('../frontend', 'register.html')

@app.route('/user/<path:path>')
def serve_user_files(path):
    return send_from_directory('../frontend/user', path)

@app.route('/admin/<path:path>')
def serve_admin_files(path):
    return send_from_directory('../frontend/admin', path)

@app.route('/uploads/<path:filename>')
def serve_upload(filename):
    return send_from_directory('uploads', filename)

@app.route('/<path:path>')
def serve_static(path):
    frontend_path = os.path.join('../frontend', path)
    if os.path.exists(frontend_path):
        return send_from_directory('../frontend', path)
    return jsonify({'error': 'File not found'}), 404


# ============ CHAT ROUTES ============

@app.route('/api/chat/conversations', methods=['GET', 'OPTIONS'])
@jwt_required()
def get_conversations():
    """Get all conversations for the current user"""
    if request.method == 'OPTIONS':
        return jsonify({'message': 'OK'}), 200
    
    user_id = get_jwt_identity()
    db = get_db()
    if not db:
        return jsonify({'error': 'Database connection failed'}), 500
    
    cursor = db.cursor(dictionary=True)
    
    try:
        query = """
            SELECT DISTINCT 
                CASE 
                    WHEN m.sender_id = %s THEN m.receiver_id 
                    ELSE m.sender_id 
                END as other_user_id,
                u.username,
                u.full_name,
                u.profile_photo,
                u.is_verified,
                (
                    SELECT message 
                    FROM messages 
                    WHERE (sender_id = %s AND receiver_id = other_user_id) 
                       OR (sender_id = other_user_id AND receiver_id = %s) 
                    ORDER BY created_at DESC 
                    LIMIT 1
                ) as last_message,
                (
                    SELECT created_at 
                    FROM messages 
                    WHERE (sender_id = %s AND receiver_id = other_user_id) 
                       OR (sender_id = other_user_id AND receiver_id = %s) 
                    ORDER BY created_at DESC 
                    LIMIT 1
                ) as last_message_time,
                (
                    SELECT COUNT(*) 
                    FROM messages 
                    WHERE sender_id = other_user_id 
                      AND receiver_id = %s 
                      AND is_read = FALSE
                ) as unread_count
            FROM messages m
            JOIN users u ON u.id = CASE 
                WHEN m.sender_id = %s THEN m.receiver_id 
                ELSE m.sender_id 
            END
            WHERE m.sender_id = %s OR m.receiver_id = %s
            GROUP BY other_user_id, u.username, u.full_name, u.profile_photo, u.is_verified
            ORDER BY last_message_time DESC
        """
        
        cursor.execute(query, (
            user_id, user_id, user_id, user_id, user_id, 
            user_id, user_id, user_id, user_id
        ))
        conversations = cursor.fetchall()
        
        cursor.close()
        db.close()
        
        return jsonify(conversations)
        
    except Exception as e:
        print(f"Error in get_conversations: {str(e)}")
        return jsonify({'error': str(e)}), 500

@app.route('/api/chat/messages/<int:other_user_id>', methods=['GET', 'OPTIONS'])
@jwt_required()
def get_messages(other_user_id):
    """Get messages between current user and another user"""
    if request.method == 'OPTIONS':
        return jsonify({'message': 'OK'}), 200
    
    user_id = get_jwt_identity()
    db = get_db()
    if not db:
        return jsonify({'error': 'Database connection failed'}), 500
    
    cursor = db.cursor(dictionary=True)
    
    try:
        # Get messages
        cursor.execute("""
            SELECT m.*, u.username, u.full_name, u.profile_photo
            FROM messages m
            JOIN users u ON m.sender_id = u.id
            WHERE (m.sender_id = %s AND m.receiver_id = %s)
               OR (m.sender_id = %s AND m.receiver_id = %s)
            ORDER BY m.created_at ASC
        """, (user_id, other_user_id, other_user_id, user_id))
        
        messages = cursor.fetchall()
        
        # Mark unread messages as read
        cursor.execute("""
            UPDATE messages 
            SET is_read = TRUE 
            WHERE sender_id = %s AND receiver_id = %s AND is_read = FALSE
        """, (other_user_id, user_id))
        db.commit()
        
        # Get other user info
        cursor.execute("""
            SELECT id, username, full_name, profile_photo, is_verified 
            FROM users WHERE id = %s
        """, (other_user_id,))
        other_user = cursor.fetchone()
        
        cursor.close()
        db.close()
        
        # Format dates for JSON
        for msg in messages:
            if msg['created_at']:
                msg['created_at'] = msg['created_at'].isoformat()
        
        return jsonify({
            'messages': messages,
            'other_user': other_user
        })
        
    except Exception as e:
        print(f"Error in get_messages: {str(e)}")
        return jsonify({'error': str(e)}), 500

@app.route('/api/chat/send', methods=['POST', 'OPTIONS'])
@jwt_required()
def send_message():
    """Send a message to another user"""
    if request.method == 'OPTIONS':
        return jsonify({'message': 'OK'}), 200
    
    user_id = get_jwt_identity()
    data = request.json
    
    receiver_id = data.get('receiver_id')
    message = data.get('message')
    product_id = data.get('product_id')
    
    if not receiver_id or not message:
        return jsonify({'error': 'Receiver and message are required'}), 400
    
    db = get_db()
    if not db:
        return jsonify({'error': 'Database connection failed'}), 500
    
    cursor = db.cursor()
    
    try:
        cursor.execute("""
            INSERT INTO messages (sender_id, receiver_id, product_id, message, created_at)
            VALUES (%s, %s, %s, %s, NOW())
        """, (user_id, receiver_id, product_id, message))
        
        db.commit()
        message_id = cursor.lastrowid
        
        cursor.close()
        db.close()
        
        return jsonify({
            'message': 'Message sent successfully',
            'message_id': message_id
        }), 200
        
    except Exception as e:
        db.rollback()
        print(f"Error in send_message: {str(e)}")
        return jsonify({'error': str(e)}), 500

@app.route('/api/users/<int:user_id>', methods=['GET'])
def get_user_by_id(user_id):
    """Get user by ID for chat"""
    db = get_db()
    cursor = db.cursor(dictionary=True)
    
    cursor.execute("""
        SELECT id, username, full_name, profile_photo, is_verified 
        FROM users WHERE id = %s
    """, (user_id,))
    
    user = cursor.fetchone()
    cursor.close()
    db.close()
    
    if not user:
        return jsonify({'error': 'User not found'}), 404
    
    return jsonify(user)


# ============ ADMIN PRODUCT MANAGEMENT ROUTES ============

@app.route('/api/admin/products', methods=['GET', 'OPTIONS'])
@jwt_required()
def get_admin_products():
    """Get all products for admin (with filters)"""
    if request.method == 'OPTIONS':
        return jsonify({'message': 'OK'}), 200
    
    user_id = get_jwt_identity()
    status = request.args.get('status', 'pending')
    
    db = get_db()
    if not db:
        return jsonify({'error': 'Database connection failed'}), 500
    
    cursor = db.cursor(dictionary=True)
    
    # Check if admin
    cursor.execute("SELECT is_admin FROM users WHERE id = %s", (user_id,))
    user = cursor.fetchone()
    if not user or not user['is_admin']:
        return jsonify({'error': 'Admin access required'}), 403
    
    try:
        if status == 'pending':
            query = """
                SELECT p.*, u.username as seller_name, u.email as seller_email 
                FROM products p 
                JOIN users u ON p.seller_id = u.id 
                WHERE p.product_status = 'pending' 
                ORDER BY p.created_at DESC
            """
        elif status == 'active':
            query = """
                SELECT p.*, u.username as seller_name, u.email as seller_email 
                FROM products p 
                JOIN users u ON p.seller_id = u.id 
                WHERE p.product_status = 'active' 
                ORDER BY p.created_at DESC
            """
        elif status == 'rejected':
            query = """
                SELECT p.*, u.username as seller_name, u.email as seller_email 
                FROM products p 
                JOIN users u ON p.seller_id = u.id 
                WHERE p.product_status = 'rejected' 
                ORDER BY p.created_at DESC
            """
        else:
            query = """
                SELECT p.*, u.username as seller_name, u.email as seller_email 
                FROM products p 
                JOIN users u ON p.seller_id = u.id 
                ORDER BY p.created_at DESC
            """
        
        cursor.execute(query)
        products = cursor.fetchall()
        
        # Get primary image for each product
        for product in products:
            if product['price']:
                product['price'] = float(product['price'])
            cursor.execute("""
                SELECT image_url FROM product_images 
                WHERE product_id = %s AND is_primary = TRUE LIMIT 1
            """, (product['id'],))
            image = cursor.fetchone()
            product['image'] = image['image_url'] if image else None
        
        cursor.close()
        db.close()
        
        return jsonify(products)
        
    except Exception as e:
        print(f"Error in get_admin_products: {str(e)}")
        return jsonify({'error': str(e)}), 500

@app.route('/api/admin/products/<int:product_id>/approve', methods=['POST', 'OPTIONS'])
@jwt_required()
def admin_approve_product(product_id):
    """Admin approve a product"""
    if request.method == 'OPTIONS':
        return jsonify({'message': 'OK'}), 200
    
    user_id = get_jwt_identity()
    
    db = get_db()
    if not db:
        return jsonify({'error': 'Database connection failed'}), 500
    
    cursor = db.cursor()
    
    # Check if admin
    cursor.execute("SELECT is_admin FROM users WHERE id = %s", (user_id,))
    admin = cursor.fetchone()
    if not admin or not admin[0]:
        return jsonify({'error': 'Admin access required'}), 403
    
    try:
        cursor.execute("UPDATE products SET product_status = 'active' WHERE id = %s", (product_id,))
        db.commit()
        cursor.close()
        db.close()
        
        return jsonify({'message': 'Product approved successfully'}), 200
        
    except Exception as e:
        print(f"Error in admin_approve_product: {str(e)}")
        return jsonify({'error': str(e)}), 500

@app.route('/api/admin/products/<int:product_id>/reject', methods=['POST', 'OPTIONS'])
@jwt_required()
def admin_reject_product(product_id):
    """Admin reject a product"""
    if request.method == 'OPTIONS':
        return jsonify({'message': 'OK'}), 200
    
    user_id = get_jwt_identity()
    
    db = get_db()
    if not db:
        return jsonify({'error': 'Database connection failed'}), 500
    
    cursor = db.cursor()
    
    # Check if admin
    cursor.execute("SELECT is_admin FROM users WHERE id = %s", (user_id,))
    admin = cursor.fetchone()
    if not admin or not admin[0]:
        return jsonify({'error': 'Admin access required'}), 403
    
    try:
        cursor.execute("UPDATE products SET product_status = 'rejected' WHERE id = %s", (product_id,))
        db.commit()
        cursor.close()
        db.close()
        
        return jsonify({'message': 'Product rejected successfully'}), 200
        
    except Exception as e:
        print(f"Error in admin_reject_product: {str(e)}")
        return jsonify({'error': str(e)}), 500

@app.route('/api/admin/products/<int:product_id>/remove', methods=['POST', 'OPTIONS'])
@jwt_required()
def admin_remove_product(product_id):
    """Admin remove/delete a product"""
    if request.method == 'OPTIONS':
        return jsonify({'message': 'OK'}), 200
    
    user_id = get_jwt_identity()
    
    db = get_db()
    if not db:
        return jsonify({'error': 'Database connection failed'}), 500
    
    cursor = db.cursor()
    
    # Check if admin
    cursor.execute("SELECT is_admin FROM users WHERE id = %s", (user_id,))
    admin = cursor.fetchone()
    if not admin or not admin[0]:
        return jsonify({'error': 'Admin access required'}), 403
    
    try:
        # Delete product images first
        cursor.execute("DELETE FROM product_images WHERE product_id = %s", (product_id,))
        # Delete the product
        cursor.execute("DELETE FROM products WHERE id = %s", (product_id,))
        db.commit()
        cursor.close()
        db.close()
        
        return jsonify({'message': 'Product removed successfully'}), 200
        
    except Exception as e:
        print(f"Error in admin_remove_product: {str(e)}")
        return jsonify({'error': str(e)}), 500

# ============ ADMIN VERIFICATION ROUTES ============

@app.route('/api/admin/verification-requests', methods=['GET', 'OPTIONS'])
@jwt_required()
def get_verification_requests():
    if request.method == 'OPTIONS':
        return jsonify({'message': 'OK'}), 200
    
    user_id = get_jwt_identity()
    db = get_db()
    cursor = db.cursor(dictionary=True)
    
    cursor.execute("SELECT is_admin FROM users WHERE id = %s", (user_id,))
    user = cursor.fetchone()
    if not user or not user['is_admin']:
        return jsonify({'error': 'Admin access required'}), 403
    
    cursor.execute("""
        SELECT u.id as user_id, u.full_name, u.username, u.email, u.phone, 
               u.university, u.campus, u.student_id, u.verification_status,
               u.student_id_image, u.school_id_image, u.submitted_at
        FROM users u
        WHERE u.verification_status = 'pending' AND u.is_admin = FALSE
        ORDER BY u.submitted_at ASC
    """)
    
    requests = cursor.fetchall()
    
    cursor.execute("""
        SELECT 
            SUM(CASE WHEN verification_status = 'pending' THEN 1 ELSE 0 END) as pending,
            SUM(CASE WHEN verification_status = 'verified' THEN 1 ELSE 0 END) as approved,
            SUM(CASE WHEN verification_status = 'rejected' THEN 1 ELSE 0 END) as rejected,
            COUNT(*) as total
        FROM users WHERE is_admin = FALSE
    """)
    stats = cursor.fetchone()
    
    cursor.close()
    db.close()
    
    return jsonify({'requests': requests, 'stats': stats})

@app.route('/api/admin/verify-user/<int:user_id>', methods=['POST', 'OPTIONS'])
@jwt_required()
def verify_user(user_id):
    if request.method == 'OPTIONS':
        return jsonify({'message': 'OK'}), 200
    
    admin_id = get_jwt_identity()
    data = request.json
    action = data.get('action')
    reason = data.get('reason')
    
    db = get_db()
    cursor = db.cursor()
    
    cursor.execute("SELECT is_admin FROM users WHERE id = %s", (admin_id,))
    admin = cursor.fetchone()
    if not admin or not admin[0]:
        return jsonify({'error': 'Admin access required'}), 403
    
    try:
        if action == 'approve':
            cursor.execute("""
                UPDATE users 
                SET verification_status = 'verified', is_verified = TRUE
                WHERE id = %s
            """, (user_id,))
            message = "User approved successfully"
        else:
            cursor.execute("""
                UPDATE users 
                SET verification_status = 'rejected', verification_reason = %s
                WHERE id = %s
            """, (reason, user_id))
            message = "User rejected successfully"
        
        db.commit()
        cursor.close()
        db.close()
        
        return jsonify({'message': message}), 200
        
    except Exception as e:
        db.rollback()
        print(f"Error in verify_user: {str(e)}")
        return jsonify({'error': str(e)}), 500

@app.route('/product-detail.html')
def serve_product_detail_root():
    """Serve product detail from root (redirect to user folder)"""
    return send_from_directory('../frontend/user', 'product-detail.html')

@app.route('/user/product-detail.html')
def serve_product_detail_user():
    """Serve product detail from user folder"""
    return send_from_directory('../frontend/user', 'product-detail.html')


# ============ SINGLE PRODUCT ROUTE ============

@app.route('/api/products/<int:product_id>', methods=['GET'])
def get_single_product(product_id):
    """Get a single product by ID"""
    db = get_db()
    if not db:
        return jsonify({'error': 'Database connection failed'}), 500
    
    cursor = db.cursor(dictionary=True)
    
    try:
        cursor.execute("""
            SELECT p.*, u.username, u.full_name, u.rating as seller_rating,
                   u.is_verified as seller_verified, u.profile_photo as seller_photo,
                   u.phone as seller_phone, u.university as seller_university,
                   u.created_at as seller_joined
            FROM products p
            JOIN users u ON p.seller_id = u.id
            WHERE p.id = %s
        """, (product_id,))
        
        product = cursor.fetchone()
        if not product:
            return jsonify({'error': 'Product not found'}), 404
        
        # Convert price to float
        if product['price']:
            product['price'] = float(product['price'])
        if product['seller_rating']:
            product['seller_rating'] = float(product['seller_rating'])
        
        # Get images
        cursor.execute("""
            SELECT image_url, is_primary 
            FROM product_images 
            WHERE product_id = %s
        """, (product_id,))
        product['images'] = cursor.fetchall()
        
        # Get similar products (same category, different product)
        cursor.execute("""
            SELECT id, title, price, 
                   (SELECT image_url FROM product_images WHERE product_id = p.id AND is_primary = TRUE LIMIT 1) as image
            FROM products p
            WHERE category = %s AND id != %s AND product_status = 'active'
            LIMIT 5
        """, (product['category'], product_id))
        similar = cursor.fetchall()
        
        for s in similar:
            if s['price']:
                s['price'] = float(s['price'])
        
        product['similar_products'] = similar
        
        # Increment view count
        cursor.execute("UPDATE products SET views = views + 1 WHERE id = %s", (product_id,))
        db.commit()
        
        cursor.close()
        db.close()
        
        return jsonify(product)
        
    except Exception as e:
        print(f"Error in get_single_product: {str(e)}")
        return jsonify({'error': str(e)}), 500

@app.route('/api/products/<int:product_id>/favorite', methods=['POST', 'OPTIONS'])
@jwt_required()
def toggle_favorite(product_id):
    """Add or remove product from wishlist"""
    if request.method == 'OPTIONS':
        return jsonify({'message': 'OK'}), 200
    
    user_id = get_jwt_identity()
    
    db = get_db()
    if not db:
        return jsonify({'error': 'Database connection failed'}), 500
    
    cursor = db.cursor()
    
    try:
        # Check if already in wishlist
        cursor.execute("SELECT id FROM wishlist WHERE user_id = %s AND product_id = %s", (user_id, product_id))
        exists = cursor.fetchone()
        
        if exists:
            # Remove from wishlist
            cursor.execute("DELETE FROM wishlist WHERE user_id = %s AND product_id = %s", (user_id, product_id))
            cursor.execute("UPDATE products SET favorites = favorites - 1 WHERE id = %s", (product_id,))
            action = 'removed'
            message = 'Product removed from wishlist'
        else:
            # Add to wishlist
            cursor.execute("INSERT INTO wishlist (user_id, product_id) VALUES (%s, %s)", (user_id, product_id))
            cursor.execute("UPDATE products SET favorites = favorites + 1 WHERE id = %s", (product_id,))
            action = 'added'
            message = 'Product added to wishlist'
        
        db.commit()
        cursor.close()
        db.close()
        
        return jsonify({'action': action, 'message': message}), 200
        
    except Exception as e:
        db.rollback()
        print(f"Error in toggle_favorite: {str(e)}")
        return jsonify({'error': str(e)}), 500

# ============ WISHLIST ROUTES ============

@app.route('/api/products/wishlist', methods=['GET', 'OPTIONS'])
@jwt_required()
def get_wishlist():
    """Get user's wishlist"""
    if request.method == 'OPTIONS':
        return jsonify({'message': 'OK'}), 200
    
    user_id = get_jwt_identity()
    
    db = get_db()
    if not db:
        return jsonify({'error': 'Database connection failed'}), 500
    
    cursor = db.cursor(dictionary=True)
    
    try:
        cursor.execute("""
            SELECT p.*, 
                   (SELECT image_url FROM product_images WHERE product_id = p.id AND is_primary = TRUE LIMIT 1) as image,
                   w.created_at as added_date
            FROM wishlist w
            JOIN products p ON w.product_id = p.id
            WHERE w.user_id = %s AND p.product_status = 'active'
            ORDER BY w.created_at DESC
        """, (user_id,))
        
        products = cursor.fetchall()
        
        for product in products:
            if product['price']:
                product['price'] = float(product['price'])
        
        cursor.close()
        db.close()
        
        return jsonify(products), 200
        
    except Exception as e:
        print(f"Error in get_wishlist: {str(e)}")
        return jsonify({'error': str(e)}), 500
    

    # ============ REVIEWS ROUTES ============

@app.route('/api/my-reviews', methods=['GET', 'OPTIONS'])
@jwt_required()
def get_my_reviews():
    """Get reviews written by the current user"""
    if request.method == 'OPTIONS':
        return jsonify({'message': 'OK'}), 200
    
    user_id = get_jwt_identity()
    
    db = get_db()
    if not db:
        return jsonify({'error': 'Database connection failed'}), 500
    
    cursor = db.cursor(dictionary=True)
    
    try:
        cursor.execute("""
            SELECT r.*, p.title as product_title, u.username as seller_name,
                   r.created_at
            FROM reviews r
            JOIN products p ON r.product_id = p.id
            JOIN users u ON r.seller_id = u.id
            WHERE r.reviewer_id = %s
            ORDER BY r.created_at DESC
        """, (user_id,))
        
        reviews = cursor.fetchall()
        
        for review in reviews:
            if review['rating']:
                review['rating'] = int(review['rating'])
        
        cursor.close()
        db.close()
        
        return jsonify(reviews), 200
        
    except Exception as e:
        print(f"Error in get_my_reviews: {str(e)}")
        return jsonify({'error': str(e)}), 500

@app.route('/api/products/<int:product_id>/review', methods=['POST', 'OPTIONS'])
@jwt_required()
def add_review(product_id):
    """Add a review for a product"""
    if request.method == 'OPTIONS':
        return jsonify({'message': 'OK'}), 200
    
    user_id = get_jwt_identity()
    data = request.json
    
    rating = data.get('rating')
    comment = data.get('comment')
    
    if not rating or rating < 1 or rating > 5:
        return jsonify({'error': 'Rating must be between 1 and 5'}), 400
    
    db = get_db()
    if not db:
        return jsonify({'error': 'Database connection failed'}), 500
    
    cursor = db.cursor(dictionary=True)
    
    try:
        # Get product seller
        cursor.execute("SELECT seller_id FROM products WHERE id = %s", (product_id,))
        product = cursor.fetchone()
        
        if not product:
            return jsonify({'error': 'Product not found'}), 404
        
        # Check if user already reviewed
        cursor.execute("""
            SELECT id FROM reviews 
            WHERE product_id = %s AND reviewer_id = %s
        """, (product_id, user_id))
        
        if cursor.fetchone():
            return jsonify({'error': 'You have already reviewed this product'}), 400
        
        # Add review
        cursor.execute("""
            INSERT INTO reviews (product_id, reviewer_id, seller_id, rating, comment)
            VALUES (%s, %s, %s, %s, %s)
        """, (product_id, user_id, product['seller_id'], rating, comment))
        
        # Update seller's average rating
        cursor.execute("""
            UPDATE users u
            SET rating = (
                SELECT AVG(rating) FROM reviews WHERE seller_id = %s
            )
            WHERE id = %s
        """, (product['seller_id'], product['seller_id']))
        
        db.commit()
        cursor.close()
        db.close()
        
        return jsonify({'message': 'Review added successfully'}), 201
        
    except Exception as e:
        db.rollback()
        print(f"Error in add_review: {str(e)}")
        return jsonify({'error': str(e)}), 500

# ============ ADMIN USER MANAGEMENT ROUTES ============

@app.route('/api/admin/users', methods=['GET', 'OPTIONS'])
@jwt_required()
def get_admin_users():
    """Get all users for admin panel"""
    if request.method == 'OPTIONS':
        return jsonify({'message': 'OK'}), 200
    
    admin_id = get_jwt_identity()
    page = request.args.get('page', 1, type=int)
    per_page = 20
    offset = (page - 1) * per_page
    search = request.args.get('search', '')
    status = request.args.get('status', '')
    
    db = get_db()
    if not db:
        return jsonify({'error': 'Database connection failed'}), 500
    
    cursor = db.cursor(dictionary=True)
    
    # Check if admin
    cursor.execute("SELECT is_admin FROM users WHERE id = %s", (admin_id,))
    admin = cursor.fetchone()
    if not admin or not admin['is_admin']:
        return jsonify({'error': 'Admin access required'}), 403
    
    try:
        query = """
            SELECT id, full_name, username, email, phone, university, campus, 
                   is_verified, is_admin, is_banned, verification_status, 
                   created_at, last_login
            FROM users 
            WHERE is_admin = FALSE
        """
        params = []
        
        if search:
            query += " AND (full_name LIKE %s OR username LIKE %s OR email LIKE %s)"
            params.extend([f"%{search}%", f"%{search}%", f"%{search}%"])
        
        if status:
            if status == 'banned':
                query += " AND is_banned = TRUE"
            else:
                query += " AND verification_status = %s"
                params.append(status)
        
        query += " ORDER BY created_at DESC LIMIT %s OFFSET %s"
        params.extend([per_page, offset])
        
        cursor.execute(query, params)
        users = cursor.fetchall()
        
        # Get total count
        count_query = "SELECT COUNT(*) as total FROM users WHERE is_admin = FALSE"
        count_params = []
        
        if search:
            count_query += " AND (full_name LIKE %s OR username LIKE %s OR email LIKE %s)"
            count_params.extend([f"%{search}%", f"%{search}%", f"%{search}%"])
        
        if status and status != 'banned':
            count_query += " AND verification_status = %s"
            count_params.append(status)
        elif status == 'banned':
            count_query += " AND is_banned = TRUE"
        
        cursor.execute(count_query, count_params)
        total = cursor.fetchone()['total']
        
        cursor.close()
        db.close()
        
        return jsonify({
            'users': users,
            'total': total,
            'page': page,
            'per_page': per_page,
            'total_pages': (total + per_page - 1) // per_page
        }), 200
        
    except Exception as e:
        print(f"Error in get_admin_users: {str(e)}")
        return jsonify({'error': str(e)}), 500

@app.route('/api/admin/users/<int:user_id>/ban', methods=['POST', 'OPTIONS'])
@jwt_required()
def admin_ban_user(user_id):
    """Admin ban a user"""
    if request.method == 'OPTIONS':
        return jsonify({'message': 'OK'}), 200
    
    admin_id = get_jwt_identity()
    data = request.json
    reason = data.get('reason', 'No reason provided')
    
    db = get_db()
    if not db:
        return jsonify({'error': 'Database connection failed'}), 500
    
    cursor = db.cursor()
    
    # Check if admin
    cursor.execute("SELECT is_admin FROM users WHERE id = %s", (admin_id,))
    admin = cursor.fetchone()
    if not admin or not admin[0]:
        return jsonify({'error': 'Admin access required'}), 403
    
    try:
        cursor.execute("""
            UPDATE users 
            SET is_banned = TRUE, 
                ban_reason = %s,
                verification_status = 'rejected'
            WHERE id = %s
        """, (reason, user_id))
        db.commit()
        cursor.close()
        db.close()
        
        return jsonify({'message': 'User banned successfully'}), 200
        
    except Exception as e:
        db.rollback()
        print(f"Error in admin_ban_user: {str(e)}")
        return jsonify({'error': str(e)}), 500

@app.route('/api/admin/users/<int:user_id>/unban', methods=['POST', 'OPTIONS'])
@jwt_required()
def admin_unban_user(user_id):
    """Admin unban a user"""
    if request.method == 'OPTIONS':
        return jsonify({'message': 'OK'}), 200
    
    admin_id = get_jwt_identity()
    
    db = get_db()
    if not db:
        return jsonify({'error': 'Database connection failed'}), 500
    
    cursor = db.cursor()
    
    # Check if admin
    cursor.execute("SELECT is_admin FROM users WHERE id = %s", (admin_id,))
    admin = cursor.fetchone()
    if not admin or not admin[0]:
        return jsonify({'error': 'Admin access required'}), 403
    
    try:
        cursor.execute("""
            UPDATE users 
            SET is_banned = FALSE, 
                ban_reason = NULL
            WHERE id = %s
        """, (user_id,))
        db.commit()
        cursor.close()
        db.close()
        
        return jsonify({'message': 'User unbanned successfully'}), 200
        
    except Exception as e:
        db.rollback()
        print(f"Error in admin_unban_user: {str(e)}")
        return jsonify({'error': str(e)}), 500


# ============ ADMIN ORDER MANAGEMENT ROUTES ============

@app.route('/api/admin/orders', methods=['GET', 'OPTIONS'])
@jwt_required()
def get_admin_orders():
    """Get all orders for admin panel"""
    if request.method == 'OPTIONS':
        return jsonify({'message': 'OK'}), 200
    
    admin_id = get_jwt_identity()
    
    db = get_db()
    if not db:
        return jsonify({'error': 'Database connection failed'}), 500
    
    cursor = db.cursor(dictionary=True)
    
    # Check if admin
    cursor.execute("SELECT is_admin FROM users WHERE id = %s", (admin_id,))
    admin = cursor.fetchone()
    if not admin or not admin['is_admin']:
        return jsonify({'error': 'Admin access required'}), 403
    
    try:
        cursor.execute("""
            SELECT o.*, 
                   p.title as product_title,
                   p.price as product_price,
                   buyer.username as buyer_name,
                   buyer.email as buyer_email,
                   buyer.phone as buyer_phone,
                   seller.username as seller_name,
                   seller.email as seller_email
            FROM orders o
            JOIN products p ON o.product_id = p.id
            JOIN users buyer ON o.buyer_id = buyer.id
            JOIN users seller ON o.seller_id = seller.id
            ORDER BY o.created_at DESC
        """)
        
        orders = cursor.fetchall()
        
        for order in orders:
            if order['amount']:
                order['amount'] = float(order['amount'])
            if order['product_price']:
                order['product_price'] = float(order['product_price'])
        
        # Get statistics
        cursor.execute("""
            SELECT 
                COUNT(*) as total,
                SUM(CASE WHEN order_status = 'pending' THEN 1 ELSE 0 END) as pending,
                SUM(CASE WHEN order_status = 'paid' THEN 1 ELSE 0 END) as paid,
                SUM(CASE WHEN order_status = 'shipped' THEN 1 ELSE 0 END) as shipped,
                SUM(CASE WHEN order_status = 'delivered' THEN 1 ELSE 0 END) as delivered,
                SUM(CASE WHEN order_status = 'cancelled' THEN 1 ELSE 0 END) as cancelled,
                COALESCE(SUM(CASE WHEN order_status = 'delivered' THEN amount ELSE 0 END), 0) as revenue
            FROM orders
        """)
        stats = cursor.fetchone()
        
        cursor.close()
        db.close()
        
        return jsonify({
            'orders': orders,
            'stats': stats
        }), 200
        
    except Exception as e:
        print(f"Error in get_admin_orders: {str(e)}")
        return jsonify({'error': str(e)}), 500

@app.route('/api/admin/orders/<int:order_id>/status', methods=['PUT', 'OPTIONS'])
@jwt_required()
def admin_update_order_status(order_id):
    """Admin update order status"""
    if request.method == 'OPTIONS':
        return jsonify({'message': 'OK'}), 200
    
    admin_id = get_jwt_identity()
    data = request.json
    new_status = data.get('status')
    
    if not new_status:
        return jsonify({'error': 'Status is required'}), 400
    
    valid_statuses = ['pending', 'paid', 'shipped', 'delivered', 'cancelled']
    if new_status not in valid_statuses:
        return jsonify({'error': 'Invalid status'}), 400
    
    db = get_db()
    if not db:
        return jsonify({'error': 'Database connection failed'}), 500
    
    cursor = db.cursor()
    
    # Check if admin
    cursor.execute("SELECT is_admin FROM users WHERE id = %s", (admin_id,))
    admin = cursor.fetchone()
    if not admin or not admin[0]:
        return jsonify({'error': 'Admin access required'}), 403
    
    try:
        cursor.execute("""
            UPDATE orders 
            SET order_status = %s, updated_at = NOW()
            WHERE id = %s
        """, (new_status, order_id))
        db.commit()
        
        cursor.close()
        db.close()
        
        return jsonify({'message': f'Order status updated to {new_status}'}), 200
        
    except Exception as e:
        db.rollback()
        print(f"Error in admin_update_order_status: {str(e)}")
        return jsonify({'error': str(e)}), 500


# ============ ADMIN CATEGORY MANAGEMENT ROUTES ============

@app.route('/api/admin/categories', methods=['GET', 'OPTIONS'])
@jwt_required()
def get_admin_categories():
    """Get all categories for admin panel"""
    if request.method == 'OPTIONS':
        return jsonify({'message': 'OK'}), 200
    
    admin_id = get_jwt_identity()
    
    db = get_db()
    if not db:
        return jsonify({'error': 'Database connection failed'}), 500
    
    cursor = db.cursor(dictionary=True)
    
    # Check if admin
    cursor.execute("SELECT is_admin FROM users WHERE id = %s", (admin_id,))
    admin = cursor.fetchone()
    if not admin or not admin['is_admin']:
        return jsonify({'error': 'Admin access required'}), 403
    
    try:
        # Get main categories (parent_id IS NULL)
        cursor.execute("""
            SELECT * FROM categories WHERE parent_id IS NULL ORDER BY name
        """)
        categories = cursor.fetchall()
        
        # Get subcategories for each main category
        for category in categories:
            cursor.execute("""
                SELECT * FROM categories WHERE parent_id = %s ORDER BY name
            """, (category['id'],))
            category['subcategories'] = cursor.fetchall()
        
        cursor.close()
        db.close()
        
        return jsonify(categories), 200
        
    except Exception as e:
        print(f"Error in get_admin_categories: {str(e)}")
        return jsonify({'error': str(e)}), 500

@app.route('/api/admin/categories', methods=['POST', 'OPTIONS'])
@jwt_required()
def admin_add_category():
    """Add a new category"""
    if request.method == 'OPTIONS':
        return jsonify({'message': 'OK'}), 200
    
    admin_id = get_jwt_identity()
    data = request.json
    name = data.get('name')
    icon = data.get('icon', 'fa-tag')
    
    if not name:
        return jsonify({'error': 'Category name is required'}), 400
    
    db = get_db()
    if not db:
        return jsonify({'error': 'Database connection failed'}), 500
    
    cursor = db.cursor()
    
    # Check if admin
    cursor.execute("SELECT is_admin FROM users WHERE id = %s", (admin_id,))
    admin = cursor.fetchone()
    if not admin or not admin[0]:
        return jsonify({'error': 'Admin access required'}), 403
    
    try:
        cursor.execute("""
            INSERT INTO categories (name, icon) VALUES (%s, %s)
        """, (name, icon))
        db.commit()
        category_id = cursor.lastrowid
        
        cursor.close()
        db.close()
        
        return jsonify({
            'message': 'Category added successfully',
            'category_id': category_id
        }), 201
        
    except Exception as e:
        db.rollback()
        print(f"Error in admin_add_category: {str(e)}")
        return jsonify({'error': str(e)}), 500

@app.route('/api/admin/categories/<int:category_id>', methods=['PUT', 'OPTIONS'])
@jwt_required()
def admin_update_category(category_id):
    """Update a category"""
    if request.method == 'OPTIONS':
        return jsonify({'message': 'OK'}), 200
    
    admin_id = get_jwt_identity()
    data = request.json
    name = data.get('name')
    icon = data.get('icon')
    
    if not name:
        return jsonify({'error': 'Category name is required'}), 400
    
    db = get_db()
    if not db:
        return jsonify({'error': 'Database connection failed'}), 500
    
    cursor = db.cursor()
    
    # Check if admin
    cursor.execute("SELECT is_admin FROM users WHERE id = %s", (admin_id,))
    admin = cursor.fetchone()
    if not admin or not admin[0]:
        return jsonify({'error': 'Admin access required'}), 403
    
    try:
        if icon:
            cursor.execute("""
                UPDATE categories SET name = %s, icon = %s WHERE id = %s
            """, (name, icon, category_id))
        else:
            cursor.execute("""
                UPDATE categories SET name = %s WHERE id = %s
            """, (name, category_id))
        
        db.commit()
        cursor.close()
        db.close()
        
        return jsonify({'message': 'Category updated successfully'}), 200
        
    except Exception as e:
        db.rollback()
        print(f"Error in admin_update_category: {str(e)}")
        return jsonify({'error': str(e)}), 500

@app.route('/api/admin/categories/<int:category_id>', methods=['DELETE', 'OPTIONS'])
@jwt_required()
def admin_delete_category(category_id):
    """Delete a category and its subcategories"""
    if request.method == 'OPTIONS':
        return jsonify({'message': 'OK'}), 200
    
    admin_id = get_jwt_identity()
    
    db = get_db()
    if not db:
        return jsonify({'error': 'Database connection failed'}), 500
    
    cursor = db.cursor()
    
    # Check if admin
    cursor.execute("SELECT is_admin FROM users WHERE id = %s", (admin_id,))
    admin = cursor.fetchone()
    if not admin or not admin[0]:
        return jsonify({'error': 'Admin access required'}), 403
    
    try:
        # First delete subcategories
        cursor.execute("DELETE FROM categories WHERE parent_id = %s", (category_id,))
        # Then delete the main category
        cursor.execute("DELETE FROM categories WHERE id = %s", (category_id,))
        db.commit()
        
        cursor.close()
        db.close()
        
        return jsonify({'message': 'Category deleted successfully'}), 200
        
    except Exception as e:
        db.rollback()
        print(f"Error in admin_delete_category: {str(e)}")
        return jsonify({'error': str(e)}), 500

@app.route('/api/admin/subcategories', methods=['POST', 'OPTIONS'])
@jwt_required()
def admin_add_subcategory():
    """Add a subcategory to a parent category"""
    if request.method == 'OPTIONS':
        return jsonify({'message': 'OK'}), 200
    
    admin_id = get_jwt_identity()
    data = request.json
    parent_id = data.get('parent_id')
    name = data.get('name')
    icon = data.get('icon', 'fa-circle')
    
    if not parent_id or not name:
        return jsonify({'error': 'Parent category and subcategory name are required'}), 400
    
    db = get_db()
    if not db:
        return jsonify({'error': 'Database connection failed'}), 500
    
    cursor = db.cursor()
    
    # Check if admin
    cursor.execute("SELECT is_admin FROM users WHERE id = %s", (admin_id,))
    admin = cursor.fetchone()
    if not admin or not admin[0]:
        return jsonify({'error': 'Admin access required'}), 403
    
    try:
        cursor.execute("""
            INSERT INTO categories (name, icon, parent_id) VALUES (%s, %s, %s)
        """, (name, icon, parent_id))
        db.commit()
        subcategory_id = cursor.lastrowid
        
        cursor.close()
        db.close()
        
        return jsonify({
            'message': 'Subcategory added successfully',
            'subcategory_id': subcategory_id
        }), 201
        
    except Exception as e:
        db.rollback()
        print(f"Error in admin_add_subcategory: {str(e)}")
        return jsonify({'error': str(e)}), 500

@app.route('/api/admin/subcategories/<int:subcategory_id>', methods=['DELETE', 'OPTIONS'])
@jwt_required()
def admin_delete_subcategory(subcategory_id):
    """Delete a subcategory"""
    if request.method == 'OPTIONS':
        return jsonify({'message': 'OK'}), 200
    
    admin_id = get_jwt_identity()
    
    db = get_db()
    if not db:
        return jsonify({'error': 'Database connection failed'}), 500
    
    cursor = db.cursor()
    
    # Check if admin
    cursor.execute("SELECT is_admin FROM users WHERE id = %s", (admin_id,))
    admin = cursor.fetchone()
    if not admin or not admin[0]:
        return jsonify({'error': 'Admin access required'}), 403
    
    try:
        cursor.execute("DELETE FROM categories WHERE id = %s", (subcategory_id,))
        db.commit()
        
        cursor.close()
        db.close()
        
        return jsonify({'message': 'Subcategory deleted successfully'}), 200
        
    except Exception as e:
        db.rollback()
        print(f"Error in admin_delete_subcategory: {str(e)}")
        return jsonify({'error': str(e)}), 500

@app.route('/api/admin/analytics', methods=['GET', 'OPTIONS'])
@jwt_required()
def get_admin_analytics():
    """Get analytics data for admin dashboard"""
    if request.method == 'OPTIONS':
        return jsonify({'message': 'OK'}), 200
    
    admin_id = get_jwt_identity()
    period = request.args.get('period', 'month')
    
    db = get_db()
    if not db:
        return jsonify({'error': 'Database connection failed'}), 500
    
    cursor = db.cursor(dictionary=True)
    
    # Check if admin
    cursor.execute("SELECT is_admin FROM users WHERE id = %s", (admin_id,))
    admin = cursor.fetchone()
    if not admin or not admin['is_admin']:
        return jsonify({'error': 'Admin access required'}), 403
    
    try:
        # Date filter based on period
        if period == 'week':
            date_filter = "DATE(created_at) >= DATE_SUB(CURDATE(), INTERVAL 7 DAY)"
        elif period == 'year':
            date_filter = "YEAR(created_at) = YEAR(CURDATE())"
        else:  # month
            date_filter = "DATE(created_at) >= DATE_SUB(CURDATE(), INTERVAL 30 DAY)"
        
        # New users
        cursor.execute(f"SELECT COUNT(*) as count FROM users WHERE {date_filter}")
        new_users = cursor.fetchone()['count']
        
        # New products
        cursor.execute(f"SELECT COUNT(*) as count FROM products WHERE {date_filter}")
        new_products = cursor.fetchone()['count']
        
        # Orders and revenue
        cursor.execute(f"""
            SELECT COUNT(*) as count, COALESCE(SUM(amount), 0) as total 
            FROM orders 
            WHERE order_status = 'delivered' AND {date_filter}
        """)
        order_data = cursor.fetchone()
        
        # Top categories
        cursor.execute("""
            SELECT category, COUNT(*) as count 
            FROM products 
            WHERE product_status = 'active'
            GROUP BY category 
            ORDER BY count DESC 
            LIMIT 5
        """)
        top_categories = cursor.fetchall()
        
        # Top universities
        cursor.execute("""
            SELECT university as name, COUNT(*) as count 
            FROM products 
            WHERE product_status = 'active'
            GROUP BY university 
            ORDER BY count DESC 
            LIMIT 5
        """)
        top_universities = cursor.fetchall()
        
        # Daily data for charts (last 30 days)
        cursor.execute("""
            SELECT DATE(created_at) as date, COUNT(*) as orders, SUM(amount) as revenue
            FROM orders 
            WHERE order_status = 'delivered' 
            GROUP BY DATE(created_at)
            ORDER BY date ASC
            LIMIT 30
        """)
        daily_data = cursor.fetchall()
        
        cursor.close()
        db.close()
        
        return jsonify({
            'new_users': new_users,
            'new_products': new_products,
            'orders': order_data['count'],
            'revenue': float(order_data['total']),
            'top_categories': top_categories,
            'top_universities': top_universities,
            'daily_labels': [d['date'].strftime('%Y-%m-%d') for d in daily_data],
            'daily_orders': [d['orders'] for d in daily_data],
            'daily_revenue': [float(d['revenue']) for d in daily_data]
        }), 200
        
    except Exception as e:
        print(f"Error in get_admin_analytics: {str(e)}")
        return jsonify({'error': str(e)}), 500

if __name__ == '__main__':
    print("=" * 50)
    print("CampusMarket Server Starting...")
    print(f"Upload folder: {UPLOAD_FOLDER}")
    print(f"Database: {DB_CONFIG['database']}")
    print("Server running at: http://localhost:5000")
    print("=" * 50)
    app.run(debug=True, port=5000, host='0.0.0.0')