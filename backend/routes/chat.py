from flask import Blueprint, request, jsonify
from flask_jwt_extended import jwt_required, get_jwt_identity
from flask_socketio import emit
from app import get_db, socketio
from datetime import datetime

bp = Blueprint('chat', __name__, url_prefix='/api/chat')

@bp.route('/conversations', methods=['GET'])
@jwt_required()
def get_conversations():
    """Get all conversations for current user"""
    user_id = get_jwt_identity()
    
    db = get_db()
    if not db:
        return jsonify({'error': 'Database connection failed'}), 500
    
    cursor = db.cursor(dictionary=True)
    
    try:
        # Get unique conversations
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
                (SELECT message FROM messages 
                 WHERE (sender_id = %s AND receiver_id = other_user_id) 
                    OR (sender_id = other_user_id AND receiver_id = %s)
                 ORDER BY created_at DESC LIMIT 1) as last_message,
                (SELECT created_at FROM messages 
                 WHERE (sender_id = %s AND receiver_id = other_user_id) 
                    OR (sender_id = other_user_id AND receiver_id = %s)
                 ORDER BY created_at DESC LIMIT 1) as last_message_time,
                (SELECT COUNT(*) FROM messages 
                 WHERE sender_id = other_user_id AND receiver_id = %s AND is_read = FALSE) as unread_count
            FROM messages m
            JOIN users u ON u.id = CASE 
                WHEN m.sender_id = %s THEN m.receiver_id
                ELSE m.sender_id
            END
            WHERE m.sender_id = %s OR m.receiver_id = %s
            ORDER BY last_message_time DESC
        """
        
        cursor.execute(query, (user_id, user_id, user_id, user_id, user_id, user_id, user_id, user_id, user_id))
        conversations = cursor.fetchall()
        
        # Format datetime
        for conv in conversations:
            if conv['last_message_time']:
                conv['last_message_time'] = conv['last_message_time'].isoformat()
        
        return jsonify(conversations)
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500
    finally:
        cursor.close()
        db.close()

@bp.route('/messages/<int:other_user_id>', methods=['GET'])
@jwt_required()
def get_messages(other_user_id):
    """Get messages between current user and another user"""
    user_id = get_jwt_identity()
    
    page = request.args.get('page', 1, type=int)
    per_page = 50
    offset = (page - 1) * per_page
    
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
            ORDER BY m.created_at DESC
            LIMIT %s OFFSET %s
        """, (user_id, other_user_id, other_user_id, user_id, per_page, offset))
        
        messages = cursor.fetchall()
        
        # Mark messages as read
        cursor.execute("""
            UPDATE messages 
            SET is_read = TRUE 
            WHERE sender_id = %s AND receiver_id = %s AND is_read = FALSE
        """, (other_user_id, user_id))
        db.commit()
        
        # Format datetime
        for msg in messages:
            msg['created_at'] = msg['created_at'].isoformat()
        
        # Get other user info
        cursor.execute("SELECT id, username, full_name, profile_photo, is_verified FROM users WHERE id = %s", (other_user_id,))
        other_user = cursor.fetchone()
        
        return jsonify({
            'messages': messages,
            'other_user': other_user,
            'page': page,
            'per_page': per_page
        })
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500
    finally:
        cursor.close()
        db.close()

