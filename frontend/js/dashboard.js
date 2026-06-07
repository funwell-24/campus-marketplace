// Load dashboard data
async function loadDashboard() {
    if (!currentUser) {
        window.location.href = '/';
        return;
    }
    
    await loadDashboardStats();
    await loadMyProducts();
    await loadOrders();
}

// Load dashboard statistics
async function loadDashboardStats() {
    try {
        const response = await fetch(`${API_BASE_URL}/dashboard/stats`, {
            headers: {
                'Authorization': `Bearer ${localStorage.getItem('access_token')}`
            }
        });
        
        const stats = await response.json();
        
        document.getElementById('totalProducts').textContent = stats.products.total;
        document.getElementById('activeProducts').textContent = stats.products.active;
        document.getElementById('totalSales').textContent = stats.sales.total;
        document.getElementById('totalEarnings').textContent = `KSh ${stats.sales.earnings.toLocaleString()}`;
        
    } catch (error) {
        console.error('Error loading stats:', error);
    }
}

// Load my products
async function loadMyProducts() {
    try {
        const response = await fetch(`${API_BASE_URL}/my-products`, {
            headers: {
                'Authorization': `Bearer ${localStorage.getItem('access_token')}`
            }
        });
        
        const products = await response.json();
        const grid = document.getElementById('myProductsGrid');
        
        if (products.length === 0) {
            grid.innerHTML = '<p>You haven\'t listed any products yet. Click "Add New Product" to get started!</p>';
            return;
        }
        
        grid.innerHTML = products.map(product => `
            <div class="product-card">
                <div class="product-image">
                    <img src="${product.image || 'https://via.placeholder.com/400'}" alt="${product.title}">
                    <div class="product-badge">${product.product_status}</div>
                </div>
                <div class="product-info">
                    <div class="product-title">${escapeHtml(product.title)}</div>
                    <div class="product-price">${formatPrice(product.price)}</div>
                    <div class="product-meta">
                        <span>${product.views || 0} views</span>
                        <span>${product.favorites || 0} saves</span>
                    </div>
                    <div style="margin-top: 0.5rem;">
                        <button class="btn-outline" onclick="editProduct(${product.id})">Edit</button>
                        <button class="btn-danger" onclick="deleteProduct(${product.id})">Delete</button>
                    </div>
                </div>
            </div>
        `).join('');
        
    } catch (error) {
        console.error('Error loading products:', error);
    }
}

// Load orders
async function loadOrders() {
    try {
        const response = await fetch(`${API_BASE_URL}/orders/my-orders?role=seller`, {
            headers: {
                'Authorization': `Bearer ${localStorage.getItem('access_token')}`
            }
        });
        
        const orders = await response.json();
        const ordersList = document.getElementById('ordersList');
        
        if (orders.length === 0) {
            ordersList.innerHTML = '<p>No orders yet.</p>';
            return;
        }
        
        ordersList.innerHTML = orders.map(order => `
            <div class="stat-card">
                <div>
                    <h3>Order #${order.id}</h3>
                    <p>Product: ${escapeHtml(order.title)}</p>
                    <p>Amount: ${formatPrice(order.amount)}</p>
                    <p>Status: <span class="badge badge-${order.order_status}">${order.order_status}</span></p>
                    <p>Buyer: ${order.buyer_name}</p>
                    ${order.order_status === 'paid' ? 
                        `<button class="btn-primary" onclick="updateOrderStatus(${order.id}, 'shipped')">Mark as Shipped</button>` : ''}
                    ${order.order_status === 'shipped' ? 
                        `<button class="btn-primary" onclick="updateOrderStatus(${order.id}, 'delivered')">Mark as Delivered</button>` : ''}
                </div>
            </div>
        `).join('');
        
    } catch (error) {
        console.error('Error loading orders:', error);
    }
}

// Update order status
async function updateOrderStatus(orderId, status) {
    try {
        const response = await fetch(`${API_BASE_URL}/orders/${orderId}/status`, {
            method: 'PUT',
            headers: {
                'Content-Type': 'application/json',
                'Authorization': `Bearer ${localStorage.getItem('access_token')}`
            },
            body: JSON.stringify({ status })
        });
        
        if (response.ok) {
            showToast(`Order status updated to ${status}`, 'success');
            loadOrders();
        } else {
            showToast('Failed to update order status', 'error');
        }
    } catch (error) {
        console.error('Error updating order:', error);
    }
}

