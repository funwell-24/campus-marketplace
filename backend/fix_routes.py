#!/usr/bin/env python3
"""
Script to fix all routes and redirects for CampusMarket
Run this script to automatically update all files with correct routing
"""

import os
import re

# Paths
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
FRONTEND_DIR = os.path.join(BASE_DIR, '../frontend')
BACKEND_FILE = os.path.join(BASE_DIR, 'app.py')
LOGIN_FILE = os.path.join(FRONTEND_DIR, 'login.html')
REGISTER_FILE = os.path.join(FRONTEND_DIR, 'register.html')

def update_app_py():
    """Update app.py with correct routing"""
    print("📝 Updating app.py...")
    
    # Read current app.py
    with open(BACKEND_FILE, 'r') as f:
        content = f.read()
    
    # Check if routes already exist
    if "def serve_index():" in content and "/user/dashboard.html" in content:
        print("   ✅ Routes already configured correctly")
        return
    
    # Find the serve_frontend section and replace it
    start_marker = "# ============ SERVE FRONTEND ============"
    end_marker = "if __name__ == '__main__':"
    
    new_routes = '''# ============ SERVE FRONTEND ============

@app.route('/')
def serve_index():
    """Landing page"""
    return send_from_directory('../frontend', 'index.html')

@app.route('/index.html')
def serve_index_html():
    """Landing page alternative"""
    return send_from_directory('../frontend', 'index.html')

@app.route('/login.html')
def serve_login():
    """Login page"""
    return send_from_directory('../frontend', 'login.html')

@app.route('/register.html')
def serve_register():
    """Register page"""
    return send_from_directory('../frontend', 'register.html')

@app.route('/verification-pending.html')
def serve_verification_pending():
    """Verification pending page"""
    return send_from_directory('../frontend', 'verification-pending.html')

# User pages
@app.route('/user/dashboard.html')
def serve_user_dashboard():
    """User dashboard (after login)"""
    return send_from_directory('../frontend/user', 'dashboard.html')

@app.route('/user/buy-products.html')
def serve_buy_products():
    return send_from_directory('../frontend/user', 'buy-products.html')

@app.route('/user/sell-product.html')
def serve_sell_product():
    return send_from_directory('../frontend/user', 'sell-product.html')

@app.route('/user/my-listings.html')
def serve_my_listings():
    return send_from_directory('../frontend/user', 'my-listings.html')

@app.route('/user/chat.html')
def serve_chat():
    return send_from_directory('../frontend/user', 'chat.html')

@app.route('/user/wishlist.html')
def serve_wishlist():
    return send_from_directory('../frontend/user', 'wishlist.html')

@app.route('/user/my-reviews.html')
def serve_my_reviews():
    return send_from_directory('../frontend/user', 'my-reviews.html')

@app.route('/user/report-scam.html')
def serve_report_scam():
    return send_from_directory('../frontend/user', 'report-scam.html')

# Admin pages
@app.route('/admin/dashboard.html')
def serve_admin_dashboard():
    """Admin dashboard (after login)"""
    return send_from_directory('../frontend/admin', 'dashboard.html')

@app.route('/admin/verify-users.html')
def serve_admin_verify_users():
    return send_from_directory('../frontend/admin', 'verify-users.html')

@app.route('/admin/manage-products.html')
def serve_admin_manage_products():
    return send_from_directory('../frontend/admin', 'manage-products.html')

@app.route('/admin/manage-users.html')
def serve_admin_manage_users():
    return send_from_directory('../frontend/admin', 'manage-users.html')

@app.route('/admin/manage-orders.html')
def serve_admin_manage_orders():
    return send_from_directory('../frontend/admin', 'manage-orders.html')

@app.route('/admin/manage-categories.html')
def serve_admin_manage_categories():
    return send_from_directory('../frontend/admin', 'manage-categories.html')

@app.route('/admin/analytics.html')
def serve_admin_analytics():
    return send_from_directory('../frontend/admin', 'analytics.html')

# Static files
@app.route('/css/<path:path>')
def serve_css(path):
    return send_from_directory('../frontend/css', path)

@app.route('/js/<path:path>')
def serve_js(path):
    return send_from_directory('../frontend/js', path)

@app.route('/images/<path:path>')
def serve_images(path):
    return send_from_directory('../frontend/images', path)

# Catch-all for other static files
@app.route('/<path:path>')
def serve_other_static(path):
    # Check if file exists in frontend root
    frontend_path = os.path.join('../frontend', path)
    if os.path.exists(frontend_path):
        return send_from_directory('../frontend', path)
    # Check in user folder
    user_path = os.path.join('../frontend/user', path)
    if os.path.exists(user_path):
        return send_from_directory('../frontend/user', path)
    # Check in admin folder
    admin_path = os.path.join('../frontend/admin', path)
    if os.path.exists(admin_path):
        return send_from_directory('../frontend/admin', path)
    else:
        return jsonify({'error': 'File not found'}), 404
'''
    
    # Replace the routing section
    if start_marker in content and end_marker in content:
        before = content[:content.find(start_marker)]
        after = content[content.find(end_marker):]
        new_content = before + new_routes + '\n\n' + after
    else:
        # If markers not found, append before main
        main_pos = content.find("if __name__ == '__main__':")
        if main_pos != -1:
            new_content = content[:main_pos] + new_routes + '\n\n' + content[main_pos:]
        else:
            new_content = content + '\n\n' + new_routes
    
    with open(BACKEND_FILE, 'w') as f:
        f.write(new_content)
    
    print("   ✅ app.py updated successfully")

