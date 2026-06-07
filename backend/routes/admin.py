from flask import Blueprint, request, jsonify
from flask_jwt_extended import jwt_required, get_jwt_identity
from app import get_db
from functools import wraps

bp = Blueprint('admin', __name__, url_prefix='/api/admin')

def admin_required(f):
    """Decorator to check if user is admin"""
    @wraps(f)
    def decorated_function(*args, **kwargs):
        user_id = get_jwt_identity()
        db = get_db()
        if not db:
            return jsonify({'error': 'Database connection failed'}), 500
        
        cursor = db.cursor(dictionary=True)
        cursor.execute("SELECT is_admin FROM users WHERE id = %s", (user_id,))
        user = cursor.fetchone()
        cursor.close()
        db.close()
        
        if not user or not user['is_admin']:
            return jsonify({'error': 'Admin access required'}), 403
        
        return f(*args, **kwargs)
    return decorated_function

@bp.route('/dashboard/stats', methods=['GET'])
@jwt_required()
@admin_required
def get_admin_stats():
    """Get admin dashboard statistics"""
    db = get_db()
    if not db:
        return jsonify({'error': 'Database connection failed'}), 500
    
    cursor = db.cursor(dictionary=True)
    
    try:
        # User statistics
        cursor.execute("SELECT COUNT(*) as total FROM users")
        total_users = cursor.fetchone()['total']
        
        cursor.execute("SELECT COUNT(*) as total FROM users WHERE is_verified = TRUE")
        verified_users = cursor.fetchone()['total']
        
        cursor.execute("SELECT COUNT(*) as total FROM users WHERE is_banned = TRUE")
        banned_users = cursor.fetchone()['total']
        
        # Product statistics
        cursor.execute("SELECT COUNT(*) as total FROM products")
        total_products = cursor.fetchone()['total']
        
        cursor.execute("SELECT COUNT(*) as total FROM products WHERE product_status = 'active'")
        active_products = cursor.fetchone()['total']
        
        cursor.execute("SELECT COUNT(*) as total FROM products WHERE product_status = 'pending'")
        pending_products = cursor.fetchone()['total']
        
        cursor.execute("SELECT COUNT(*) as total FROM products WHERE product_status = 'sold'")
        sold_products = cursor.fetchone()['total']
        
        # Order statistics
        cursor.execute("SELECT COUNT(*) as total FROM orders")
        total_orders = cursor.fetchone()['total']
        
        cursor.execute("SELECT COALESCE(SUM(amount), 0) as revenue FROM orders WHERE order_status = 'delivered'")
        revenue = cursor.fetchone()['revenue']
        
        cursor.execute("SELECT COUNT(*) as total FROM orders WHERE order_status = 'pending'")
        pending_orders = cursor.fetchone()['total']
        
        # Report statistics
        cursor.execute("SELECT COUNT(*) as total FROM reports WHERE report_status = 'pending'")
        pending_reports = cursor.fetchone()['total']
        
        # Top universities
        cursor.execute("""
            SELECT university, COUNT(*) as product_count 
            FROM products 
            WHERE product_status = 'active'
            GROUP BY university 
            ORDER BY product_count DESC 
            LIMIT 5
        """)
        top_universities = cursor.fetchall()
        
        # Recent activity
        cursor.execute("""
            SELECT 'user' as type, id, username as name, created_at 
            FROM users 
            ORDER BY created_at DESC 
            LIMIT 5
        """)
        recent_users = cursor.fetchall()
        
        cursor.execute("""
            SELECT 'product' as type, id, title as name, created_at 
            FROM products 
            ORDER BY created_at DESC 
            LIMIT 5
        """)
        recent_products = cursor.fetchall()
        
        return jsonify({
            'users': {
                'total': total_users,
                'verified': verified_users,
                'banned': banned_users
            },
            'products': {
                'total': total_products,
                'active': active_products,
                'pending': pending_products,
                'sold': sold_products
            },
            'orders': {
                'total': total_orders,
                'revenue': float(revenue),
                'pending': pending_orders
            },
            'pending_reports': pending_reports,
            'top_universities': top_universities,
            'recent_activity': recent_users + recent_products
        })
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500
    finally:
        cursor.close()
        db.close()

