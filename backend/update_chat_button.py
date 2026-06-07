#!/usr/bin/env python3
"""
Script to update buy-products.html with working chat functionality
Run: python update_chat_button.py
"""

import os
import re

# Path to the buy-products.html file
BUY_PRODUCTS_FILE = os.path.join(os.path.dirname(__file__), '../frontend/user/buy-products.html')

def update_buy_products_html():
    """Update buy-products.html with working chat button functionality"""
    
    if not os.path.exists(BUY_PRODUCTS_FILE):
        print(f"❌ File not found: {BUY_PRODUCTS_FILE}")
        print("   Please make sure the file exists at this path")
        return False
    
    print(f"📝 Updating: {BUY_PRODUCTS_FILE}")
    
    with open(BUY_PRODUCTS_FILE, 'r') as f:
        content = f.read()
    
    # Check if already updated
    if 'openChat' in content and '/user/chat.html?user=' in content:
        print("   ✅ Chat functionality already updated")
        return True
    
    # Add openChat function if not exists
    if 'function openChat' not in content:
        # Find where to insert the function (before closing script tag or at the end of script)
        script_pattern = r'(<script>)(.*?)(</script>)'
        
        def add_function(match):
            script_open = match.group(1)
            script_content = match.group(2)
            script_close = match.group(3)
            
            # Add the openChat function
            new_function = '''
        
        function openChat(sellerId, productId) {
            window.location.href = `/user/chat.html?user=${sellerId}&product=${productId}`;
        }
'''
            new_script_content = script_content + new_function
            return script_open + new_script_content + script_close
        
        content = re.sub(script_pattern, add_function, content, flags=re.DOTALL)
        print("   ✅ Added openChat function")
    
    # Update the chat button in the product card
    # Look for the chat button pattern and replace it
    old_button_pattern = r'<button class="action-btn" onclick="event\.stopPropagation\(\); chatWithSeller\(\$\{product\.seller_id\}\)">\s*<i class="fas fa-comment"></i>\s*Chat\s*</button>'
    new_button = '<button class="action-btn" onclick="event.stopPropagation(); openChat(\'${product.seller_id}\', ${product.id})">\n                                <i class="fas fa-comment"></i> Chat\n                            </button>'
    
    if re.search(old_button_pattern, content):
        content = re.sub(old_button_pattern, new_button, content)
        print("   ✅ Updated chat button in product card")
    else:
        # Try alternative pattern
        alt_pattern = r'chatWithSeller'
        if alt_pattern in content:
            content = content.replace('chatWithSeller', 'openChat')
            print("   ✅ Replaced chatWithSeller with openChat")
    
    # Also update the displayProducts function if needed
    if 'chatWithSeller' in content:
        content = content.replace('chatWithSeller', 'openChat')
        print("   ✅ Replaced remaining chatWithSeller references")
    
    # Save the updated file
    with open(BUY_PRODUCTS_FILE, 'w') as f:
        f.write(content)
    
    print("✅ buy-products.html updated successfully!")
    return True

def verify_update():
    """Verify the update was successful"""
    with open(BUY_PRODUCTS_FILE, 'r') as f:
        content = f.read()
    
    checks = {
        'openChat function': 'function openChat' in content,
        'chat URL': '/user/chat.html?user=' in content,
        'product parameter': '&product=${product.id}' in content or '&product=' in content
    }
    
    print("\n📋 Verification Results:")
    for check, passed in checks.items():
        status = "✅" if passed else "❌"
        print(f"   {status} {check}: {'Yes' if passed else 'No'}")
    
    return all(checks.values())

def create_backup():
    """Create a backup of the original file"""
    backup_file = BUY_PRODUCTS_FILE + '.backup'
    if not os.path.exists(backup_file):
        import shutil
        shutil.copy2(BUY_PRODUCTS_FILE, backup_file)
        print(f"📁 Backup created: {backup_file}")
    else:
        print(f"📁 Backup already exists: {backup_file}")

if __name__ == '__main__':
    print("=" * 60)
    print("🔧 CampusMarket Chat Button Updater")
    print("=" * 60)
    print()
    
    # Create backup
    create_backup()
    
    # Update the file
    success = update_buy_products_html()
    
    if success:
        print()
        verify_update()
        print()
        print("=" * 60)
        print("✅ Update completed successfully!")
        print("=" * 60)
        print()
        print("📌 Next steps:")
        print("   1. Restart your Flask server")
        print("   2. Go to buy-products page")
        print("   3. Click the Chat button on any product")
        print("   4. You will be redirected to chat with the seller")
    else:
        print()
        print("❌ Update failed. Please check the file path and try again.")