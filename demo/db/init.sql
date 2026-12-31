-- Two targets for the move, one database that the demo workflows write to. Every password here is made up.
CREATE ROLE n8n LOGIN PASSWORD 'demo-n8n-password';
CREATE DATABASE n8n OWNER n8n;
CREATE DATABASE n8n_unfixed OWNER n8n;
CREATE ROLE shop LOGIN PASSWORD 'demo-shop-password';
CREATE DATABASE shop OWNER shop;
\connect shop
SET ROLE shop;
CREATE TABLE orders (order_no text PRIMARY KEY, customer text NOT NULL, amount numeric NOT NULL);