@bp.route('/users', methods=['GET'])
@jwt_required()
@admin_required
def get_all_users():
    """Get all users with pagination"""
    page = request.args.get('page', 1, type=int)
    per_page = 20
    offset = (page - 1) * per_page
    
    search = request.args.get('search', '')
    
    db = get_db()
    if not db:
        return jsonify({'error': 'Database connection failed'}), 500
    
    cursor = db.cursor(dictionary=True)
    
    try:
        query = """
            SELECT id, full_name, username, email, phone, university, campus,
                   is_verified, is_admin, is_banned, rating, total_sales, created_at
            FROM users
            WHERE full_name LIKE %s OR username LIKE %s OR email LIKE %s
            ORDER BY created_at DESC
            LIMIT %s OFFSET %s
        """
        search_pattern = f"%{search}%"
        cursor.execute(query, (search_pattern, search_pattern, search_pattern, per_page, offset))
        users = cursor.fetchall()
        
        # Get total count
        cursor.execute("""
            SELECT COUNT(*) as total FROM users
            WHERE full_name LIKE %s OR username LIKE %s OR email LIKE %s
        """, (search_pattern, search_pattern, search_pattern))
        total = cursor.fetchone()['total']
        
        return jsonify({
            'users': users,
            'total': total,
            'page': page,
            'per_page': per_page,
            'total_pages': (total + per_page - 1) // per_page
        })
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500
    finally:
        cursor.close()
        db.close()

@bp.route('/users/<int:user_id>/verify', methods=['POST'])
@jwt_required()
@admin_required
def verify_user(user_id):
    """Verify a user"""
    db = get_db()
    if not db:
        return jsonify({'error': 'Database connection failed'}), 500
    
    cursor = db.cursor()
    
    try:
        cursor.execute("UPDATE users SET is_verified = TRUE WHERE id = %s", (user_id,))
        db.commit()
        
        # Notify user
        cursor.execute("""
            INSERT INTO notifications (user_id, title, message, notification_type)
            VALUES (%s, %s, %s, %s)
        """, (user_id, 'Account Verified', 'Your student account has been verified!', 'verification'))
        db.commit()
        
        return jsonify({'message': 'User verified successfully'})
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500
    finally:
        cursor.close()
        db.close()

@bp.route('/users/<int:user_id>/ban', methods=['POST'])
@jwt_required()
@admin_required
def ban_user(user_id):
    """Ban a user"""
    data = request.json
    reason = data.get('reason', 'No reason provided')
    
    db = get_db()
    if not db:
        return jsonify({'error': 'Database connection failed'}), 500
    
    cursor = db.cursor()
    
    try:
        cursor.execute("UPDATE users SET is_banned = TRUE WHERE id = %s", (user_id,))
        db.commit()
        
        # Notify user
        cursor.execute("""
            INSERT INTO notifications (user_id, title, message, notification_type)
            VALUES (%s, %s, %s, %s)
        """, (user_id, 'Account Banned', f'Your account has been banned. Reason: {reason}', 'ban'))
        db.commit()
        
        return jsonify({'message': 'User banned successfully'})
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500
    finally:
        cursor.close()
        db.close()

@bp.route('/users/<int:user_id>/unban', methods=['POST'])
@jwt_required()
@admin_required
def unban_user(user_id):
    """Unban a user"""
    db = get_db()
    if not db:
        return jsonify({'error': 'Database connection failed'}), 500
    
    cursor = db.cursor()
    
    try:
        cursor.execute("UPDATE users SET is_banned = FALSE WHERE id = %s", (user_id,))
        db.commit()
        
        # Notify user
        cursor.execute("""
            INSERT INTO notifications (user_id, title, message, notification_type)
            VALUES (%s, %s, %s, %s)
        """, (user_id, 'Account Unbanned', 'Your account has been unbanned', 'ban'))
        db.commit()
        
        return jsonify({'message': 'User unbanned successfully'})
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500
    finally:
        cursor.close()
        db.close()

