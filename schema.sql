CREATE DATABASE IF NOT EXISTS inventory_db CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
USE inventory_db;

CREATE TABLE rooms (
    id INT AUTO_INCREMENT PRIMARY KEY,
    name VARCHAR(100) NOT NULL,
    UNIQUE KEY uq_room_name (name)
);

CREATE TABLE storage_locations (
    id INT AUTO_INCREMENT PRIMARY KEY,
    room_id INT NOT NULL,
    name VARCHAR(100) NOT NULL,
    location_type VARCHAR(50),
    FOREIGN KEY (room_id) REFERENCES rooms(id) ON DELETE CASCADE,
    UNIQUE KEY uq_location_in_room (room_id, name)
);

CREATE TABLE items (
    id INT AUTO_INCREMENT PRIMARY KEY,
    storage_location_id INT NOT NULL,
    name VARCHAR(200) NOT NULL,
    photo_path VARCHAR(500) DEFAULT NULL,
    status ENUM('в наличии', 'отдано') DEFAULT 'в наличии',
    comment TEXT,
    quantity INT DEFAULT 1,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    FOREIGN KEY (storage_location_id) REFERENCES storage_locations(id) ON DELETE CASCADE,
    FULLTEXT KEY ft_items_name (name)
);
