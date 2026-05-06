-- ═══════════════════════════════════════
-- NLQuery Seed Data
-- E-commerce sample database with realistic data
-- ═══════════════════════════════════════

-- Create database if not exists
CREATE DATABASE IF NOT EXISTS nlquery CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
USE nlquery;

-- ── Create read-only user ────────────
CREATE USER IF NOT EXISTS 'nlquery_readonly'@'%' IDENTIFIED BY 'readonly_secret_2024';
GRANT SELECT ON nlquery.* TO 'nlquery_readonly'@'%';

-- Create application user
CREATE USER IF NOT EXISTS 'nlquery_app'@'%' IDENTIFIED BY 'nlquery_secret_2024';
GRANT ALL PRIVILEGES ON nlquery.* TO 'nlquery_app'@'%';
FLUSH PRIVILEGES;

-- ═══════════════════════════════════════
-- TABLE: customers
-- ═══════════════════════════════════════
DROP TABLE IF EXISTS orders;
DROP TABLE IF EXISTS products;
DROP TABLE IF EXISTS customers;

CREATE TABLE customers (
    id INT AUTO_INCREMENT PRIMARY KEY,
    name VARCHAR(255) NOT NULL,
    email VARCHAR(255) NOT NULL UNIQUE,
    country VARCHAR(100) NOT NULL,
    signup_date DATE NOT NULL,
    tier ENUM('bronze', 'silver', 'gold', 'platinum') NOT NULL DEFAULT 'bronze',
    INDEX idx_country (country),
    INDEX idx_tier (tier),
    INDEX idx_signup_date (signup_date)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- ═══════════════════════════════════════
-- TABLE: products
-- ═══════════════════════════════════════
CREATE TABLE products (
    id INT AUTO_INCREMENT PRIMARY KEY,
    name VARCHAR(255) NOT NULL,
    category ENUM('Electronics', 'Clothing', 'Home & Garden', 'Sports', 'Books', 'Food & Beverage', 'Health', 'Toys', 'Automotive', 'Office') NOT NULL,
    price DECIMAL(10, 2) NOT NULL,
    stock_quantity INT NOT NULL DEFAULT 0,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    INDEX idx_category (category),
    INDEX idx_price (price)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- ═══════════════════════════════════════
-- TABLE: orders
-- ═══════════════════════════════════════
CREATE TABLE orders (
    id INT AUTO_INCREMENT PRIMARY KEY,
    customer_id INT NOT NULL,
    product_id INT NOT NULL,
    quantity INT NOT NULL DEFAULT 1,
    total_amount DECIMAL(10, 2) NOT NULL,
    status ENUM('pending', 'confirmed', 'shipped', 'delivered', 'cancelled', 'returned') NOT NULL DEFAULT 'pending',
    order_date DATE NOT NULL,
    shipped_date DATE,
    FOREIGN KEY (customer_id) REFERENCES customers(id) ON DELETE CASCADE,
    FOREIGN KEY (product_id) REFERENCES products(id) ON DELETE CASCADE,
    INDEX idx_customer_id (customer_id),
    INDEX idx_product_id (product_id),
    INDEX idx_status (status),
    INDEX idx_order_date (order_date),
    INDEX idx_shipped_date (shipped_date)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- ═══════════════════════════════════════
-- SEED: customers (500 rows)
-- ═══════════════════════════════════════
-- Using procedural generation with realistic data patterns

DELIMITER //

DROP PROCEDURE IF EXISTS seed_customers//
CREATE PROCEDURE seed_customers()
BEGIN
    DECLARE i INT DEFAULT 1;
    DECLARE first_names TEXT DEFAULT 'Emma,Liam,Olivia,Noah,Ava,Elijah,Sophia,James,Isabella,William,Mia,Benjamin,Charlotte,Lucas,Amelia,Henry,Harper,Alexander,Evelyn,Daniel,Abigail,Matthew,Emily,Jack,Elizabeth,Sebastian,Sofia,Owen,Avery,Ethan,Ella,Aiden,Scarlett,John,Grace,David,Chloe,Joseph,Victoria,Samuel,Riley,Carter,Aria,Luke,Lily,Andrew,Hannah,Gabriel,Addison,Anthony';
    DECLARE last_names TEXT DEFAULT 'Smith,Johnson,Williams,Brown,Jones,Garcia,Miller,Davis,Rodriguez,Martinez,Hernandez,Lopez,Gonzalez,Wilson,Anderson,Thomas,Taylor,Moore,Jackson,Martin,Lee,Perez,Thompson,White,Harris,Sanchez,Clark,Ramirez,Lewis,Robinson,Walker,Young,Allen,King,Wright,Scott,Torres,Nguyen,Hill,Flores,Green,Adams,Nelson,Baker,Hall,Rivera,Campbell,Mitchell,Carter,Roberts';
    DECLARE countries TEXT DEFAULT 'United States,United Kingdom,Canada,Germany,France,Australia,Japan,Brazil,India,Mexico,Spain,Italy,Netherlands,Sweden,Norway,South Korea,Singapore,Ireland,New Zealand,Switzerland';
    DECLARE tiers TEXT DEFAULT 'bronze,silver,gold,platinum';

    DECLARE v_first VARCHAR(50);
    DECLARE v_last VARCHAR(50);
    DECLARE v_country VARCHAR(100);
    DECLARE v_tier VARCHAR(20);
    DECLARE v_email VARCHAR(255);
    DECLARE v_signup DATE;

    WHILE i <= 500 DO
        SET v_first = TRIM(SUBSTRING_INDEX(SUBSTRING_INDEX(first_names, ',', 1 + (i % 50)), ',', -1));
        SET v_last = TRIM(SUBSTRING_INDEX(SUBSTRING_INDEX(last_names, ',', 1 + ((i * 7 + 3) % 50)), ',', -1));
        SET v_country = TRIM(SUBSTRING_INDEX(SUBSTRING_INDEX(countries, ',', 1 + (i % 20)), ',', -1));

        -- Weighted tier distribution: 40% bronze, 30% silver, 20% gold, 10% platinum
        SET v_tier = CASE
            WHEN (i % 10) < 4 THEN 'bronze'
            WHEN (i % 10) < 7 THEN 'silver'
            WHEN (i % 10) < 9 THEN 'gold'
            ELSE 'platinum'
        END;

        SET v_email = CONCAT(LOWER(v_first), '.', LOWER(v_last), i, '@example.com');
        SET v_signup = DATE_ADD('2021-01-01', INTERVAL FLOOR(RAND(i) * 1460) DAY);

        INSERT INTO customers (name, email, country, signup_date, tier)
        VALUES (CONCAT(v_first, ' ', v_last), v_email, v_country, v_signup, v_tier);

        SET i = i + 1;
    END WHILE;
END//

DELIMITER ;

CALL seed_customers();
DROP PROCEDURE IF EXISTS seed_customers;

-- ═══════════════════════════════════════
-- SEED: products (100 rows)
-- ═══════════════════════════════════════
DELIMITER //

DROP PROCEDURE IF EXISTS seed_products//
CREATE PROCEDURE seed_products()
BEGIN
    DECLARE i INT DEFAULT 1;
    DECLARE product_names TEXT DEFAULT 'Wireless Headphones,Smart Watch,Laptop Stand,USB-C Hub,Bluetooth Speaker,Mechanical Keyboard,Webcam HD,Monitor Arm,Desk Lamp,Cable Organizer,Running Shoes,Winter Jacket,Cotton T-Shirt,Denim Jeans,Sneakers,Rain Coat,Wool Sweater,Dress Shirt,Yoga Pants,Hiking Boots,Desk Chair,Floor Lamp,Coffee Maker,Bed Sheets,Throw Pillow,Wall Clock,Picture Frame,Bookshelf,Dining Table,Candle Set,Tennis Racket,Yoga Mat,Dumbbells,Bike Helmet,Jump Rope,Resistance Bands,Football,Basketball,Swim Goggles,Water Bottle,Python Cookbook,Design Patterns,Clean Code,Data Science,Machine Learning,Web Dev Guide,SQL Mastery,Cloud Computing,Docker Guide,AI Handbook,Green Tea,Protein Bars,Olive Oil,Dark Chocolate,Energy Drink,Vitamin C,Almond Butter,Organic Coffee,Honey,Trail Mix,Sunscreen,Face Mask,Hand Cream,Eye Drops,Sleep Aid,Toothbrush,Bandages,Thermometer,Pain Relief,Lip Balm,Board Game,Action Figure,Puzzle Set,LEGO Kit,Drone Mini,RC Car,Card Game,Stuffed Animal,Paint Set,Science Kit,Car Charger,Dash Cam,Air Freshener,Phone Mount,Floor Mats,Seat Cover,Sun Shade,Tool Kit,Jump Starter,Tire Gauge,Desk Pad,Sticky Notes,Stapler,Binder Clips,Whiteboard,File Cabinet,Printer Paper,Pen Set,Calculator,Planner';
    DECLARE categories TEXT DEFAULT 'Electronics,Clothing,Home & Garden,Sports,Books,Food & Beverage,Health,Toys,Automotive,Office';

    DECLARE v_name VARCHAR(255);
    DECLARE v_category VARCHAR(50);
    DECLARE v_price DECIMAL(10,2);
    DECLARE v_stock INT;
    DECLARE v_created TIMESTAMP;

    WHILE i <= 100 DO
        SET v_name = TRIM(SUBSTRING_INDEX(SUBSTRING_INDEX(product_names, ',', i), ',', -1));
        SET v_category = TRIM(SUBSTRING_INDEX(SUBSTRING_INDEX(categories, ',', 1 + ((i - 1) / 10)), ',', -1));

        -- Varied pricing by category
        SET v_price = CASE
            WHEN v_category = 'Electronics' THEN 29.99 + (RAND(i * 31) * 270)
            WHEN v_category = 'Clothing' THEN 19.99 + (RAND(i * 37) * 130)
            WHEN v_category = 'Books' THEN 9.99 + (RAND(i * 41) * 40)
            WHEN v_category = 'Food & Beverage' THEN 4.99 + (RAND(i * 43) * 25)
            ELSE 14.99 + (RAND(i * 47) * 85)
        END;
        SET v_price = ROUND(v_price, 2);

        SET v_stock = FLOOR(10 + RAND(i * 53) * 490);
        SET v_created = DATE_ADD('2022-01-01', INTERVAL FLOOR(RAND(i * 59) * 1095) DAY);

        INSERT INTO products (name, category, price, stock_quantity, created_at)
        VALUES (v_name, v_category, v_price, v_stock, v_created);

        SET i = i + 1;
    END WHILE;
END//

DELIMITER ;

CALL seed_products();
DROP PROCEDURE IF EXISTS seed_products;

-- ═══════════════════════════════════════
-- SEED: orders (2000 rows)
-- ═══════════════════════════════════════
DELIMITER //

DROP PROCEDURE IF EXISTS seed_orders//
CREATE PROCEDURE seed_orders()
BEGIN
    DECLARE i INT DEFAULT 1;
    DECLARE v_customer_id INT;
    DECLARE v_product_id INT;
    DECLARE v_quantity INT;
    DECLARE v_price DECIMAL(10,2);
    DECLARE v_total DECIMAL(10,2);
    DECLARE v_status VARCHAR(20);
    DECLARE v_order_date DATE;
    DECLARE v_shipped_date DATE;

    WHILE i <= 2000 DO
        -- Random customer (1-500) with bias toward lower IDs (more active customers)
        SET v_customer_id = LEAST(500, GREATEST(1, FLOOR(1 + POW(RAND(i * 61), 1.5) * 500)));
        -- Random product (1-100)
        SET v_product_id = FLOOR(1 + RAND(i * 67) * 100);
        -- Quantity 1-5, mostly 1-2
        SET v_quantity = LEAST(5, GREATEST(1, FLOOR(1 + POW(RAND(i * 71), 2) * 5)));

        -- Get product price
        SELECT price INTO v_price FROM products WHERE id = v_product_id;
        IF v_price IS NULL THEN
            SET v_price = 29.99;
        END IF;
        SET v_total = ROUND(v_price * v_quantity, 2);

        -- Weighted status distribution
        SET v_status = CASE
            WHEN (i % 100) < 5 THEN 'pending'
            WHEN (i % 100) < 15 THEN 'confirmed'
            WHEN (i % 100) < 25 THEN 'shipped'
            WHEN (i % 100) < 80 THEN 'delivered'
            WHEN (i % 100) < 92 THEN 'cancelled'
            ELSE 'returned'
        END;

        -- Order dates spread across 2023-2025
        SET v_order_date = DATE_ADD('2023-01-01', INTERVAL FLOOR(RAND(i * 73) * 910) DAY);

        -- Shipped date: 1-7 days after order for shipped/delivered, NULL for others
        IF v_status IN ('shipped', 'delivered') THEN
            SET v_shipped_date = DATE_ADD(v_order_date, INTERVAL FLOOR(1 + RAND(i * 79) * 7) DAY);
        ELSE
            SET v_shipped_date = NULL;
        END IF;

        INSERT INTO orders (customer_id, product_id, quantity, total_amount, status, order_date, shipped_date)
        VALUES (v_customer_id, v_product_id, v_quantity, v_total, v_status, v_order_date, v_shipped_date);

        SET i = i + 1;
    END WHILE;
END//

DELIMITER ;

CALL seed_orders();
DROP PROCEDURE IF EXISTS seed_orders;

-- ═══════════════════════════════════════
-- Verification
-- ═══════════════════════════════════════
SELECT 'customers' AS table_name, COUNT(*) AS row_count FROM customers
UNION ALL
SELECT 'products', COUNT(*) FROM products
UNION ALL
SELECT 'orders', COUNT(*) FROM orders;
