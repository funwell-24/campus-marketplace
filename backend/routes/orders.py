from flask import Blueprint, request, jsonify
from flask_jwt_extended import jwt_required, get_jwt_identity
from app import get_db
import json
import hashlib
import hmac
import requests
from datetime import datetime

bp = Blueprint('orders', __name__, url_prefix='/api/orders')

@bp.route('/', methods=['POST'])
@jwt_required()
def create_order():
    """Create a new order"""
    buyer_id = get_jwt_identity()
    data = request.json
    
    product_id = data.get('product_id')
    delivery_address = data.get('delivery_address')
    payment_method = data.get('payment_method', 'mpesa')
    
    if not product_id:
        return jsonify({'error': 'Product ID required'}), 400
    
    db = get_db()
    if not db:
        return jsonify({'error': 'Database connection failed'}), 500
    
    cursor = db.cursor(dictionary=True)
    
    try:
        # Get product details
        cursor.execute("""
            SELECT p.*, u.id as seller_id, u.phone as seller_phone
            FROM products p
            JOIN users u ON p.seller_id = u.id
            WHERE p.id = %s AND p.product_status = 'active'
        """, (product_id,))
        
        product = cursor.fetchone()
        if not product:
            return jsonify({'error': 'Product not available'}), 404
        
        # Check if buyer is not seller
        if product['seller_id'] == buyer_id:
            return jsonify({'error': 'Cannot buy your own product'}), 400
        
        # Create order
        cursor.execute("""
            INSERT INTO orders (product_id, buyer_id, seller_id, amount, delivery_address, payment_method)
            VALUES (%s, %s, %s, %s, %s, %s)
        """, (product_id, buyer_id, product['seller_id'], product['price'], 
              delivery_address, payment_method))
        
        order_id = cursor.lastrowid
        db.commit()
        
        # Update product status
        cursor.execute("UPDATE products SET product_status = 'pending' WHERE id = %s", (product_id,))
        db.commit()
        
        # Create notification for seller
        cursor.execute("""
            INSERT INTO notifications (user_id, title, message, notification_type)
            VALUES (%s, %s, %s, %s)
        """, (product['seller_id'], 'New Order', f'Your product "{product["title"]}" has been ordered', 'order'))
        db.commit()
        
        return jsonify({
            'message': 'Order created successfully',
            'order_id': order_id,
            'amount': product['price']
        }), 201
        
    except Exception as e:
        db.rollback()
        return jsonify({'error': str(e)}), 500
    finally:
        cursor.close()
        db.close()

@bp.route('/mpesa/initiate', methods=['POST'])
@jwt_required()
def initiate_mpesa_payment():
    """Initiate M-Pesa payment"""
    user_id = get_jwt_identity()
    data = request.json
    
    order_id = data.get('order_id')
    phone_number = data.get('phone_number')
    
    if not order_id or not phone_number:
        return jsonify({'error': 'Order ID and phone number required'}), 400
    
    db = get_db()
    if not db:
        return jsonify({'error': 'Database connection failed'}), 500
    
    cursor = db.cursor(dictionary=True)
    
    try:
        # Get order details
        cursor.execute("""
            SELECT o.*, p.title
            FROM orders o
            JOIN products p ON o.product_id = p.id
            WHERE o.id = %s AND o.buyer_id = %s
        """, (order_id, user_id))
        
        order = cursor.fetchone()
        if not order:
            return jsonify({'error': 'Order not found'}), 404
        
        # Format phone number
        if phone_number.startswith('0'):
            phone_number = '254' + phone_number[1:]
        elif phone_number.startswith('+'):
            phone_number = phone_number[1:]
        
        # M-Pesa API call (simplified - implement with actual M-Pesa API)
        # This is a mock implementation. Replace with actual M-Pesa integration
        payment_response = mock_mpesa_payment(phone_number, order['amount'])
        
        if payment_response['success']:
            cursor.execute("""
                UPDATE orders 
                SET order_status = 'paid', 
                    payment_id = %s,
                    updated_at = NOW()
                WHERE id = %s
            """, (payment_response['payment_id'], order_id))
            db.commit()
            
            # Notify seller
            cursor.execute("""
                INSERT INTO notifications (user_id, title, message, notification_type)
                VALUES (%s, %s, %s, %s)
            """, (order['seller_id'], 'Payment Received', f'Payment of KSh {order["amount"]} received for order #{order_id}', 'payment'))
            db.commit()
            
            return jsonify({
                'success': True,
                'message': 'Payment initiated successfully',
                'payment_id': payment_response['payment_id']
            })
        else:
            return jsonify({
                'success': False,
                'error': 'Payment failed. Please try again.'
            }), 400
        
    except Exception as e:
        db.rollback()
        return jsonify({'error': str(e)}), 500
    finally:
        cursor.close()
        db.close()

def mock_mpesa_payment(phone, amount):
    """Mock M-Pesa payment - Replace with actual M-Pesa API integration"""
    # This is a mock function. In production, integrate with Safaricom API
    import random
    success = random.choice([True, True, True, False])  # 75% success rate
    if success:
        return {
            'success': True,
            'payment_id': f'MPESA_{datetime.now().strftime("%Y%m%d%H%M%S")}_{random.randint(1000, 9999)}'
        }
    else:
        return {'success': False}

