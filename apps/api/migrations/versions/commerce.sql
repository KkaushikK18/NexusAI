CREATE SCHEMA commerce;
CREATE TABLE commerce.dataset_versions (workspace_id uuid PRIMARY KEY REFERENCES identity.workspaces,
 checksum text NOT NULL, seed bigint NOT NULL, size text NOT NULL);
GRANT USAGE ON SCHEMA commerce TO nexus_runtime;
CREATE TABLE commerce.departments (
 workspace_id uuid REFERENCES identity.workspaces, id integer, name text NOT NULL,
 PRIMARY KEY(workspace_id,id)
);
CREATE TABLE commerce.employees (
 workspace_id uuid REFERENCES identity.workspaces, id integer, department_id integer NOT NULL, name text NOT NULL,
 PRIMARY KEY(workspace_id,id),
 FOREIGN KEY(workspace_id,department_id) REFERENCES commerce.departments(workspace_id,id)
);
CREATE TABLE commerce.customers (
 workspace_id uuid REFERENCES identity.workspaces, id integer, name text NOT NULL,
 PRIMARY KEY(workspace_id,id)
);
CREATE TABLE commerce.categories (
 workspace_id uuid REFERENCES identity.workspaces, id integer, name text NOT NULL,
 PRIMARY KEY(workspace_id,id)
);
CREATE TABLE commerce.suppliers (
 workspace_id uuid REFERENCES identity.workspaces, id integer, name text NOT NULL,
 PRIMARY KEY(workspace_id,id)
);
CREATE TABLE commerce.warehouses (
 workspace_id uuid REFERENCES identity.workspaces, id integer, name text NOT NULL,
 PRIMARY KEY(workspace_id,id)
);
CREATE TABLE commerce.products (
 workspace_id uuid REFERENCES identity.workspaces, id integer, category_id integer NOT NULL, supplier_id integer NOT NULL, name text NOT NULL, price_cents integer NOT NULL CHECK(price_cents>0),
 PRIMARY KEY(workspace_id,id),
 FOREIGN KEY(workspace_id,category_id) REFERENCES commerce.categories(workspace_id,id),
 FOREIGN KEY(workspace_id,supplier_id) REFERENCES commerce.suppliers(workspace_id,id)
);
CREATE TABLE commerce.orders (
 workspace_id uuid REFERENCES identity.workspaces, id integer, customer_id integer NOT NULL, ordered_on date NOT NULL,
 PRIMARY KEY(workspace_id,id),
 FOREIGN KEY(workspace_id,customer_id) REFERENCES commerce.customers(workspace_id,id)
);
CREATE TABLE commerce.order_items (
 workspace_id uuid REFERENCES identity.workspaces, id integer, order_id integer NOT NULL, product_id integer NOT NULL, units integer NOT NULL CHECK(units>0), unit_cents integer NOT NULL CHECK(unit_cents>0),
 PRIMARY KEY(workspace_id,id),
 FOREIGN KEY(workspace_id,order_id) REFERENCES commerce.orders(workspace_id,id),
 FOREIGN KEY(workspace_id,product_id) REFERENCES commerce.products(workspace_id,id)
);
CREATE TABLE commerce.payments (
 workspace_id uuid REFERENCES identity.workspaces, id integer, order_id integer NOT NULL, amount_cents integer NOT NULL CHECK(amount_cents>0),
 PRIMARY KEY(workspace_id,id),
 FOREIGN KEY(workspace_id,order_id) REFERENCES commerce.orders(workspace_id,id)
);
CREATE TABLE commerce.shipments (
 workspace_id uuid REFERENCES identity.workspaces, id integer, order_id integer NOT NULL, warehouse_id integer NOT NULL, delivered_on date NOT NULL,
 PRIMARY KEY(workspace_id,id),
 FOREIGN KEY(workspace_id,order_id) REFERENCES commerce.orders(workspace_id,id),
 FOREIGN KEY(workspace_id,warehouse_id) REFERENCES commerce.warehouses(workspace_id,id)
);
CREATE TABLE commerce.refunds (
 workspace_id uuid REFERENCES identity.workspaces, id integer, order_id integer NOT NULL, amount_cents integer NOT NULL CHECK(amount_cents>0),
 PRIMARY KEY(workspace_id,id),
 FOREIGN KEY(workspace_id,order_id) REFERENCES commerce.orders(workspace_id,id)
);
CREATE TABLE commerce.inventory (
 workspace_id uuid REFERENCES identity.workspaces, id integer, warehouse_id integer NOT NULL, product_id integer NOT NULL, units integer NOT NULL CHECK(units>=0),
 PRIMARY KEY(workspace_id,id),
 FOREIGN KEY(workspace_id,warehouse_id) REFERENCES commerce.warehouses(workspace_id,id),
 FOREIGN KEY(workspace_id,product_id) REFERENCES commerce.products(workspace_id,id)
);
CREATE TABLE commerce.inventory_movements (
 workspace_id uuid REFERENCES identity.workspaces, id integer, warehouse_id integer NOT NULL, product_id integer NOT NULL, received_on date NOT NULL, expected_on date NOT NULL, units integer NOT NULL CHECK(units>0),
 PRIMARY KEY(workspace_id,id),
 FOREIGN KEY(workspace_id,warehouse_id) REFERENCES commerce.warehouses(workspace_id,id),
 FOREIGN KEY(workspace_id,product_id) REFERENCES commerce.products(workspace_id,id)
);
CREATE TABLE commerce.product_reviews (
 workspace_id uuid REFERENCES identity.workspaces, id integer, order_id integer NOT NULL, product_id integer NOT NULL, stars integer NOT NULL CHECK(stars BETWEEN 1 AND 5),
 PRIMARY KEY(workspace_id,id),
 FOREIGN KEY(workspace_id,order_id) REFERENCES commerce.orders(workspace_id,id),
 FOREIGN KEY(workspace_id,product_id) REFERENCES commerce.products(workspace_id,id)
);
CREATE TABLE commerce.support_tickets (
 workspace_id uuid REFERENCES identity.workspaces, id integer, order_id integer NOT NULL, department_id integer NOT NULL, reason text NOT NULL,
 PRIMARY KEY(workspace_id,id),
 FOREIGN KEY(workspace_id,order_id) REFERENCES commerce.orders(workspace_id,id),
 FOREIGN KEY(workspace_id,department_id) REFERENCES commerce.departments(workspace_id,id)
);
CREATE TABLE commerce.ticket_messages (
 workspace_id uuid REFERENCES identity.workspaces, id integer, ticket_id integer NOT NULL, content text NOT NULL,
 PRIMARY KEY(workspace_id,id),
 FOREIGN KEY(workspace_id,ticket_id) REFERENCES commerce.support_tickets(workspace_id,id)
);
CREATE TABLE commerce.marketing_campaigns (
 workspace_id uuid REFERENCES identity.workspaces, id integer, name text NOT NULL,
 PRIMARY KEY(workspace_id,id)
);
CREATE TABLE commerce.campaign_performance (
 workspace_id uuid REFERENCES identity.workspaces, id integer, campaign_id integer NOT NULL, period date NOT NULL, spend_cents integer NOT NULL, conversions integer NOT NULL,
 PRIMARY KEY(workspace_id,id),
 FOREIGN KEY(workspace_id,campaign_id) REFERENCES commerce.marketing_campaigns(workspace_id,id)
);
CREATE TABLE commerce.business_events (
 workspace_id uuid REFERENCES identity.workspaces, id integer, occurred_on date NOT NULL, description text NOT NULL,
 PRIMARY KEY(workspace_id,id)
);
CREATE TABLE commerce.action_items (
 workspace_id uuid REFERENCES identity.workspaces, id integer, department_id integer NOT NULL, description text NOT NULL, status text NOT NULL,
 PRIMARY KEY(workspace_id,id),
 FOREIGN KEY(workspace_id,department_id) REFERENCES commerce.departments(workspace_id,id)
);
CREATE INDEX orders_by_date ON commerce.orders(workspace_id,ordered_on);
CREATE VIEW commerce.monthly_sales WITH (security_barrier=true) AS
 SELECT o.workspace_id,date_trunc('month',o.ordered_on)::date AS month,count(*) AS orders,sum(p.amount_cents)::bigint AS gross_cents
 FROM commerce.orders o JOIN commerce.payments p ON (p.workspace_id,p.order_id)=(o.workspace_id,o.id)
 WHERE identity.allowed(o.workspace_id,'tools:execute_read') GROUP BY 1,2;
GRANT SELECT ON commerce.monthly_sales TO nexus_runtime;

