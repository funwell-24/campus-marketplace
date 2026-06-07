-- Create Database
CREATE DATABASE IF NOT EXISTS campus_marketplace;
USE campus_marketplace;

-- Users Table
CREATE TABLE users (
    id INT PRIMARY KEY AUTO_INCREMENT,
    full_name VARCHAR(100) NOT NULL,
    username VARCHAR(50) UNIQUE NOT NULL,
    email VARCHAR(100) UNIQUE NOT NULL,
    phone VARCHAR(15) NOT NULL,
    password_hash VARCHAR(255) NOT NULL,
    university VARCHAR(100) NOT NULL,
    campus VARCHAR(100) NOT NULL,
    student_id VARCHAR(50),
    profile_photo VARCHAR(255),
    is_verified BOOLEAN DEFAULT FALSE,
    is_admin BOOLEAN DEFAULT FALSE,
    is_banned BOOLEAN DEFAULT FALSE,
    rating DECIMAL(3,2) DEFAULT 0,
    total_sales INT DEFAULT 0,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    last_login TIMESTAMP NULL,
    INDEX idx_university (university),
    INDEX idx_verified (is_verified)
);

-- Products Table (Fixed Version)
CREATE TABLE products (
    id INT PRIMARY KEY AUTO_INCREMENT,
    seller_id INT NOT NULL,
    title VARCHAR(200) NOT NULL,
    description TEXT,
    category VARCHAR(50) NOT NULL,
    product_condition ENUM('new', 'used', 'refurbished') DEFAULT 'used',
    price DECIMAL(10,2) NOT NULL,
    is_negotiable BOOLEAN DEFAULT FALSE,
    university VARCHAR(100) NOT NULL,
    location VARCHAR(200),
    delivery_option ENUM('pickup', 'delivery', 'both') DEFAULT 'pickup',
    product_status ENUM('active', 'sold', 'pending', 'rejected') DEFAULT 'pending',
    views INT DEFAULT 0,
    clicks INT DEFAULT 0,
    favorites INT DEFAULT 0,
    is_featured BOOLEAN DEFAULT FALSE,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,

    FOREIGN KEY (seller_id) REFERENCES users(id) ON DELETE CASCADE,

    INDEX idx_category (category),
    INDEX idx_university (university),
    INDEX idx_status (product_status),

    FULLTEXT INDEX idx_search (title, description)
) ENGINE=InnoDB;
-- Product Images Table
CREATE TABLE product_images (
    id INT PRIMARY KEY AUTO_INCREMENT,
    product_id INT NOT NULL,
    image_url VARCHAR(255) NOT NULL,
    is_primary BOOLEAN DEFAULT FALSE,
    FOREIGN KEY (product_id) REFERENCES products(id) ON DELETE CASCADE,
    INDEX idx_product (product_id)
);

-- Wishlist Table
CREATE TABLE wishlist (
    id INT PRIMARY KEY AUTO_INCREMENT,
    user_id INT NOT NULL,
    product_id INT NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
    FOREIGN KEY (product_id) REFERENCES products(id) ON DELETE CASCADE,
    UNIQUE KEY unique_wishlist (user_id, product_id)
);

-- Reviews Table
CREATE TABLE reviews (
    id INT PRIMARY KEY AUTO_INCREMENT,
    product_id INT NOT NULL,
    reviewer_id INT NOT NULL,
    seller_id INT NOT NULL,
    rating INT CHECK (rating >= 1 AND rating <= 5),
    comment TEXT,
    product_quality INT,
    seller_communication INT,
    delivery_experience INT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (product_id) REFERENCES products(id) ON DELETE CASCADE,
    FOREIGN KEY (reviewer_id) REFERENCES users(id),
    FOREIGN KEY (seller_id) REFERENCES users(id),
    INDEX idx_product (product_id),
    INDEX idx_seller (seller_id)
);

-- Orders Table
CREATE TABLE orders (
    id INT PRIMARY KEY AUTO_INCREMENT,
    product_id INT NOT NULL,
    buyer_id INT NOT NULL,
    seller_id INT NOT NULL,
    amount DECIMAL(10,2) NOT NULL,
    order_status ENUM('pending', 'paid', 'shipped', 'delivered', 'cancelled') DEFAULT 'pending',
    payment_method VARCHAR(50),
    payment_id VARCHAR(100),
    delivery_address TEXT,
    tracking_number VARCHAR(100),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    FOREIGN KEY (product_id) REFERENCES products(id),
    FOREIGN KEY (buyer_id) REFERENCES users(id),
    FOREIGN KEY (seller_id) REFERENCES users(id),
    INDEX idx_status (order_status),
    INDEX idx_buyer (buyer_id),
    INDEX idx_seller (seller_id)
);

-- Messages Table
CREATE TABLE messages (
    id INT PRIMARY KEY AUTO_INCREMENT,
    sender_id INT NOT NULL,
    receiver_id INT NOT NULL,
    product_id INT,
    message TEXT NOT NULL,
    image_url VARCHAR(255),
    is_read BOOLEAN DEFAULT FALSE,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (sender_id) REFERENCES users(id),
    FOREIGN KEY (receiver_id) REFERENCES users(id),
    FOREIGN KEY (product_id) REFERENCES products(id),
    INDEX idx_conversation (sender_id, receiver_id),
    INDEX idx_product (product_id)
);