@bp.route('/my-orders', methods=['GET'])
@jwt_required()
def get_my_orders():
    """Get orders for current user (both as buyer and seller)"""
    user_id = get_jwt_identity()
    role = request.args.get('role', 'buyer')  # 'buyer' or 'seller'
    
    db = get_db()
    if not db:
        return jsonify({'error': 'Database connection failed'}), 500
    
    cursor = db.cursor(dictionary=True)
    
    try:
        if role == 'buyer':
            query = """
                SELECT o.*, p.title, p.price, 
                       (SELECT image_url FROM product_images WHERE product_id = p.id AND is_primary = TRUE LIMIT 1) as product_image,
                       u.username as seller_name, u.phone as seller_phone
                FROM orders o
                JOIN products p ON o.product_id = p.id
                JOIN users u ON o.seller_id = u.id
                WHERE o.buyer_id = %s
                ORDER BY o.created_at DESC
            """
        else:
            query = """
                SELECT o.*, p.title, p.price,
                       (SELECT image_url FROM product_images WHERE product_id = p.id AND is_primary = TRUE LIMIT 1) as product_image,
                       u.username as buyer_name, u.phone as buyer_phone
                FROM orders o
                JOIN products p ON o.product_id = p.id
                JOIN users u ON o.buyer_id = u.id
                WHERE o.seller_id = %s
                ORDER BY o.created_at DESC
            """
        
        cursor.execute(query, (user_id,))
        orders = cursor.fetchall()
        
        return jsonify(orders)
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500
    finally:
        cursor.close()
        db.close()

@bp.route('/<int:order_id>/status', methods=['PUT'])
@jwt_required()
def update_order_status(order_id):
    """Update order status (seller only)"""
    user_id = get_jwt_identity()
    data = request.json
    
    new_status = data.get('status')
    tracking_number = data.get('tracking_number')
    
    if not new_status:
        return jsonify({'error': 'Status required'}), 400
    
    valid_statuses = ['shipped', 'delivered', 'cancelled']
    if new_status not in valid_statuses:
        return jsonify({'error': 'Invalid status'}), 400
    
    db = get_db()
    if not db:
        return jsonify({'error': 'Database connection failed'}), 500
    
    cursor = db.cursor(dictionary=True)
    
    try:
        # Check if user is the seller
        cursor.execute("SELECT seller_id, buyer_id, product_id FROM orders WHERE id = %s", (order_id,))
        order = cursor.fetchone()
        
        if not order:
            return jsonify({'error': 'Order not found'}), 404
        
        if order['seller_id'] != user_id:
            return jsonify({'error': 'Unauthorized'}), 403
        
        # Update order
        update_query = "UPDATE orders SET order_status = %s, updated_at = NOW()"
        params = [new_status]
        
        if tracking_number:
            update_query += ", tracking_number = %s"
            params.append(tracking_number)
        
        update_query += " WHERE id = %s"
        params.append(order_id)
        
        cursor.execute(update_query, params)
        db.commit()
        
        # If delivered, update product status and seller stats
        if new_status == 'delivered':
            cursor.execute("UPDATE products SET product_status = 'sold' WHERE id = %s", (order['product_id'],))
            cursor.execute("UPDATE users SET total_sales = total_sales + 1 WHERE id = %s", (user_id,))
            db.commit()
        
        # Notify buyer
        cursor.execute("""
            INSERT INTO notifications (user_id, title, message, notification_type)
            VALUES (%s, %s, %s, %s)
        """, (order['buyer_id'], f'Order #{order_id} Updated', f'Your order status has been updated to {new_status}', 'order'))
        db.commit()
        
        return jsonify({'message': f'Order status updated to {new_status}'})
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500
    finally:
        cursor.close()
        db.close()

@bp.route('/<int:order_id>/review', methods=['POST'])
@jwt_required()
def add_review(order_id):
    """Add review for completed order"""
    user_id = get_jwt_identity()
    data = request.json
    
    rating = data.get('rating')
    comment = data.get('comment')
    product_quality = data.get('product_quality')
    seller_communication = data.get('seller_communication')
    delivery_experience = data.get('delivery_experience')
    
    if not rating or rating < 1 or rating > 5:
        return jsonify({'error': 'Valid rating (1-5) required'}), 400
    
    db = get_db()
    if not db:
        return jsonify({'error': 'Database connection failed'}), 500
    
    cursor = db.cursor(dictionary=True)
    
    try:
        # Check if order is delivered and user is buyer
        cursor.execute("""
            SELECT product_id, seller_id FROM orders 
            WHERE id = %s AND buyer_id = %s AND order_status = 'delivered'
        """, (order_id, user_id))
        
        order = cursor.fetchone()
        if not order:
            return jsonify({'error': 'Cannot review this order'}), 400
        
        # Check if already reviewed
        cursor.execute("SELECT id FROM reviews WHERE product_id = %s AND reviewer_id = %s", 
                      (order['product_id'], user_id))
        if cursor.fetchone():
            return jsonify({'error': 'Already reviewed this product'}), 400
        
        # Add review
        cursor.execute("""
            INSERT INTO reviews (product_id, reviewer_id, seller_id, rating, comment, 
                               product_quality, seller_communication, delivery_experience)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
        """, (order['product_id'], user_id, order['seller_id'], rating, comment,
              product_quality, seller_communication, delivery_experience))
        db.commit()
        
        # Update seller rating
        cursor.execute("""
            UPDATE users u
            SET rating = (
                SELECT AVG(rating) 
                FROM reviews 
                WHERE seller_id = %s
            )
            WHERE id = %s
        """, (order['seller_id'], order['seller_id']))
        db.commit()
        
        return jsonify({'message': 'Review added successfully'})
        
    except Exception as e:
        db.rollback()
        return jsonify({'error': str(e)}), 500
    finally:
        cursor.close()
        db.close()