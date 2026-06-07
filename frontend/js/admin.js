// Check if user is admin
function checkAdminAccess() {
    if (!currentUser || !currentUser.is_admin) {
        window.location.href = '/';
        return false;
    }
    return true;
}

// Load admin dashboard
async function loadAdminDashboard() {
    if (!checkAdminAccess()) return;
    
    await loadAdminStats();
    await loadUsers();
    await loadPendingProducts();
    await loadReports();
}

// Load admin statistics
async function loadAdminStats() {
    try {
        const response = await fetch(`${API_BASE_URL}/admin/dashboard/stats`, {
            headers: {
                'Authorization': `Bearer ${localStorage.getItem('access_token')}`
            }
        });
        
        const stats = await response.json();
        const statsContainer = document.getElementById('adminStats');
        
        statsContainer.innerHTML = `
            <div class="stat-card">
                <div class="stat-info">
                    <h3>Total Users</h3>
                    <div class="number">${stats.users.total}</div>
                </div>
                <div class="stat-icon"><i class="fas fa-users"></i></div>
            </div>
            <div class="stat-card">
                <div class="stat-info">
                    <h3>Verified Users</h3>
                    <div class="number">${stats.users.verified}</div>
                </div>
                <div class="stat-icon"><i class="fas fa-check-circle"></i></div>
            </div>
            <div class="stat-card">
                <div class="stat-info">
                    <h3>Active Products</h3>
                    <div class="number">${stats.products.active}</div>
                </div>
                <div class="stat-icon"><i class="fas fa-box"></i></div>
            </div>
            <div class="stat-card">
                <div class="stat-info">
                    <h3>Total Revenue</h3>
                    <div class="number">KSh ${stats.orders.revenue.toLocaleString()}</div>
                </div>
                <div class="stat-icon"><i class="fas fa-money-bill"></i></div>
            </div>
            <div class="stat-card">
                <div class="stat-info">
                    <h3>Pending Products</h3>
                    <div class="number">${stats.products.pending}</div>
                </div>
                <div class="stat-icon"><i class="fas fa-clock"></i></div>
            </div>
            <div class="stat-card">
                <div class="stat-info">
                    <h3>Pending Reports</h3>
                    <div class="number">${stats.pending_reports}</div>
                </div>
                <div class="stat-icon"><i class="fas fa-flag"></i></div>
            </div>
        `;
        
    } catch (error) {
        console.error('Error loading admin stats:', error);
    }
}

// Load users
async function loadUsers(search = '') {
    try {
        const url = search ? `${API_BASE_URL}/admin/users?search=${search}` : `${API_BASE_URL}/admin/users`;
        const response = await fetch(url, {
            headers: {
                'Authorization': `Bearer ${localStorage.getItem('access_token')}`
            }
        });
        
        const data = await response.json();
        const usersList = document.getElementById('usersList');
        
        usersList.innerHTML = `
            <table style="width: 100%; background: white; border-radius: 8px; overflow: hidden;">
                <thead style="background: var(--gray-100);">
                    <tr><th>ID</th><th>Name</th><th>Email</th><th>University</th><th>Verified</th><th>Status</th><th>Actions</th></tr>
                </thead>
                <tbody>
                    ${data.users.map(user => `
                        <tr>
                            <td>${user.id}</td>
                            <td>${escapeHtml(user.full_name)}</td>
                            <td>${user.email}</td>
                            <td>${user.university}</td>
                            <td>${user.is_verified ? '✅' : '❌'}</td>
                            <td>${user.is_banned ? 'Banned' : 'Active'}</td>
                            <td>
                                ${!user.is_verified ? `<button class="btn-primary" onclick="verifyUser(${user.id})">Verify</button>` : ''}
                                ${!user.is_banned ? `<button class="btn-danger" onclick="banUser(${user.id})">Ban</button>` : `<button class="btn-primary" onclick="unbanUser(${user.id})">Unban</button>`}
                            </td>
                        </tr>
                    `).join('')}
                </tbody>
            </table>
        `;
        
    } catch (error) {
        console.error('Error loading users:', error);
    }
}