@bp.route('/send', methods=['POST'])
@jwt_required()
def send_message():
    """Send a message"""
    user_id = get_jwt_identity()
    data = request.json
    
    receiver_id = data.get('receiver_id')
    message = data.get('message')
    product_id = data.get('product_id')
    image_url = data.get('image_url')
    
    if not receiver_id or not message:
        return jsonify({'error': 'Receiver and message are required'}), 400
    
    db = get_db()
    if not db:
        return jsonify({'error': 'Database connection failed'}), 500
    
    cursor = db.cursor()
    
    try:
        cursor.execute("""
            INSERT INTO messages (sender_id, receiver_id, product_id, message, image_url)
            VALUES (%s, %s, %s, %s, %s)
        """, (user_id, receiver_id, product_id, message, image_url))
        db.commit()
        
        message_id = cursor.lastrowid
        
        # Get sender info
        cursor.execute("SELECT username, full_name, profile_photo FROM users WHERE id = %s", (user_id,))
        sender = cursor.fetchone()
        
        # Create notification for receiver
        cursor.execute("""
            INSERT INTO notifications (user_id, title, message, notification_type)
            VALUES (%s, %s, %s, %s)
        """, (receiver_id, 'New Message', f'{sender[0]} sent you a message', 'message'))
        db.commit()
        
        # Emit via socket
        socketio.emit('new_message', {
            'id': message_id,
            'sender_id': user_id,
            'receiver_id': receiver_id,
            'message': message,
            'product_id': product_id,
            'image_url': image_url,
            'created_at': datetime.now().isoformat(),
            'sender': {
                'username': sender[0],
                'full_name': sender[1],
                'profile_photo': sender[2]
            }
        }, room=f"user_{receiver_id}")
        
        return jsonify({
            'message': 'Message sent successfully',
            'message_id': message_id
        })
        
    except Exception as e:
        db.rollback()
        return jsonify({'error': str(e)}), 500
    finally:
        cursor.close()
        db.close()

@bp.route('/unread-count', methods=['GET'])
@jwt_required()
def get_unread_count():
    """Get total unread messages count"""
    user_id = get_jwt_identity()
    
    db = get_db()
    if not db:
        return jsonify({'error': 'Database connection failed'}), 500
    
    cursor = db.cursor(dictionary=True)
    
    try:
        cursor.execute("""
            SELECT COUNT(*) as count 
            FROM messages 
            WHERE receiver_id = %s AND is_read = FALSE
        """, (user_id,))
        
        count = cursor.fetchone()['count']
        return jsonify({'unread_count': count})
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500
    finally:
        cursor.close()
        db.close()

# SocketIO event handlers
@socketio.on('send_message')
def handle_send_message(data):
    """Handle real-time message sending"""
    db = get_db()
    if not db:
        return
    
    cursor = db.cursor()
    
    try:
        cursor.execute("""
            INSERT INTO messages (sender_id, receiver_id, product_id, message, image_url)
            VALUES (%s, %s, %s, %s, %s)
        """, (data['sender_id'], data['receiver_id'], data.get('product_id'), 
              data['message'], data.get('image_url')))
        db.commit()
        
        message_id = cursor.lastrowid
        
        # Get sender info
        cursor.execute("SELECT username, full_name, profile_photo FROM users WHERE id = %s", (data['sender_id'],))
        sender = cursor.fetchone()
        
        # Emit to receiver
        emit('new_message', {
            'id': message_id,
            'sender_id': data['sender_id'],
            'receiver_id': data['receiver_id'],
            'message': data['message'],
            'product_id': data.get('product_id'),
            'image_url': data.get('image_url'),
            'created_at': datetime.now().isoformat(),
            'sender': {
                'username': sender[0],
                'full_name': sender[1],
                'profile_photo': sender[2]
            }
        }, room=f"user_{data['receiver_id']}")
        
    except Exception as e:
        print(f"Error sending message: {e}")
    finally:
        cursor.close()
        db.close()

@socketio.on('typing')
def handle_typing(data):
    """Handle typing indicator"""
    emit('user_typing', {
        'user_id': data['user_id'],
        'is_typing': data['is_typing']
    }, room=f"user_{data['receiver_id']}")

@socketio.on('mark_read')
def handle_mark_read(data):
    """Mark messages as read"""
    db = get_db()
    if not db:
        return
    
    cursor = db.cursor()
    
    try:
        cursor.execute("""
            UPDATE messages 
            SET is_read = TRUE 
            WHERE sender_id = %s AND receiver_id = %s
        """, (data['sender_id'], data['receiver_id']))
        db.commit()
        
        emit('messages_read', {
            'sender_id': data['sender_id'],
            'receiver_id': data['receiver_id']
        }, room=f"user_{data['sender_id']}")
        
    except Exception as e:
        print(f"Error marking read: {e}")
    finally:
        cursor.close()
        db.close()

@socketio.on('join')
def handle_join(data):
    """Join user to their room"""
    user_id = data['user_id']
    join_room(f"user_{user_id}")
    emit('joined', {'user_id': user_id})