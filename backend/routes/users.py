from flask import Blueprint, request, jsonify
from flask_jwt_extended import jwt_required, get_jwt_identity
from app import get_db
from werkzeug.security import generate_password_hash, check_password_hash

bp = Blueprint('users', __name__, url_prefix='/api/users')

@bp.route('/profile', methods=['GET'])
@jwt_required()
def get_profile():
    """Get current user profile"""
    user_id = get_jwt_identity()
    
    db = get_db()
    if not db:
        return jsonify({'error': 'Database connection failed'}), 500
    
    cursor = db.cursor(dictionary=True)
    
    try:
        cursor.execute("""
            SELECT id, full_name, username, email, phone, university, campus, 
                   student_id, profile_photo, is_verified, is_admin, rating, 
                   total_sales, created_at, last_login
            FROM users 
            WHERE id = %s
        """, (user_id,))
        
        user = cursor.fetchone()
        if not user:
            return jsonify({'error': 'User not found'}), 404
        
        # Get user's products count
        cursor.execute("SELECT COUNT(*) as count FROM products WHERE seller_id = %s", (user_id,))
        user['products_count'] = cursor.fetchone()['count']
        
        # Get user's sales count
        cursor.execute("SELECT COUNT(*) as count FROM orders WHERE seller_id = %s AND order_status = 'delivered'", (user_id,))
        user['sales_count'] = cursor.fetchone()['count']
        
        # Get user's reviews
        cursor.execute("SELECT AVG(rating) as avg_rating FROM reviews WHERE seller_id = %s", (user_id,))
        result = cursor.fetchone()
        user['rating'] = float(result['avg_rating']) if result['avg_rating'] else 0
        
        return jsonify(user)
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500
    finally:
        cursor.close()
        db.close()

@bp.route('/profile', methods=['PUT'])
@jwt_required()
def update_profile():
    """Update user profile"""
    user_id = get_jwt_identity()
    data = request.json
    
    db = get_db()
    if not db:
        return jsonify({'error': 'Database connection failed'}), 500
    
    cursor = db.cursor()
    
    try:
        updates = []
        params = []
        updatable_fields = ['full_name', 'phone', 'campus', 'profile_photo']
        
        for field in updatable_fields:
            if field in data:
                updates.append(f"{field} = %s")
                params.append(data[field])
        
        if updates:
            params.append(user_id)
            cursor.execute(f"UPDATE users SET {', '.join(updates)} WHERE id = %s", params)
            db.commit()
        
        return jsonify({'message': 'Profile updated successfully'})
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500
    finally:
        cursor.close()
        db.close()

@bp.route('/profile/change-password', methods=['POST'])
@jwt_required()
def change_password():
    """Change user password"""
    user_id = get_jwt_identity()
    data = request.json
    
    old_password = data.get('old_password')
    new_password = data.get('new_password')
    
    if not old_password or not new_password:
        return jsonify({'error': 'Old and new password required'}), 400
    
    if len(new_password) < 6:
        return jsonify({'error': 'Password must be at least 6 characters'}), 400
    
    db = get_db()
    if not db:
        return jsonify({'error': 'Database connection failed'}), 500
    
    cursor = db.cursor(dictionary=True)
    
    try:
        cursor.execute("SELECT password_hash FROM users WHERE id = %s", (user_id,))
        user = cursor.fetchone()
        
        if not check_password_hash(user['password_hash'], old_password):
            return jsonify({'error': 'Invalid old password'}), 401
        
        new_hash = generate_password_hash(new_password)
        cursor.execute("UPDATE users SET password_hash = %s WHERE id = %s", (new_hash, user_id))
        db.commit()
        
        return jsonify({'message': 'Password changed successfully'})
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500
    finally:
        cursor.close()
        db.close()