@bp.route('/products/pending', methods=['GET'])
@jwt_required()
@admin_required
def get_pending_products():
    """Get all pending products for approval"""
    page = request.args.get('page', 1, type=int)
    per_page = 20
    offset = (page - 1) * per_page
    
    db = get_db()
    if not db:
        return jsonify({'error': 'Database connection failed'}), 500
    
    cursor = db.cursor(dictionary=True)
    
    try:
        cursor.execute("""
            SELECT p.*, u.username, u.full_name, u.email, u.phone,
                   (SELECT image_url FROM product_images WHERE product_id = p.id AND is_primary = TRUE LIMIT 1) as primary_image
            FROM products p
            JOIN users u ON p.seller_id = u.id
            WHERE p.product_status = 'pending'
            ORDER BY p.created_at ASC
            LIMIT %s OFFSET %s
        """, (per_page, offset))
        
        products = cursor.fetchall()
        
        # Get total count
        cursor.execute("SELECT COUNT(*) as total FROM products WHERE product_status = 'pending'")
        total = cursor.fetchone()['total']
        
        return jsonify({
            'products': products,
            'total': total,
            'page': page,
            'per_page': per_page
        })
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500
    finally:
        cursor.close()
        db.close()

@bp.route('/products/<int:product_id>/approve', methods=['POST'])
@jwt_required()
@admin_required
def approve_product(product_id):
    """Approve a product listing"""
    db = get_db()
    if not db:
        return jsonify({'error': 'Database connection failed'}), 500
    
    cursor = db.cursor()
    
    try:
        cursor.execute("""
            UPDATE products 
            SET product_status = 'active', updated_at = NOW() 
            WHERE id = %s
        """, (product_id,))
        db.commit()
        
        # Get seller info
        cursor.execute("SELECT seller_id, title FROM products WHERE id = %s", (product_id,))
        product = cursor.fetchone()
        
        if product:
            # Notify seller
            cursor.execute("""
                INSERT INTO notifications (user_id, title, message, notification_type)
                VALUES (%s, %s, %s, %s)
            """, (product[0], 'Product Approved', f'Your product "{product[1]}" has been approved and is now live!', 'product'))
            db.commit()
        
        return jsonify({'message': 'Product approved successfully'})
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500
    finally:
        cursor.close()
        db.close()

@bp.route('/products/<int:product_id>/reject', methods=['POST'])
@jwt_required()
@admin_required
def reject_product(product_id):
    """Reject a product listing"""
    data = request.json
    reason = data.get('reason', 'No reason provided')
    
    db = get_db()
    if not db:
        return jsonify({'error': 'Database connection failed'}), 500
    
    cursor = db.cursor()
    
    try:
        cursor.execute("""
            UPDATE products 
            SET product_status = 'rejected', updated_at = NOW() 
            WHERE id = %s
        """, (product_id,))
        db.commit()
        
        # Get seller info
        cursor.execute("SELECT seller_id, title FROM products WHERE id = %s", (product_id,))
        product = cursor.fetchone()
        
        if product:
            # Notify seller
            cursor.execute("""
                INSERT INTO notifications (user_id, title, message, notification_type)
                VALUES (%s, %s, %s, %s)
            """, (product[0], 'Product Rejected', f'Your product "{product[1]}" was rejected. Reason: {reason}', 'product'))
            db.commit()
        
        return jsonify({'message': 'Product rejected'})
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500
    finally:
        cursor.close()
        db.close()

@bp.route('/reports', methods=['GET'])
@jwt_required()
@admin_required
def get_reports():
    """Get all user reports"""
    status = request.args.get('status', 'pending')
    
    db = get_db()
    if not db:
        return jsonify({'error': 'Database connection failed'}), 500
    
    cursor = db.cursor(dictionary=True)
    
    try:
        cursor.execute("""
            SELECT r.*, 
                   reporter.username as reporter_name,
                   reported.username as reported_name,
                   p.title as product_title
            FROM reports r
            LEFT JOIN users reporter ON r.reporter_id = reporter.id
            LEFT JOIN users reported ON r.reported_user_id = reported.id
            LEFT JOIN products p ON r.reported_product_id = p.id
            WHERE r.report_status = %s
            ORDER BY r.created_at DESC
        """, (status,))
        
        reports = cursor.fetchall()
        return jsonify(reports)
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500
    finally:
        cursor.close()
        db.close()

