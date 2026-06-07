const API_BASE_URL = 'http://localhost:5000/api';
let currentPage = 1;
let isLoading = false;
let totalPages = 1;
let currentFilters = {
    category: '',
    university: '',
    min_price: '',
    max_price: '',
    condition: '',
    sort: 'newest',
    search: ''
};

// Initialize
document.addEventListener('DOMContentLoaded', () => {
    loadCategories();
    loadLatestProducts();
    loadStats();
    setupEventListeners();
});

// Load Categories
async function loadCategories() {
    try {
        const response = await fetch(`${API_BASE_URL}/categories`);
        const categories = await response.json();
        
        const categoriesGrid = document.getElementById('categoriesGrid');
        if (categoriesGrid) {
            categoriesGrid.innerHTML = categories.map(cat => `
                <div class="category-card" onclick="filterByCategory('${cat.name}')">
                    <i class="fas ${getCategoryIcon(cat.name)}"></i>
                    <span>${cat.name}</span>
                </div>
            `).join('');
        }
        
        const categoryFilter = document.getElementById('categoryFilter');
        if (categoryFilter) {
            categoryFilter.innerHTML = '<option value="">All Categories</option>';
            categories.forEach(cat => {
                const option = document.createElement('option');
                option.value = cat.name;
                option.textContent = cat.name;
                categoryFilter.appendChild(option);
            });
        }
    } catch (error) {
        console.error('Error loading categories:', error);
    }
}

function getCategoryIcon(category) {
    const icons = {
        'Electronics': 'fa-laptop',
        'Furniture': 'fa-couch',
        'Hostel Essentials': 'fa-home',
        'Books': 'fa-book',
        'Clothing': 'fa-tshirt',
        'Appliances': 'fa-microwave',
        'Others': 'fa-box'
    };
    return icons[category] || 'fa-tag';
}

// Load Products
async function loadLatestProducts(reset = true) {
    if (isLoading) return;
    isLoading = true;
    
    if (reset) {
        currentPage = 1;
        document.getElementById('productsGrid').innerHTML = '<div class="loader"><i class="fas fa-spinner fa-spin"></i> Loading products...</div>';
    }
    
    try {
        let url = `${API_BASE_URL}/products?page=${currentPage}&per_page=12`;
        
        if (currentFilters.category) url += `&category=${currentFilters.category}`;
        if (currentFilters.university) url += `&university=${currentFilters.university}`;
        if (currentFilters.min_price) url += `&min_price=${currentFilters.min_price}`;
        if (currentFilters.max_price) url += `&max_price=${currentFilters.max_price}`;
        if (currentFilters.condition) url += `&condition=${currentFilters.condition}`;
        if (currentFilters.sort) url += `&sort=${currentFilters.sort}`;
        if (currentFilters.search) url += `&search=${encodeURIComponent(currentFilters.search)}`;
        
        const response = await fetch(url);
        const data = await response.json();
        
        totalPages = data.total_pages || 1;
        
        if (data.products && data.products.length > 0) {
            if (reset) document.getElementById('productsGrid').innerHTML = '';
            displayProducts(data.products);
            currentPage++;
        } else if (reset) {
            document.getElementById('productsGrid').innerHTML = '<p style="text-align: center; grid-column: 1/-1; padding: 3rem;">No products found.</p>';
        }
        
        const loadMoreBtn = document.getElementById('loadMoreBtn');
        if (loadMoreBtn) {
            loadMoreBtn.style.display = currentPage <= totalPages ? 'block' : 'none';
        }
        
    } catch (error) {
        console.error('Error loading products:', error);
    } finally {
        isLoading = false;
    }
}

function displayProducts(products) {
    const productsGrid = document.getElementById('productsGrid');
    products.forEach(product => {
        const div = document.createElement('div');
        div.className = 'product-card';
        div.onclick = () => window.location.href = `/product.html?id=${product.id}`;
        
        div.innerHTML = `
            <div class="product-image">
                <img src="${product.primary_image || 'https://via.placeholder.com/400x200?text=No+Image'}" alt="${product.title}">
                <div class="product-badge">${product.product_condition === 'new' ? 'New' : product.product_condition === 'used' ? 'Used' : 'Refurbished'}</div>
            </div>
            <div class="product-info">
                <div class="product-title">${escapeHtml(product.title)}</div>
                <div class="product-price">KSh ${parseFloat(product.price).toLocaleString()}</div>
                <div class="product-meta">
                    <span>${escapeHtml(product.username)}</span>
                    <span>${product.views || 0} views</span>
                </div>
            </div>
        `;
        productsGrid.appendChild(div);
    });
}

// Load Statistics
async function loadStats() {
    try {
        const response = await fetch(`${API_BASE_URL}/stats`);
        const stats = await response.json();
        
        document.getElementById('totalProducts').textContent = stats.total_products || 0;
        document.getElementById('totalSellers').textContent = stats.active_sellers || 0;
        document.getElementById('totalUniversities').textContent = stats.universities || 0;
        document.getElementById('productsSold').textContent = stats.products_sold || 0;
    } catch (error) {
        console.error('Error loading stats:', error);
    }
}

// Setup Event Listeners
function setupEventListeners() {
    const searchInput = document.getElementById('searchInput');
    if (searchInput) {
        let searchTimeout;
        searchInput.oninput = (e) => {
            clearTimeout(searchTimeout);
            searchTimeout = setTimeout(() => {
                currentFilters.search = e.target.value;
                loadLatestProducts(true);
            }, 500);
        };
    }
    
    const universityFilter = document.getElementById('universityFilter');
    const categoryFilter = document.getElementById('categoryFilter');
    const priceFilter = document.getElementById('priceFilter');
    const conditionFilter = document.getElementById('conditionFilter');
    const sortFilter = document.getElementById('sortFilter');
    const loadMoreBtn = document.getElementById('loadMoreBtn');
    
    if (universityFilter) universityFilter.onchange = (e) => {
        currentFilters.university = e.target.value;
        loadLatestProducts(true);
    };
    
    if (categoryFilter) categoryFilter.onchange = (e) => {
        currentFilters.category = e.target.value;
        loadLatestProducts(true);
    };
    
    if (priceFilter) priceFilter.onchange = (e) => {
        const [min, max] = e.target.value.split('-');
        currentFilters.min_price = min;
        currentFilters.max_price = max;
        loadLatestProducts(true);
    };
    
    if (conditionFilter) conditionFilter.onchange = (e) => {
        currentFilters.condition = e.target.value;
        loadLatestProducts(true);
    };
    
    if (sortFilter) sortFilter.onchange = (e) => {
        currentFilters.sort = e.target.value;
        loadLatestProducts(true);
    };
    
    if (loadMoreBtn) loadMoreBtn.onclick = () => loadLatestProducts(false);
}

function filterByCategory(category) {
    currentFilters.category = category;
    const categoryFilter = document.getElementById('categoryFilter');
    if (categoryFilter) categoryFilter.value = category;
    loadLatestProducts(true);
    document.querySelector('.products-section').scrollIntoView({ behavior: 'smooth' });
}

function escapeHtml(text) {
    if (!text) return '';
    const div = document.createElement('div');
    div.textContent = text;
    return div.innerHTML;
}