// Verify user
async function verifyUser(userId) {
    try {
        const response = await fetch(`${API_BASE_URL}/admin/users/${userId}/verify`, {
            method: 'POST',
            headers: {
                'Authorization': `Bearer ${localStorage.getItem('access_token')}`
            }
        });
        
        if (response.ok) {
            showToast('User verified successfully', 'success');
            loadUsers();
        }
    } catch (error) {
        console.error('Error verifying user:', error);
    }
}

// Ban user
async function banUser(userId) {
    const reason = prompt('Enter ban reason:');
    if (!reason) return;
    
    try {
        const response = await fetch(`${API_BASE_URL}/admin/users/${userId}/ban`, {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json',
                'Authorization': `Bearer ${localStorage.getItem('access_token')}`
            },
            body: JSON.stringify({ reason })
        });
        
        if (response.ok) {
            showToast('User banned successfully', 'success');
            loadUsers();
        }
    } catch (error) {
        console.error('Error banning user:', error);
    }
}

// Unban user
async function unbanUser(userId) {
    try {
        const response = await fetch(`${API_BASE_URL}/admin/users/${userId}/unban`, {
            method: 'POST',
            headers: {
                'Authorization': `Bearer ${localStorage.getItem('access_token')}`
            }
        });
        
        if (response.ok) {
            showToast('User unbanned successfully', 'success');
            loadUsers();
        }
    } catch (error) {
        console.error('Error unbanning user:', error);
    }
}

// Load pending products
async function loadPendingProducts() {
    try {
        const response = await fetch(`${API_BASE_URL}/admin/products/pending`, {
            headers: {
                'Authorization': `Bearer ${localStorage.getItem('access_token')}`
            }
        });
        
        const data = await response.json();
        const productsList = document.getElementById('pendingProductsList');
        
        if (data.products.length === 0) {
            productsList.innerHTML = '<p>No pending products.</p>';
            return;
        }
        
        productsList.innerHTML = `
            <div class="products-grid">
                ${data.products.map(product => `
                    <div class="product-card">
                        <div class="product-image">
                            <img src="${product.primary_image || 'https://via.placeholder.com/400'}" alt="${product.title}">
                        </div>
                        <div class="product-info">
                            <div class="product-title">${escapeHtml(product.title)}</div>
                            <div class="product-price">${formatPrice(product.price)}</div>
                            <p><strong>Seller:</strong> ${escapeHtml(product.full_name)}</p>
                            <p><strong>University:</strong> ${product.university}</p>
                            <div style="margin-top: 0.5rem;">
                                <button class="btn-primary" onclick="approveProduct(${product.id})">Approve</button>
                                <button class="btn-danger" onclick="rejectProduct(${product.id})">Reject</button>
                            </div>
                        </div>
                    </div>
                `).join('')}
            </div>
        `;
        
    } catch (error) {
        console.error('Error loading pending products:', error);
    }
}

// Approve product
async function approveProduct(productId) {
    try {
        const response = await fetch(`${API_BASE_URL}/admin/products/${productId}/approve`, {
            method: 'POST',
            headers: {
                'Authorization': `Bearer ${localStorage.getItem('access_token')}`
            }
        });
        
        if (response.ok) {
            showToast('Product approved', 'success');
            loadPendingProducts();
            loadAdminStats();
        }
    } catch (error) {
        console.error('Error approving product:', error);
    }
}

// Reject product
async function rejectProduct(productId) {
    const reason = prompt('Enter rejection reason:');
    if (!reason) return;
    
    try {
        const response = await fetch(`${API_BASE_URL}/admin/products/${productId}/reject`, {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json',
                'Authorization': `Bearer ${localStorage.getItem('access_token')}`
            },
            body: JSON.stringify({ reason })
        });
        
        if (response.ok) {
            showToast('Product rejected', 'success');
            loadPendingProducts();
        }
    } catch (error) {
        console.error('Error rejecting product:', error);
    }
}

