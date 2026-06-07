from flask import request, jsonify
from flask_jwt_extended import create_access_token, jwt_required, get_jwt_identity
from werkzeug.security import generate_password_hash, check_password_hash
from app import get_db
import re

def validate_email(email):
    pattern = r'^[\w\.-]+@[\w\.-]+\.\w+$'
    return re.match(pattern, email)

def validate_phone(phone):
    pattern = r'^\+?254[0-9]{9}$|^0[0-9]{9}$'
    return re.match(pattern, phone)

# Register endpoint
@app.route('/api/auth/register', methods=['POST'])
def register():
    data = request.json
    db = get_db()
    cursor = db.cursor(dictionary=True)
    
    # Validation
    required_fields = ['full_name', 'username', 'email', 'phone', 'password', 'university', 'campus']
    for field in required_fields:
        if field not in data:
            return jsonify({'error': f'Missing field: {field}'}), 400
    
    if not validate_email(data['email']):
        return jsonify({'error': 'Invalid email format'}), 400
    
    if not validate_phone(data['phone']):
        return jsonify({'error': 'Invalid phone number. Use format: 0712345678 or +254712345678'}), 400
    
    # Check if user exists
    cursor.execute("SELECT id FROM users WHERE email = %s OR username = %s", 
                   (data['email'], data['username']))
    if cursor.fetchone():
        return jsonify({'error': 'User already exists'}), 409
    
    # Create user
    password_hash = generate_password_hash(data['password'])
    query = """
        INSERT INTO users (full_name, username, email, phone, password_hash, 
                          university, campus, student_id, profile_photo)
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
    """
    cursor.execute(query, (
        data['full_name'], data['username'], data['email'], data['phone'],
        password_hash, data['university'], data['campus'],
        data.get('student_id'), data.get('profile_photo')
    ))
    db.commit()
    
    user_id = cursor.lastrowid
    access_token = create_access_token(identity=user_id)
    
    return jsonify({
        'message': 'Registration successful',
        'access_token': access_token,
        'user': {
            'id': user_id,
            'username': data['username'],
            'email': data['email'],
            'university': data['university']
        }
    }), 201

# Login endpoint
@app.route('/api/auth/login', methods=['POST'])
def login():
    data = request.json
    db = get_db()
    cursor = db.cursor(dictionary=True)
    
    email = data.get('email')
    password = data.get('password')
    
    if not email or not password:
        return jsonify({'error': 'Email and password required'}), 400
    
    cursor.execute("SELECT * FROM users WHERE email = %s", (email,))
    user = cursor.fetchone()
    
    if not user or not check_password_hash(user['password_hash'], password):
        return jsonify({'error': 'Invalid credentials'}), 401
    
    if user['is_banned']:
        return jsonify({'error': 'Account is banned'}), 403
    
    # Update last login
    cursor.execute("UPDATE users SET last_login = NOW() WHERE id = %s", (user['id'],))
    db.commit()
    
    access_token = create_access_token(identity=user['id'])
    
    return jsonify({
        'access_token': access_token,
        'user': {
            'id': user['id'],
            'username': user['username'],
            'email': user['email'],
            'full_name': user['full_name'],
            'university': user['university'],
            'is_verified': user['is_verified'],
            'is_admin': user['is_admin'],
            'rating': float(user['rating']) if user['rating'] else 0
        }
    })

# Verify student ID
@app.route('/api/auth/verify-student', methods=['POST'])
@jwt_required()
def verify_student():
    user_id = get_jwt_identity()
    data = request.json
    
    if 'student_id_image' not in data:
        return jsonify({'error': 'Student ID image required'}), 400
    
    db = get_db()
    cursor = db.cursor()
    
    cursor.execute("UPDATE users SET student_id = %s WHERE id = %s",
                   (data['student_id_image'], user_id))
    db.commit()
    
    # Notify admin
    from routes.admin import notify_admin_verification
    notify_admin_verification(user_id)
    
    return jsonify({'message': 'Verification request submitted'})

# Change password
@app.route('/api/auth/change-password', methods=['POST'])
@jwt_required()
def change_password():
    user_id = get_jwt_identity()
    data = request.json
    
    old_password = data.get('old_password')
    new_password = data.get('new_password')
    
    if not old_password or not new_password:
        return jsonify({'error': 'Old and new password required'}), 400
    
    db = get_db()
    cursor = db.cursor(dictionary=True)
    
    cursor.execute("SELECT password_hash FROM users WHERE id = %s", (user_id,))
    user = cursor.fetchone()
    
    if not check_password_hash(user['password_hash'], old_password):
        return jsonify({'error': 'Invalid old password'}), 401
    
    new_hash = generate_password_hash(new_password)
    cursor.execute("UPDATE users SET password_hash = %s WHERE id = %s", (new_hash, user_id))
    db.commit()
    
    return jsonify({'message': 'Password changed successfully'})