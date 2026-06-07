// Load wishlist
async function loadWishlist() {
    if (!currentUser) {
        window.location.href = '/';
        return;
    }
    
    try {
        const response = await fetch(`${API_BASE_URL}/products/wishlist`, {
            headers: {
                'Authorization': `Bearer ${localStorage.getItem('access_token')}`
            }
        });
        
        const products = await response.json();
        const grid = document.getElementById('wishlistGrid');
        
        if (products.length === 0) {
            grid.innerHTML = '<p>Your wishlist is empty. Start saving products you like!</p>';
            return;
        }
        
        grid.innerHTML = products.map(product => `
            <div class="product-card">
                <div class="product-image">
                    <img src="${product.image || 'https://via.placeholder.com/400'}" alt="${product.title}">
                    <div class="product-actions">
                        <button class="action-btn" onclick="removeFromWishlist(${product.id})">
                            <i class="fas fa-heart" style="color: #ef4444;"></i>
                        </button>
                    </div>
                </div>
                <div class="product-info" onclick="viewProduct(${product.id})">
                    <div class="product-title">${escapeHtml(product.title)}</div>
                    <div class="product-price">${formatPrice(product.price)}</div>
                    <div class="product-meta">
                        <span>Added: ${new Date(product.added_date).toLocaleDateString()}</span>
                    </div>
                </div>
            </div>
        `).join('');
        
    } catch (error) {
        console.error('Error loading wishlist:', error);
    }
}

// Remove from wishlist
async function removeFromWishlist(productId) {
    try {
        const response = await fetch(`${API_BASE_URL}/products/${productId}/favorite`, {
            method: 'POST',
            headers: {
                'Authorization': `Bearer ${localStorage.getItem('access_token')}`
            }
        });
        
        if (response.ok) {
            showToast('Removed from wishlist', 'success');
            loadWishlist();
        }
    } catch (error) {
        console.error('Error removing from wishlist:', error);
    }
}

// Load wishlist on page load
document.addEventListener('DOMContentLoaded', loadWishlist);