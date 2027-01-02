export type Me = {
  user_id: string;
  email: string;
  full_name: string;
  is_staff: boolean;
  roles: string[];
  permissions: string[];
  customer_id: string | null;
};

export type Page<T> = {
  data: T[];
  page: number;
  page_size: number;
  total: number;
};

export type Customer = {
  id: string;
  customer_number: string;
  full_name: string;
  email: string | null;
  phone: string | null;
  status: string;
};

export type Product = {
  id: string;
  sku: string;
  name: string;
  unit_type: "UNIT_BASED" | "WEIGHT_BASED" | "SERVICE";
  selling_price: string | null;
  price_per_gram: string | null;
  stock_on_hand_units: number | null;
  stock_on_hand_grams: string | null;
  duration_minutes: number | null;
  status: string;
  purchase_cost: string | null;
};

export type Category = {
  id: string;
  name: string;
  status: string;
};

export type Sale = {
  id: string;
  sale_number: string | null;
  customer_id: string;
  status: string;
  sale_type: string;
  subtotal: string;
  discount_total: string;
  total: string;
  currency_code: string;
  invoice_id: string | null;
  invoice_number: string | null;
  items: Array<{
    id: string;
    sku: string;
    name: string;
    quantity_units: number | null;
    quantity_grams: string | null;
    unit_price: string;
    line_total: string;
  }>;
  payments: Array<{
    id: string;
    method: string;
    amount: string;
    reconciliation_status: string;
  }>;
};

export type Invoice = {
  id: string;
  invoice_number: string;
  sale_id: string;
  customer_id: string;
  status: string;
  total_snapshot: string;
  currency_code: string;
  pdf_available: boolean;
  email_status: string | null;
};

export type FinancialReport = {
  period_type: string;
  label: string;
  timezone: string;
  local_start_date: string;
  local_end_date: string;
  sales_count: number;
  sales_gross: string;
  payments_total: string;
  refunds_total: string;
  expenses_total: string;
  net_operational: string;
  disclaimer: string;
  payments_by_method: Array<{ method: string; amount: string; count: number }>;
  expenses_by_category: Array<{ category: string; amount: string; count: number }>;
};

export type Expense = {
  id: string;
  amount: string;
  category: string;
  incurred_on: string;
  notes: string | null;
};

export type CartLine = {
  product: Product;
  quantity_units?: number;
  quantity_grams?: string;
};
