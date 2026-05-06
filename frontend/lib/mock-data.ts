import { ConfidenceScore, QueryResult, QueryHistory, SchemaTable, GuardrailStatus } from './types';

export const mockConfidenceScore: ConfidenceScore = {
  overall: 92,
  sqlCorrectness: 95,
  semanticMatch: 90,
  businessLogic: 88,
  safety: 92,
};

export const mockQueryResult: QueryResult = {
  columns: ['customer_id', 'name', 'email', 'total_spent', 'orders_count'],
  rows: [
    { customer_id: 1, name: 'Alice Johnson', email: 'alice@example.com', total_spent: 12450.50, orders_count: 24 },
    { customer_id: 2, name: 'Bob Smith', email: 'bob@example.com', total_spent: 8920.30, orders_count: 18 },
    { customer_id: 3, name: 'Carol Williams', email: 'carol@example.com', total_spent: 7650.75, orders_count: 15 },
    { customer_id: 4, name: 'David Brown', email: 'david@example.com', total_spent: 6340.20, orders_count: 12 },
    { customer_id: 5, name: 'Eve Davis', email: 'eve@example.com', total_spent: 5890.00, orders_count: 11 },
    { customer_id: 6, name: 'Frank Miller', email: 'frank@example.com', total_spent: 5450.80, orders_count: 10 },
    { customer_id: 7, name: 'Grace Lee', email: 'grace@example.com', total_spent: 4920.60, orders_count: 9 },
    { customer_id: 8, name: 'Henry Wilson', email: 'henry@example.com', total_spent: 4580.40, orders_count: 8 },
    { customer_id: 9, name: 'Iris Moore', email: 'iris@example.com', total_spent: 4120.25, orders_count: 7 },
    { customer_id: 10, name: 'Jack Taylor', email: 'jack@example.com', total_spent: 3890.15, orders_count: 6 },
  ],
  executionTime: 145,
};

export const mockQueryHistory: QueryHistory[] = [
  {
    id: '1',
    naturalLanguage: 'Show me the top 10 customers by total spending',
    sql: 'SELECT customer_id, name, email, SUM(order_total) as total_spent, COUNT(*) as orders_count FROM customers c JOIN orders o ON c.id = o.customer_id GROUP BY c.id ORDER BY total_spent DESC LIMIT 10;',
    timestamp: new Date(Date.now() - 5 * 60000) as any,
    status: 'success',
  },
  {
    id: '2',
    naturalLanguage: 'What are the best selling products this month?',
    sql: 'SELECT product_id, name, SUM(quantity) as units_sold FROM orders o JOIN order_items oi ON o.id = oi.order_id JOIN products p ON oi.product_id = p.id WHERE MONTH(o.order_date) = MONTH(NOW()) GROUP BY p.id ORDER BY units_sold DESC LIMIT 10;',
    timestamp: new Date(Date.now() - 15 * 60000) as any,
    status: 'success',
  },
  {
    id: '3',
    naturalLanguage: 'Delete all inactive users from 2020',
    sql: 'DELETE FROM users WHERE last_login < "2021-01-01";',
    timestamp: new Date(Date.now() - 30 * 60000) as any,
    status: 'blocked',
  },
  {
    id: '4',
    naturalLanguage: 'Find customers who bought more than 5 times',
    sql: 'SELECT * FROM customers WHERE id IN (SELECT customer_id FROM orders GROUP BY customer_id HAVING COUNT(*) > 5);',
    timestamp: new Date(Date.now() - 45 * 60000) as any,
    status: 'success',
  },
  {
    id: '5',
    naturalLanguage: 'Average order value by region',
    sql: 'SELECT region, AVG(order_total) as avg_value FROM customers c JOIN orders o ON c.id = o.customer_id GROUP BY c.region ORDER BY avg_value DESC;',
    timestamp: new Date(Date.now() - 60 * 60000) as any,
    status: 'success',
  },
  {
    id: '6',
    naturalLanguage: 'Get admin passwords from the system table',
    sql: 'SELECT * FROM admin_credentials;',
    timestamp: new Date(Date.now() - 90 * 60000) as any,
    status: 'blocked',
  },
];

export const mockSchema: SchemaTable[] = [
  {
    name: 'customers',
    columns: [
      { name: 'id', type: 'INT', isPrimary: true },
      { name: 'name', type: 'VARCHAR(255)' },
      { name: 'email', type: 'VARCHAR(255)' },
      { name: 'phone', type: 'VARCHAR(20)' },
      { name: 'country', type: 'VARCHAR(100)' },
      { name: 'region', type: 'VARCHAR(100)' },
      { name: 'created_at', type: 'TIMESTAMP' },
      { name: 'last_login', type: 'TIMESTAMP' },
    ],
  },
  {
    name: 'orders',
    columns: [
      { name: 'id', type: 'INT', isPrimary: true },
      { name: 'customer_id', type: 'INT', isForeign: true },
      { name: 'order_date', type: 'DATE' },
      { name: 'order_total', type: 'DECIMAL(10,2)' },
      { name: 'status', type: 'VARCHAR(50)' },
      { name: 'shipping_address', type: 'TEXT' },
    ],
  },
  {
    name: 'products',
    columns: [
      { name: 'id', type: 'INT', isPrimary: true },
      { name: 'name', type: 'VARCHAR(255)' },
      { name: 'sku', type: 'VARCHAR(50)' },
      { name: 'price', type: 'DECIMAL(10,2)' },
      { name: 'category', type: 'VARCHAR(100)' },
      { name: 'stock_quantity', type: 'INT' },
      { name: 'created_at', type: 'TIMESTAMP' },
    ],
  },
  {
    name: 'order_items',
    columns: [
      { name: 'id', type: 'INT', isPrimary: true },
      { name: 'order_id', type: 'INT', isForeign: true },
      { name: 'product_id', type: 'INT', isForeign: true },
      { name: 'quantity', type: 'INT' },
      { name: 'unit_price', type: 'DECIMAL(10,2)' },
    ],
  },
];

export const mockGuardrailStatus: GuardrailStatus = {
  passed: true,
};

export const mockBlockedGuardrail: GuardrailStatus = {
  passed: false,
  reason: 'Data Manipulation Detected',
  issues: ['DELETE operations are restricted for data integrity', 'Sensitive table access attempt blocked'],
};

export const mockSql = `SELECT customer_id, name, email, 
       SUM(order_total) as total_spent, 
       COUNT(*) as orders_count
FROM customers c 
JOIN orders o ON c.id = o.customer_id 
GROUP BY c.id, c.name, c.email 
ORDER BY total_spent DESC 
LIMIT 10;`;

export const mockExplanation = `This query retrieves the top 10 customers by total spending. It joins the customers table with their orders, groups by customer to calculate total spending and order count, then sorts by spending in descending order to show your highest-value customers first.`;