def update_login_redirect():
    """Update login.html redirect logic"""
    print("📝 Updating login.html...")
    
    if not os.path.exists(LOGIN_FILE):
        print("   ⚠️ login.html not found, skipping...")
        return
    
    with open(LOGIN_FILE, 'r') as f:
        content = f.read()
    
    # Check if already updated
    if '/admin/dashboard.html' in content and '/user/dashboard.html' in content:
        print("   ✅ Login redirect already configured")
        return
    
    # Find the login response handling
    old_redirect = r'if \(response\.ok\) \{\s*localStorage\.setItem\([^)]+\);\s*showToast\([^)]+\);\s*setTimeout\(\(\) => \{\s*window\.location\.href =[^;]+;\s*\}, \d+\);\s*\}'
    new_redirect = '''if (response.ok) {
                    localStorage.setItem('access_token', data.access_token);
                    if (data.user.is_admin) {
                        window.location.href = '/admin/dashboard.html';
                    } else {
                        window.location.href = '/user/dashboard.html';
                    }
                }'''
    
    # Simple replacement
    if 'window.location.href = ' in content:
        # Find and replace the redirect line
        lines = content.split('\n')
        new_lines = []
        in_login_block = False
        
        for line in lines:
            if 'if (response.ok) {' in line:
                in_login_block = True
                new_lines.append(line)
            elif in_login_block and 'window.location.href = ' in line and 'dashboard' in line:
                # Replace with new redirect logic
                new_lines.append('                    if (data.user.is_admin) {')
                new_lines.append('                        window.location.href = \'/admin/dashboard.html\';')
                new_lines.append('                    } else {')
                new_lines.append('                        window.location.href = \'/user/dashboard.html\';')
                new_lines.append('                    }')
            elif in_login_block and '}' in line and len(line.strip()) == 1:
                in_login_block = False
                new_lines.append(line)
            else:
                new_lines.append(line)
        
        content = '\n'.join(new_lines)
    
    with open(LOGIN_FILE, 'w') as f:
        f.write(content)
    
    print("   ✅ login.html updated successfully")

