from flask import Blueprint, request, jsonify
from flask_jwt_extended import jwt_required, get_jwt_identity
from app import get_db
import json

bp = Blueprint('products', __name__, url_prefix='/api/products')

@bp.route('/', methods=['GET'])
def get_products():
    """Get all products with filtering and pagination"""
    page = request.args.get('page', 1, type=int)
    per_page = 20
    offset = (page - 1) * per_page
    
    db = get_db()
    if not db:
        return jsonify({'error': 'Database connection failed'}), 500
    
    cursor = db.cursor(dictionary=True)
    
    try:
        # Build query with filters
        query = """
            SELECT p.*, u.username, u.full_name, u.rating as seller_rating,
                   u.is_verified as seller_verified,
                   (SELECT image_url FROM product_images WHERE product_id = p.id AND is_primary = TRUE LIMIT 1) as primary_image
            FROM products p
            JOIN users u ON p.seller_id = u.id
            WHERE p.product_status = 'active'
        """
        params = []
        
        # Apply filters
        if 'category' in request.args:
            query += " AND p.category = %s"
            params.append(request.args['category'])
        
        if 'university' in request.args:
            query += " AND p.university = %s"
            params.append(request.args['university'])
        
        if 'min_price' in request.args:
            query += " AND p.price >= %s"
            params.append(float(request.args['min_price']))
        
        if 'max_price' in request.args:
            query += " AND p.price <= %s"
            params.append(float(request.args['max_price']))
        
        if 'condition' in request.args:
            query += " AND p.product_condition = %s"
            params.append(request.args['condition'])
        
        if 'search' in request.args and request.args['search']:
            search_term = f"%{request.args['search']}%"
            query += " AND (p.title LIKE %s OR p.description LIKE %s)"
            params.extend([search_term, search_term])
        
        # Sorting
        sort_by = request.args.get('sort', 'newest')
        if sort_by == 'newest':
            query += " ORDER BY p.created_at DESC"
        elif sort_by == 'price_low':
            query += " ORDER BY p.price ASC"
        elif sort_by == 'price_high':
            query += " ORDER BY p.price DESC"
        elif sort_by == 'popular':
            query += " ORDER BY p.views DESC"
        
        query += " LIMIT %s OFFSET %s"
        params.extend([per_page, offset])
        
        cursor.execute(query, params)
        products = cursor.fetchall()
        
        # Get total count
        count_query = "SELECT COUNT(*) as total FROM products p WHERE p.product_status = 'active'"
        cursor.execute(count_query)
        total = cursor.fetchone()['total']
        
        return jsonify({
            'products': products,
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

@bp.route('/featured', methods=['GET'])
def get_featured_products():
    """Get featured products for homepage"""
    db = get_db()
    if not db:
        return jsonify({'error': 'Database connection failed'}), 500
    
    cursor = db.cursor(dictionary=True)
    
    try:
        cursor.execute("""
            SELECT p.*, u.username, u.rating as seller_rating,
                   (SELECT image_url FROM product_images WHERE product_id = p.id AND is_primary = TRUE LIMIT 1) as primary_image
            FROM products p
            JOIN users u ON p.seller_id = u.id
            WHERE p.product_status = 'active' AND p.is_featured = TRUE
            ORDER BY p.created_at DESC
            LIMIT 10
        """)
        
        products = cursor.fetchall()
        return jsonify(products)
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500
    finally:
        cursor.close()
        db.close()

@bp.route('/latest', methods=['GET'])
def get_latest_products():
    """Get latest products for homepage"""
    db = get_db()
    if not db:
        return jsonify({'error': 'Database connection failed'}), 500
    
    cursor = db.cursor(dictionary=True)
    
    try:
        cursor.execute("""
            SELECT p.*, u.username, u.rating as seller_rating,
                   (SELECT image_url FROM product_images WHERE product_id = p.id AND is_primary = TRUE LIMIT 1) as primary_image
            FROM products p
            JOIN users u ON p.seller_id = u.id
            WHERE p.product_status = 'active'
            ORDER BY p.created_at DESC
            LIMIT 12
        """)
        
        products = cursor.fetchall()
        return jsonify(products)
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500
    finally:
        cursor.close()
        db.close()

@bp.route('/popular', methods=['GET'])
def get_popular_products():
    """Get most viewed products"""
    db = get_db()
    if not db:
        return jsonify({'error': 'Database connection failed'}), 500
    
    cursor = db.cursor(dictionary=True)
    
    try:
        cursor.execute("""
            SELECT p.*, u.username, u.rating as seller_rating,
                   (SELECT image_url FROM product_images WHERE product_id = p.id AND is_primary = TRUE LIMIT 1) as primary_image
            FROM products p
            JOIN users u ON p.seller_id = u.id
            WHERE p.product_status = 'active'
            ORDER BY p.views DESC, p.favorites DESC
            LIMIT 12
        """)
        
        products = cursor.fetchall()
        return jsonify(products)
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500
    finally:
        cursor.close()
        db.close()

@bp.route('/<int:product_id>', methods=['GET'])
def get_product(product_id):
    """Get single product details"""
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
        
        # Get images
        cursor.execute("SELECT image_url, is_primary FROM product_images WHERE product_id = %s", (product_id,))
        product['images'] = cursor.fetchall()
        
        # Get reviews
        cursor.execute("""
            SELECT r.*, u.username, u.profile_photo
            FROM reviews r
            JOIN users u ON r.reviewer_id = u.id
            WHERE r.product_id = %s
            ORDER BY r.created_at DESC
            LIMIT 10
        """, (product_id,))
        product['reviews'] = cursor.fetchall()
        
        # Get similar products
        cursor.execute("""
            SELECT id, title, price, 
                   (SELECT image_url FROM product_images WHERE product_id = p.id AND is_primary = TRUE LIMIT 1) as image
            FROM products p
            WHERE category = %s AND id != %s AND product_status = 'active'
            LIMIT 5
        """, (product['category'], product_id))
        product['similar_products'] = cursor.fetchall()
        
        # Update view count
        cursor.execute("UPDATE products SET views = views + 1 WHERE id = %s", (product_id,))
        db.commit()
        
        return jsonify(product)
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500
    finally:
        cursor.close()
        db.close()

@bp.route('/', methods=['POST'])
@jwt_required()
def create_product():
    """Create new product listing"""
    user_id = get_jwt_identity()
    data = request.json
    
    db = get_db()
    if not db:
        return jsonify({'error': 'Database connection failed'}), 500
    
    cursor = db.cursor()
    
    try:
        required_fields = ['title', 'description', 'category', 'price', 'university']
        for field in required_fields:
            if field not in data:
                return jsonify({'error': f'Missing field: {field}'}), 400
        
        query = """
            INSERT INTO products (seller_id, title, description, category, 
                                product_condition, price, is_negotiable, university, 
                                location, delivery_option)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
        """
        
        cursor.execute(query, (
            user_id, data['title'], data['description'], data['category'],
            data.get('condition', 'used'), data['price'], 
            data.get('is_negotiable', False), data['university'],
            data.get('location'), data.get('delivery_option', 'pickup')
        ))
        
        product_id = cursor.lastrowid
        
        # Insert images
        if 'images' in data and data['images']:
            for i, image_url in enumerate(data['images']):
                cursor.execute(
                    "INSERT INTO product_images (product_id, image_url, is_primary) VALUES (%s, %s, %s)",
                    (product_id, image_url, i == 0)
                )
        
        db.commit()
        
        # Create notification for admin
        cursor.execute("""
            INSERT INTO notifications (user_id, title, message, notification_type)
            VALUES (%s, %s, %s, %s)
        """, (1, 'New Product Listed', f'New product "{data["title"]}" needs approval', 'product_pending'))
        db.commit()
        
        return jsonify({'message': 'Product created successfully', 'product_id': product_id}), 201
        
    except Exception as e:
        db.rollback()
        return jsonify({'error': str(e)}), 500
    finally:
        cursor.close()
        db.close()

@bp.route('/<int:product_id>', methods=['PUT'])
@jwt_required()
def update_product(product_id):
    """Update existing product"""
    user_id = get_jwt_identity()
    data = request.json
    
    db = get_db()
    if not db:
        return jsonify({'error': 'Database connection failed'}), 500
    
    cursor = db.cursor(dictionary=True)
    
    try:
        # Check ownership
        cursor.execute("SELECT seller_id FROM products WHERE id = %s", (product_id,))
        product = cursor.fetchone()
        if not product:
            return jsonify({'error': 'Product not found'}), 404
        if product['seller_id'] != user_id:
            return jsonify({'error': 'Unauthorized'}), 403
        
        # Update fields
        updates = []
        params = []
        updatable_fields = ['title', 'description', 'price', 'product_condition', 
                           'location', 'delivery_option', 'is_negotiable']
        
        for field in updatable_fields:
            if field in data:
                updates.append(f"{field} = %s")
                params.append(data[field])
        
        if updates:
            params.append(product_id)
            cursor.execute(f"UPDATE products SET {', '.join(updates)} WHERE id = %s", params)
            db.commit()
        
        return jsonify({'message': 'Product updated successfully'})
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500
    finally:
        cursor.close()
        db.close()

@bp.route('/<int:product_id>', methods=['DELETE'])
@jwt_required()
def delete_product(product_id):
    """Delete product listing"""
    user_id = get_jwt_identity()
    
    db = get_db()
    if not db:
        return jsonify({'error': 'Database connection failed'}), 500
    
    cursor = db.cursor(dictionary=True)
    
    try:
        # Check ownership or admin
        cursor.execute("SELECT seller_id FROM products WHERE id = %s", (product_id,))
        product = cursor.fetchone()
        if not product:
            return jsonify({'error': 'Product not found'}), 404
        
        cursor.execute("SELECT is_admin FROM users WHERE id = %s", (user_id,))
        user = cursor.fetchone()
        
        if product['seller_id'] != user_id and not user['is_admin']:
            return jsonify({'error': 'Unauthorized'}), 403
        
        cursor.execute("DELETE FROM products WHERE id = %s", (product_id,))
        db.commit()
        
        return jsonify({'message': 'Product deleted successfully'})
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500
    finally:
        cursor.close()
        db.close()

@bp.route('/my-products', methods=['GET'])
@jwt_required()
def get_my_products():
    """Get current user's products"""
    user_id = get_jwt_identity()
    
    db = get_db()
    if not db:
        return jsonify({'error': 'Database connection failed'}), 500
    
    cursor = db.cursor(dictionary=True)
    
    try:
        cursor.execute("""
            SELECT p.*, 
                   (SELECT image_url FROM product_images WHERE product_id = p.id AND is_primary = TRUE LIMIT 1) as image
            FROM products p
            WHERE p.seller_id = %s
            ORDER BY p.created_at DESC
        """, (user_id,))
        
        products = cursor.fetchall()
        return jsonify(products)
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500
    finally:
        cursor.close()
        db.close()

@bp.route('/<int:product_id>/favorite', methods=['POST'])
@jwt_required()
def toggle_favorite(product_id):
    """Add or remove product from wishlist"""
    user_id = get_jwt_identity()
    
    db = get_db()
    if not db:
        return jsonify({'error': 'Database connection failed'}), 500
    
    cursor = db.cursor()
    
    try:
        cursor.execute("SELECT id FROM wishlist WHERE user_id = %s AND product_id = %s",
                       (user_id, product_id))
        exists = cursor.fetchone()
        
        if exists:
            cursor.execute("DELETE FROM wishlist WHERE user_id = %s AND product_id = %s",
                           (user_id, product_id))
            cursor.execute("UPDATE products SET favorites = favorites - 1 WHERE id = %s",
                           (product_id,))
            action = 'removed'
        else:
            cursor.execute("INSERT INTO wishlist (user_id, product_id) VALUES (%s, %s)",
                           (user_id, product_id))
            cursor.execute("UPDATE products SET favorites = favorites + 1 WHERE id = %s",
                           (product_id,))
            action = 'added'
        
        db.commit()
        return jsonify({'action': action, 'message': f'Product {action} from wishlist'})
        
    except Exception as e:
        db.rollback()
        return jsonify({'error': str(e)}), 500
    finally:
        cursor.close()
        db.close()

@bp.route('/wishlist', methods=['GET'])
@jwt_required()
def get_wishlist():
    """Get user's wishlist"""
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
        return jsonify(products)
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500
    finally:
        cursor.close()
        db.close()

@bp.route('/<int:product_id>/report', methods=['POST'])
@jwt_required()
def report_product(product_id):
    """Report a product for violations"""
    user_id = get_jwt_identity()
    data = request.json
    
    if 'reason' not in data:
        return jsonify({'error': 'Reason is required'}), 400
    
    db = get_db()
    if not db:
        return jsonify({'error': 'Database connection failed'}), 500
    
    cursor = db.cursor()
    
    try:
        cursor.execute("""
            INSERT INTO reports (reporter_id, reported_product_id, reason, description)
            VALUES (%s, %s, %s, %s)
        """, (user_id, product_id, data['reason'], data.get('description')))
        db.commit()
        
        return jsonify({'message': 'Product reported successfully'})
        
    except Exception as e:
        db.rollback()
        return jsonify({'error': str(e)}), 500
    finally:
        cursor.close()
        db.close()