-- Reports Table
CREATE TABLE reports (
    id INT PRIMARY KEY AUTO_INCREMENT,
    reporter_id INT NOT NULL,
    reported_user_id INT,
    reported_product_id INT,
    reason VARCHAR(255) NOT NULL,
    description TEXT,
    report_status ENUM('pending', 'resolved', 'dismissed') DEFAULT 'pending',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (reporter_id) REFERENCES users(id),
    FOREIGN KEY (reported_user_id) REFERENCES users(id),
    FOREIGN KEY (reported_product_id) REFERENCES products(id),
    INDEX idx_status (report_status)
);

-- Notifications Table
CREATE TABLE notifications (
    id INT PRIMARY KEY AUTO_INCREMENT,
    user_id INT NOT NULL,
    title VARCHAR(255) NOT NULL,
    message TEXT,
    notification_type VARCHAR(50),
    is_read BOOLEAN DEFAULT FALSE,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (user_id) REFERENCES users(id),
    INDEX idx_user_unread (user_id, is_read)
);

-- Categories Table
CREATE TABLE categories (
    id INT PRIMARY KEY AUTO_INCREMENT,
    name VARCHAR(50) UNIQUE NOT NULL,
    icon VARCHAR(50),
    parent_id INT NULL,
    FOREIGN KEY (parent_id) REFERENCES categories(id),
    INDEX idx_parent (parent_id)
);

-- Insert Main Categories
INSERT INTO categories (name, icon) VALUES
('Electronics', '📱'),
('Furniture', '🛋️'),
('Hostel Essentials', '🏠'),
('Books', '📚'),
('Clothing', '👕'),
('Appliances', '🔌'),
('Others', '📦');

-- Insert Subcategories for Electronics
INSERT INTO categories (name, icon, parent_id) VALUES
('TVs', '📺', 1),
('Woofers', '🔊', 1),
('Radios', '📻', 1),
('Laptops', '💻', 1),
('Phones', '📱', 1),
('Printers', '🖨️', 1),
('Monitors', '🖥️', 1);

-- Insert Subcategories for Furniture
INSERT INTO categories (name, icon, parent_id) VALUES
('Beds', '🛏️', 2),
('Mattresses', '🛌', 2),
('Chairs', '🪑', 2),
('Tables', '🪑', 2),
('Wardrobes', '🚪', 2),
('Shelves', '📚', 2);

-- Insert Subcategories for Hostel Essentials
INSERT INTO categories (name, icon, parent_id) VALUES
('Buckets', '🪣', 3),
('Basins', '🧺', 3),
('Mosquito Nets', '🦟', 3),
('Gas Cookers', '🍳', 3);

-- Insert Subcategories for Books
INSERT INTO categories (name, icon, parent_id) VALUES
('Textbooks', '📖', 4),
('Novels', '📕', 4),
('Past Papers', '📝', 4);

-- Insert Subcategories for Clothing
INSERT INTO categories (name, icon, parent_id) VALUES
('Jackets', '🧥', 5),
('Hoodies', '👕', 5),
('Shoes', '👟', 5);

-- Insert Subcategories for Appliances
INSERT INTO categories (name, icon, parent_id) VALUES
('Kettles', '🫖', 6),
('Irons', '👕', 6),
('Blenders', '🥤', 6),
('Cookers', '🍳', 6);

-- Create a stored procedure for search functionality
DELIMITER //
CREATE PROCEDURE search_products(
    IN search_term VARCHAR(255),
    IN category_filter VARCHAR(50),
    IN uni_filter VARCHAR(100),
    IN min_price DECIMAL(10,2),
    IN max_price DECIMAL(10,2)
)
BEGIN
    SELECT p.*, u.username, u.rating as seller_rating,
           (SELECT image_url FROM product_images WHERE product_id = p.id AND is_primary = TRUE LIMIT 1) as primary_image
    FROM products p
    JOIN users u ON p.seller_id = u.id
    WHERE p.product_status = 'active'
      AND (search_term IS NULL OR p.title LIKE CONCAT('%', search_term, '%') OR p.description LIKE CONCAT('%', search_term, '%'))
      AND (category_filter IS NULL OR p.category = category_filter)
      AND (uni_filter IS NULL OR p.university = uni_filter)
      AND (min_price IS NULL OR p.price >= min_price)
      AND (max_price IS NULL OR p.price <= max_price)
    ORDER BY p.created_at DESC;
END //
DELIMITER ;

-- Insert sample data for testing
INSERT INTO users (full_name, username, email, phone, password_hash, university, campus, is_verified, is_admin) VALUES
('John Doe', 'johndoe', 'john@example.com', '0712345678', 'hash123', 'Chuka University', 'Main Campus', TRUE, FALSE),
('Admin User', 'admin', 'admin@campusmarket.com', '0723456789', 'hash123', 'Chuka University', 'Main Campus', TRUE, TRUE);

-- Insert sample products
INSERT INTO products (seller_id, title, description, category, product_condition, price, is_negotiable, university, location, delivery_option, product_status) VALUES
(1, 'HP Laptop', 'Good condition laptop for students', 'Laptops', 'used', 25000.00, TRUE, 'Chuka University', 'Hostel Block A', 'both', 'active'),
(1, 'Biology Textbook', 'Form 1-4 Biology textbook', 'Textbooks', 'used', 500.00, TRUE, 'Chuka University', 'Library', 'pickup', 'active');

-- Insert sample images
INSERT INTO product_images (product_id, image_url, is_primary) VALUES
(1, 'https://via.placeholder.com/400', TRUE),
(2, 'https://via.placeholder.com/400', TRUE);