@bp.route('/<int:user_id>', methods=['GET'])
def get_user(user_id):
    """Get public user profile"""
    db = get_db()
    if not db:
        return jsonify({'error': 'Database connection failed'}), 500
    
    cursor = db.cursor(dictionary=True)
    
    try:
        cursor.execute("""
            SELECT id, username, full_name, profile_photo, university, 
                   is_verified, rating, total_sales, created_at
            FROM users 
            WHERE id = %s
        """, (user_id,))
        
        user = cursor.fetchone()
        if not user:
            return jsonify({'error': 'User not found'}), 404
        
        # Get user's active products
        cursor.execute("""
            SELECT id, title, price, 
                   (SELECT image_url FROM product_images WHERE product_id = p.id AND is_primary = TRUE LIMIT 1) as image
            FROM products p
            WHERE seller_id = %s AND product_status = 'active'
            LIMIT 10
        """, (user_id,))
        user['products'] = cursor.fetchall()
        
        # Get user's reviews
        cursor.execute("""
            SELECT r.*, u.username, u.profile_photo
            FROM reviews r
            JOIN users u ON r.reviewer_id = u.id
            WHERE r.seller_id = %s
            ORDER BY r.created_at DESC
            LIMIT 10
        """, (user_id,))
        user['reviews'] = cursor.fetchall()
        
        return jsonify(user)
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500
    finally:
        cursor.close()
        db.close()

@bp.route('/verify-student', methods=['POST'])
@jwt_required()
def verify_student():
    """Submit student ID for verification"""
    user_id = get_jwt_identity()
    data = request.json
    
    if 'student_id_image' not in data:
        return jsonify({'error': 'Student ID image required'}), 400
    
    db = get_db()
    if not db:
        return jsonify({'error': 'Database connection failed'}), 500
    
    cursor = db.cursor()
    
    try:
        cursor.execute("UPDATE users SET student_id = %s WHERE id = %s",
                       (data['student_id_image'], user_id))
        db.commit()
        
        # Notify admin
        cursor.execute("""
            INSERT INTO notifications (user_id, title, message, notification_type)
            VALUES (%s, %s, %s, %s)
        """, (1, 'New Verification Request', f'User {user_id} has submitted verification request', 'verification'))
        db.commit()
        
        return jsonify({'message': 'Verification request submitted successfully'})
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500
    finally:
        cursor.close()
        db.close()

@bp.route('/notifications', methods=['GET'])
@jwt_required()
def get_notifications():
    """Get user notifications"""
    user_id = get_jwt_identity()
    
    db = get_db()
    if not db:
        return jsonify({'error': 'Database connection failed'}), 500
    
    cursor = db.cursor(dictionary=True)
    
    try:
        cursor.execute("""
            SELECT * FROM notifications
            WHERE user_id = %s
            ORDER BY created_at DESC
            LIMIT 50
        """, (user_id,))
        
        notifications = cursor.fetchall()
        return jsonify(notifications)
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500
    finally:
        cursor.close()
        db.close()

@bp.route('/notifications/<int:notif_id>/read', methods=['POST'])
@jwt_required()
def mark_notification_read(notif_id):
    """Mark notification as read"""
    user_id = get_jwt_identity()
    
    db = get_db()
    if not db:
        return jsonify({'error': 'Database connection failed'}), 500
    
    cursor = db.cursor()
    
    try:
        cursor.execute("""
            UPDATE notifications 
            SET is_read = TRUE 
            WHERE id = %s AND user_id = %s
        """, (notif_id, user_id))
        db.commit()
        
        return jsonify({'message': 'Notification marked as read'})
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500
    finally:
        cursor.close()
        db.close()

@bp.route('/universities', methods=['GET'])
def get_universities():
    """Get list of all universities"""
    db = get_db()
    if not db:
        return jsonify({'error': 'Database connection failed'}), 500
    
    cursor = db.cursor(dictionary=True)
    
    try:
        cursor.execute("SELECT DISTINCT university FROM users ORDER BY university")
        universities = cursor.fetchall()
        
        # Add product count for each university
        for uni in universities:
            cursor.execute("SELECT COUNT(*) as count FROM products WHERE university = %s AND product_status = 'active'", (uni['university'],))
            uni['product_count'] = cursor.fetchone()['count']
        
        return jsonify(universities)
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500
    finally:
        cursor.close()
        db.close()