// Edit product
function editProduct(productId) {
    // Implement edit functionality
    showToast('Edit functionality coming soon', 'info');
}

// Delete product
async function deleteProduct(productId) {
    if (!confirm('Are you sure you want to delete this product?')) return;
    
    try {
        const response = await fetch(`${API_BASE_URL}/products/${productId}`, {
            method: 'DELETE',
            headers: {
                'Authorization': `Bearer ${localStorage.getItem('access_token')}`
            }
        });
        
        if (response.ok) {
            showToast('Product deleted successfully', 'success');
            loadMyProducts();
        } else {
            showToast('Failed to delete product', 'error');
        }
    } catch (error) {
        console.error('Error deleting product:', error);
    }
}

// Switch tabs
function switchTab(tab) {
    document.querySelectorAll('.tab-content').forEach(content => {
        content.style.display = 'none';
    });
    document.getElementById(`${tab}Tab`).style.display = 'block';
    
    document.querySelectorAll('.tab-btn').forEach(btn => {
        btn.classList.remove('active');
    });
    event.target.classList.add('active');
    
    if (tab === 'analytics') {
        loadAnalytics();
    }
}

// Load analytics
async function loadAnalytics() {
    try {
        const response = await fetch(`${API_BASE_URL}/admin/analytics?period=month`, {
            headers: {
                'Authorization': `Bearer ${localStorage.getItem('access_token')}`
            }
        });
        
        const data = await response.json();
        
        const ctx = document.getElementById('salesChart').getContext('2d');
        new Chart(ctx, {
            type: 'line',
            data: {
                labels: data.daily_sales.map(s => s.date),
                datasets: [{
                    label: 'Revenue',
                    data: data.daily_sales.map(s => s.revenue),
                    borderColor: '#6366f1',
                    backgroundColor: 'rgba(99, 102, 241, 0.1)',
                    tension: 0.4
                }]
            },
            options: {
                responsive: true,
                plugins: {
                    legend: {
                        position: 'top',
                    }
                }
            }
        });
        
    } catch (error) {
        console.error('Error loading analytics:', error);
    }
}

// Update profile settings
document.getElementById('profileForm')?.addEventListener('submit', async (e) => {
    e.preventDefault();
    
    const fullName = document.getElementById('profileFullName').value;
    const phone = document.getElementById('profilePhone').value;
    const oldPassword = document.getElementById('oldPassword').value;
    const newPassword = document.getElementById('newPassword').value;
    
    if (fullName || phone) {
        await fetch(`${API_BASE_URL}/users/profile`, {
            method: 'PUT',
            headers: {
                'Content-Type': 'application/json',
                'Authorization': `Bearer ${localStorage.getItem('access_token')}`
            },
            body: JSON.stringify({ full_name: fullName, phone })
        });
    }
    
    if (oldPassword && newPassword) {
        const response = await fetch(`${API_BASE_URL}/users/profile/change-password`, {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json',
                'Authorization': `Bearer ${localStorage.getItem('access_token')}`
            },
            body: JSON.stringify({ old_password: oldPassword, new_password: newPassword })
        });
        
        if (response.ok) {
            showToast('Password changed successfully', 'success');
        } else {
            const data = await response.json();
            showToast(data.error || 'Failed to change password', 'error');
        }
    }
    
    showToast('Profile updated successfully', 'success');
});

// Load current profile data
async function loadProfile() {
    try {
        const response = await fetch(`${API_BASE_URL}/users/profile`, {
            headers: {
                'Authorization': `Bearer ${localStorage.getItem('access_token')}`
            }
        });
        
        const profile = await response.json();
        document.getElementById('profileFullName').value = profile.full_name;
        document.getElementById('profilePhone').value = profile.phone;
        
    } catch (error) {
        console.error('Error loading profile:', error);
    }
}

// Initialize dashboard
document.addEventListener('DOMContentLoaded', () => {
    loadDashboard();
    loadProfile();
});