@bp.route('/reports/<int:report_id>/resolve', methods=['POST'])
@jwt_required()
@admin_required
def resolve_report(report_id):
    """Resolve a report"""
    db = get_db()
    if not db:
        return jsonify({'error': 'Database connection failed'}), 500
    
    cursor = db.cursor()
    
    try:
        cursor.execute("""
            UPDATE reports 
            SET report_status = 'resolved' 
            WHERE id = %s
        """, (report_id,))
        db.commit()
        
        return jsonify({'message': 'Report resolved'})
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500
    finally:
        cursor.close()
        db.close()

@bp.route('/analytics', methods=['GET'])
@jwt_required()
@admin_required
def get_analytics():
    """Get detailed analytics"""
    period = request.args.get('period', 'month')  # day, week, month, year
    
    db = get_db()
    if not db:
        return jsonify({'error': 'Database connection failed'}), 500
    
    cursor = db.cursor(dictionary=True)
    
    try:
        # Determine date range
        if period == 'day':
            date_filter = "DATE(created_at) = CURDATE()"
        elif period == 'week':
            date_filter = "YEARWEEK(created_at) = YEARWEEK(CURDATE())"
        elif period == 'year':
            date_filter = "YEAR(created_at) = YEAR(CURDATE())"
        else:  # month
            date_filter = "MONTH(created_at) = MONTH(CURDATE()) AND YEAR(created_at) = YEAR(CURDATE())"
        
        # New users
        cursor.execute(f"SELECT COUNT(*) as count FROM users WHERE {date_filter}")
        new_users = cursor.fetchone()['count']
        
        # New products
        cursor.execute(f"SELECT COUNT(*) as count FROM products WHERE {date_filter}")
        new_products = cursor.fetchone()['count']
        
        # Orders in period
        cursor.execute(f"SELECT COUNT(*) as count, COALESCE(SUM(amount), 0) as total FROM orders WHERE order_status = 'delivered' AND {date_filter}")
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
        
        # Daily sales for chart
        cursor.execute("""
            SELECT DATE(created_at) as date, COUNT(*) as orders, SUM(amount) as revenue
            FROM orders 
            WHERE order_status = 'delivered' 
            GROUP BY DATE(created_at)
            ORDER BY date DESC
            LIMIT 30
        """)
        daily_sales = cursor.fetchall()
        
        return jsonify({
            'period': period,
            'new_users': new_users,
            'new_products': new_products,
            'orders': order_data['count'],
            'revenue': float(order_data['total']),
            'top_categories': top_categories,
            'daily_sales': daily_sales
        })
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500
    finally:
        cursor.close()
        db.close()

@bp.route('/settings', methods=['GET'])
@jwt_required()
@admin_required
def get_settings():
    """Get platform settings"""
    db = get_db()
    if not db:
        return jsonify({'error': 'Database connection failed'}), 500
    
    cursor = db.cursor(dictionary=True)
    
    try:
        # Create settings table if not exists
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS platform_settings (
                id INT PRIMARY KEY AUTO_INCREMENT,
                setting_key VARCHAR(100) UNIQUE,
                setting_value TEXT,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP
            )
        """)
        db.commit()
        
        # Get settings
        cursor.execute("SELECT setting_key, setting_value FROM platform_settings")
        settings = {row['setting_key']: row['setting_value'] for row in cursor.fetchall()}
        
        # Default settings if not set
        defaults = {
            'commission_rate': '5',
            'featured_listing_price': '200',
            'min_withdrawal': '1000',
            'contact_email': 'admin@campusmarket.com',
            'contact_phone': '+254712345678'
        }
        
        for key, value in defaults.items():
            if key not in settings:
                settings[key] = value
        
        return jsonify(settings)
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500
    finally:
        cursor.close()
        db.close()

@bp.route('/settings', methods=['POST'])
@jwt_required()
@admin_required
def update_settings():
    """Update platform settings"""
    data = request.json
    
    db = get_db()
    if not db:
        return jsonify({'error': 'Database connection failed'}), 500
    
    cursor = db.cursor()
    
    try:
        for key, value in data.items():
            cursor.execute("""
                INSERT INTO platform_settings (setting_key, setting_value) 
                VALUES (%s, %s)
                ON DUPLICATE KEY UPDATE setting_value = VALUES(setting_value)
            """, (key, value))
        
        db.commit()
        return jsonify({'message': 'Settings updated successfully'})
        
    except Exception as e:
        db.rollback()
        return jsonify({'error': str(e)}), 500
    finally:
        cursor.close()
        db.close()