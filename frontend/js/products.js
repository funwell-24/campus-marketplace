// Get product ID from URL
const urlParams = new URLSearchParams(window.location.search);
const productId = urlParams.get('id');

// Load product details
async function loadProduct() {
    if (!productId) {
        window.location.href = '/';
        return;
    }
    
    try {
        const response = await fetch(`${API_BASE_URL}/products/${productId}`);
        const product = await response.json();
        
        if (response.ok) {
            displayProduct(product);
        } else {
            showToast('Product not found', 'error');
            setTimeout(() => window.location.href = '/', 2000);
        }
    } catch (error) {
        console.error('Error loading product:', error);
        showToast('Error loading product', 'error');
    }
}

// Display product
function displayProduct(product) {
    const container = document.getElementById('productDetail');
    const price = formatPrice(product.price);
    
    // Generate thumbnail images
    const thumbnails = product.images.map((img, index) => `
        <img src="${img.image_url}" class="thumbnail ${index === 0 ? 'active' : ''}" 
             onclick="changeMainImage('${img.image_url}', this)">
    `).join('');
    
    container.innerHTML = `
        <div class="product-detail-grid">
            <div class="product-gallery">
                <img src="${product.images[0]?.image_url || 'https://via.placeholder.com/400'}" 
                     class="main-image" id="mainImage" alt="${product.title}">
                <div class="thumbnail-grid">
                    ${thumbnails}
                </div>
            </div>
            <div class="product-info-detail">
                <h1 class="product-title-detail">${escapeHtml(product.title)}</h1>
                <div class="product-price-detail">${price}</div>
                ${product.is_negotiable ? '<span class="badge badge-info">Negotiable</span>' : ''}
                <span class="badge badge-${product.product_condition === 'new' ? 'success' : 'warning'}">
                    ${product.product_condition === 'new' ? 'New' : product.product_condition === 'used' ? 'Used' : 'Refurbished'}
                </span>
                
                <div class="seller-card">
                    <div class="seller-avatar">
                        <i class="fas fa-user"></i>
                    </div>
                    <div class="seller-details">
                        <strong>${escapeHtml(product.full_name)}</strong>
                        <div>
                            ${product.seller_verified ? '<i class="fas fa-check-circle verified-badge"></i> Verified Seller' : 'Unverified Seller'}
                        </div>
                        <small>⭐ ${product.seller_rating || 0} rating</small>
                    </div>
                </div>
                
                <div class="product-description">
                    <h3>Description</h3>
                    <p>${escapeHtml(product.description)}</p>
                </div>
                
                <div class="product-meta-detail">
                    <p><i class="fas fa-map-marker-alt"></i> ${escapeHtml(product.location || product.university)}</p>
                    <p><i class="fas fa-truck"></i> Delivery: ${product.delivery_option}</p>
                    <p><i class="fas fa-eye"></i> ${product.views} views</p>
                </div>
                
                <div class="action-buttons">
                    <button class="btn-primary" onclick="contactSeller(${product.seller_id})">
                        <i class="fas fa-comment"></i> Chat Seller
                    </button>
                    <button class="btn-secondary" onclick="callSeller('${product.seller_phone}')">
                        <i class="fas fa-phone"></i> Call
                    </button>
                    <button class="btn-outline" onclick="toggleFavorite(${product.id})">
                        <i class="far fa-heart"></i> Save
                    </button>
                </div>
            </div>
        </div>
        
        <div class="similar-products">
            <h2>Similar Products</h2>
            <div class="products-grid" id="similarProductsGrid">
                ${product.similar_products.map(p => `
                    <div class="product-card" onclick="viewProduct(${p.id})">
                        <div class="product-image">
                            <img src="${p.image || 'https://via.placeholder.com/400'}" alt="${p.title}">
                        </div>
                        <div class="product-info">
                            <div class="product-title">${escapeHtml(p.title)}</div>
                            <div class="product-price">${formatPrice(p.price)}</div>
                        </div>
                    </div>
                `).join('')}
            </div>
        </div>
    `;
}

// Change main image
function changeMainImage(imageUrl, element) {
    document.getElementById('mainImage').src = imageUrl;
    document.querySelectorAll('.thumbnail').forEach(thumb => {
        thumb.classList.remove('active');
    });
    element.classList.add('active');
}

// Contact seller
function contactSeller(sellerId) {
    if (!currentUser) {
        openModal('loginModal');
        return;
    }
    window.location.href = `/chat.html?user=${sellerId}&product=${productId}`;
}

// Call seller
function callSeller(phone) {
    window.location.href = `tel:${phone}`;
}

// Load product on page load
document.addEventListener('DOMContentLoaded', () => {
    loadProduct();
});