// Load reports
async function loadReports() {
    try {
        const response = await fetch(`${API_BASE_URL}/admin/reports`, {
            headers: {
                'Authorization': `Bearer ${localStorage.getItem('access_token')}`
            }
        });
        
        const reports = await response.json();
        const reportsList = document.getElementById('reportsList');
        
        if (reports.length === 0) {
            reportsList.innerHTML = '<p>No pending reports.</p>';
            return;
        }
        
        reportsList.innerHTML = reports.map(report => `
            <div class="stat-card">
                <p><strong>Reported by:</strong> ${escapeHtml(report.reporter_name)}</p>
                <p><strong>Reason:</strong> ${report.reason}</p>
                <p><strong>Description:</strong> ${report.description || 'No description'}</p>
                ${report.product_title ? `<p><strong>Product:</strong> ${escapeHtml(report.product_title)}</p>` : ''}
                <button class="btn-primary" onclick="resolveReport(${report.id})">Resolve</button>
            </div>
        `).join('');
        
    } catch (error) {
        console.error('Error loading reports:', error);
    }
}

// Resolve report
async function resolveReport(reportId) {
    try {
        const response = await fetch(`${API_BASE_URL}/admin/reports/${reportId}/resolve`, {
            method: 'POST',
            headers: {
                'Authorization': `Bearer ${localStorage.getItem('access_token')}`
            }
        });
        
        if (response.ok) {
            showToast('Report resolved', 'success');
            loadReports();
            loadAdminStats();
        }
    } catch (error) {
        console.error('Error resolving report:', error);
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
        
        const ctx = document.getElementById('adminChart').getContext('2d');
        new Chart(ctx, {
            type: 'line',
            data: {
                labels: data.daily_sales.map(s => s.date),
                datasets: [
                    {
                        label: 'Orders',
                        data: data.daily_sales.map(s => s.orders),
                        borderColor: '#6366f1',
                        backgroundColor: 'rgba(99, 102, 241, 0.1)',
                        yAxisID: 'y'
                    },
                    {
                        label: 'Revenue (KSh)',
                        data: data.daily_sales.map(s => s.revenue),
                        borderColor: '#10b981',
                        backgroundColor: 'rgba(16, 185, 129, 0.1)',
                        yAxisID: 'y1'
                    }
                ]
            },
            options: {
                responsive: true,
                interaction: { mode: 'index', intersect: false },
                scales: {
                    y: { title: { display: true, text: 'Number of Orders' } },
                    y1: { position: 'right', title: { display: true, text: 'Revenue (KSh)' } }
                }
            }
        });
        
    } catch (error) {
        console.error('Error loading analytics:', error);
    }
}

// Load settings
async function loadSettings() {
    try {
        const response = await fetch(`${API_BASE_URL}/admin/settings`, {
            headers: {
                'Authorization': `Bearer ${localStorage.getItem('access_token')}`
            }
        });
        
        const settings = await response.json();
        
        document.getElementById('commissionRate').value = settings.commission_rate;
        document.getElementById('featuredPrice').value = settings.featured_listing_price;
        document.getElementById('contactEmail').value = settings.contact_email;
        document.getElementById('contactPhone').value = settings.contact_phone;
        
    } catch (error) {
        console.error('Error loading settings:', error);
    }
}

// Save settings
document.getElementById('settingsForm')?.addEventListener('submit', async (e) => {
    e.preventDefault();
    
    const settings = {
        commission_rate: document.getElementById('commissionRate').value,
        featured_listing_price: document.getElementById('featuredPrice').value,
        contact_email: document.getElementById('contactEmail').value,
        contact_phone: document.getElementById('contactPhone').value
    };
    
    try {
        const response = await fetch(`${API_BASE_URL}/admin/settings`, {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json',
                'Authorization': `Bearer ${localStorage.getItem('access_token')}`
            },
            body: JSON.stringify(settings)
        });
        
        if (response.ok) {
            showToast('Settings saved successfully', 'success');
        }
    } catch (error) {
        console.error('Error saving settings:', error);
    }
});

// Search users
document.getElementById('searchUsers')?.addEventListener('input', (e) => {
    loadUsers(e.target.value);
});

// Switch tabs
function switchTab(tab) {
    document.querySelectorAll('.tab-content').forEach(content => {
        content.style.display = 'none';
    });
    document.getElementById(`${tab}Tab`).style.display = 'block';
    
    if (tab === 'analytics') {
        loadAnalytics();
    } else if (tab === 'settings') {
        loadSettings();
    }
}

// Initialize admin panel
document.addEventListener('DOMContentLoaded', () => {
    loadAdminDashboard();
});