def update_register_redirect():
    """Update register.html redirect logic"""
    print("📝 Updating register.html...")
    
    if not os.path.exists(REGISTER_FILE):
        print("   ⚠️ register.html not found, skipping...")
        return
    
    with open(REGISTER_FILE, 'r') as f:
        content = f.read()
    
    # Check if already updated
    if 'window.location.href = ' in content and ('/admin/dashboard.html' in content or '/user/dashboard.html' in content):
        print("   ✅ Register redirect already configured")
        return
    
    # Find the registration success handling
    lines = content.split('\n')
    new_lines = []
    in_register_block = False
    
    for line in lines:
        if 'if (response.ok) {' in line:
            in_register_block = True
            new_lines.append(line)
        elif in_register_block and 'window.location.href = ' in line:
            # Replace with redirect to login (since registration goes to login page)
            new_lines.append('                    showToast(\'Account created successfully! Redirecting to login...\', \'success\');')
            new_lines.append('                    setTimeout(() => {')
            new_lines.append('                        window.location.href = \'/login.html\';')
            new_lines.append('                    }, 2000);')
        elif in_register_block and '}' in line and len(line.strip()) == 1:
            in_register_block = False
            new_lines.append(line)
        else:
            new_lines.append(line)
    
    content = '\n'.join(new_lines)
    
    with open(REGISTER_FILE, 'w') as f:
        f.write(content)
    
    print("   ✅ register.html updated successfully")

def create_missing_directories():
    """Create missing directories if they don't exist"""
    print("📁 Creating missing directories...")
    
    user_dir = os.path.join(FRONTEND_DIR, 'user')
    admin_dir = os.path.join(FRONTEND_DIR, 'admin')
    css_dir = os.path.join(FRONTEND_DIR, 'css')
    js_dir = os.path.join(FRONTEND_DIR, 'js')
    
    os.makedirs(user_dir, exist_ok=True)
    os.makedirs(admin_dir, exist_ok=True)
    os.makedirs(css_dir, exist_ok=True)
    os.makedirs(js_dir, exist_ok=True)
    
    print("   ✅ Directories created/verified")

def create_simple_css():
    """Create a simple CSS file if it doesn't exist"""
    print("📝 Creating CSS file...")
    
    css_file = os.path.join(FRONTEND_DIR, 'css', 'style.css')
    
    if os.path.exists(css_file):
        print("   ✅ CSS file already exists")
        return
    
    css_content = '''* {
    margin: 0;
    padding: 0;
    box-sizing: border-box;
}

body {
    font-family: 'Inter', -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif;
    background: #f3f4f6;
}

.container {
    max-width: 1280px;
    margin: 0 auto;
    padding: 0 2rem;
}

.btn-primary {
    background: linear-gradient(135deg, #6366f1, #4f46e5);
    color: white;
    border: none;
    padding: 0.75rem 1.5rem;
    border-radius: 8px;
    cursor: pointer;
    font-weight: 600;
}

.btn-outline {
    background: transparent;
    border: 2px solid #6366f1;
    color: #6366f1;
    padding: 0.75rem 1.5rem;
    border-radius: 8px;
    cursor: pointer;
    font-weight: 600;
}
'''
    
    with open(css_file, 'w') as f:
        f.write(css_content)
    
    print("   ✅ CSS file created")

def main():
    print("=" * 60)
    print("🚀 CampusMarket Route Fixer")
    print("=" * 60)
    print()
    
    # Create directories
    create_missing_directories()
    
    # Create CSS
    create_simple_css()
    
    # Update files
    update_app_py()
    update_login_redirect()
    update_register_redirect()
    
    print()
    print("=" * 60)
    print("✅ All files updated successfully!")
    print("=" * 60)
    print()
    print("📌 Next steps:")
    print("   1. Restart your Flask server: python app.py")
    print("   2. Visit: http://127.0.0.1:5000/")
    print("   3. Login and you'll be redirected to the correct dashboard")
    print()

if __name__ == '__main__':
    main()