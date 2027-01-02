import {
  Alert,
  Box,
  Button,
  Divider,
  MenuItem,
  Stack,
  TextField,
  Typography,
} from "@mui/material";
import { useEffect, useMemo, useState } from "react";
import { Link as RouterLink } from "react-router-dom";

import { ApiError, apiRequest, newIdempotencyKey } from "../api/client";
import type { CartLine, Customer, Page, Product, Sale } from "../api/types";
import { useAuth } from "../auth/AuthContext";

function money(n: number): string {
  return n.toFixed(2);
}

export function PosPage() {
  const { hasPermission } = useAuth();
  const [customers, setCustomers] = useState<Customer[]>([]);
  const [products, setProducts] = useState<Product[]>([]);
  const [customerId, setCustomerId] = useState("");
  const [cart, setCart] = useState<CartLine[]>([]);
  const [paymentMethod, setPaymentMethod] = useState("CASH");
  const [cardRef, setCardRef] = useState("");
  const [message, setMessage] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [lastSale, setLastSale] = useState<Sale | null>(null);

  useEffect(() => {
    void (async () => {
      try {
        const [c, p, s] = await Promise.all([
          apiRequest<Page<Customer>>("/v1/customers?page_size=100"),
          apiRequest<Page<Product>>("/v1/products?status=ACTIVE&page_size=100"),
          apiRequest<Page<Product>>("/v1/services?page_size=100"),
        ]);
        setCustomers(c.data);
        const merged = [...p.data];
        for (const svc of s.data) {
          if (!merged.some((item) => item.id === svc.id)) merged.push(svc);
        }
        setProducts(merged);
        if (c.data[0]) setCustomerId(c.data[0].id);
      } catch (err) {
        setError(err instanceof ApiError ? err.message : "Failed to load POS data");
      }
    })();
  }, []);

  const total = useMemo(() => {
    return cart.reduce((sum, line) => {
      if (line.quantity_units != null && line.product.selling_price) {
        return sum + Number(line.product.selling_price) * line.quantity_units;
      }
      if (line.quantity_grams != null && line.product.price_per_gram) {
        return sum + Number(line.product.price_per_gram) * Number(line.quantity_grams);
      }
      return sum;
    }, 0);
  }, [cart]);

  function addProduct(product: Product) {
    setCart((prev) => {
      if (product.unit_type === "WEIGHT_BASED") {
        return [...prev, { product, quantity_grams: "10.000" }];
      }
      const existing = prev.find(
        (line) => line.product.id === product.id && line.quantity_units != null,
      );
      if (!existing) return [...prev, { product, quantity_units: 1 }];
      return prev.map((line) =>
        line === existing
          ? { ...line, quantity_units: (line.quantity_units ?? 0) + 1 }
          : line,
      );
    });
  }

  async function finalize() {
    if (!customerId || cart.length === 0) return;
    setBusy(true);
    setError(null);
    setMessage(null);
    try {
      const amount = money(total);
      const sale = await apiRequest<Sale>("/v1/sales/finalize", {
        body: {
          customer_id: customerId,
          lines: cart.map((line) =>
            line.quantity_units != null
              ? { product_id: line.product.id, quantity_units: line.quantity_units }
              : { product_id: line.product.id, quantity_grams: line.quantity_grams },
          ),
          payments: [
            {
              method: paymentMethod,
              amount,
              ...(paymentMethod === "CARD_TERMINAL"
                ? { external_reference: cardRef || "TERM-LOCAL" }
                : {}),
            },
          ],
        },
        idempotencyKey: newIdempotencyKey(),
      });
      setLastSale(sale);
      setCart([]);
      setMessage(`Sale ${sale.sale_number ?? sale.id} completed · Invoice ${sale.invoice_number}`);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Checkout failed");
    } finally {
      setBusy(false);
    }
  }

  if (!hasPermission("sales:write")) {
    return <Alert severity="warning">Checkout requires sales:write.</Alert>;
  }

  return (
    <Box className="rise-in" sx={{ display: "grid", gap: 2, maxWidth: 1100 }}>
      <Typography variant="h4">Checkout</Typography>
      <Typography color="text.secondary">
        Sell products and timed services on one invoice. Amounts are LKR, tax-inclusive.
      </Typography>

      {error && <Alert severity="error">{error}</Alert>}
      {message && <Alert severity="success">{message}</Alert>}

      <Stack direction={{ xs: "column", md: "row" }} spacing={2} sx={{ alignItems: "stretch" }}>
        <Box sx={{ flex: 1.2, p: 2.5, bgcolor: "background.paper", borderRadius: 3 }}>
          <TextField
            select
            fullWidth
            label="Customer"
            value={customerId}
            onChange={(e) => setCustomerId(e.target.value)}
            sx={{ mb: 2 }}
          >
            {customers.map((c) => (
              <MenuItem key={c.id} value={c.id}>
                {c.full_name} {c.email ? `· ${c.email}` : ""}
              </MenuItem>
            ))}
          </TextField>
          <Typography variant="subtitle1" sx={{ mb: 1 }}>
            Catalog
          </Typography>
          <Stack spacing={1} sx={{ maxHeight: 420, overflow: "auto" }}>
            {products.map((product) => (
              <Box
                key={product.id}
                sx={{
                  display: "flex",
                  justifyContent: "space-between",
                  gap: 1,
                  py: 1,
                  borderBottom: "1px solid rgba(27,58,47,0.08)",
                }}
              >
                <Box>
                  <Typography sx={{ fontWeight: 600 }}>{product.name}</Typography>
                  <Typography variant="body2" color="text.secondary">
                    {product.sku} · {product.unit_type}
                    {product.duration_minutes ? ` · ${product.duration_minutes} min` : ""}
                    {product.selling_price ? ` · LKR ${product.selling_price}` : ""}
                    {product.price_per_gram ? ` · LKR ${product.price_per_gram}/g` : ""}
                  </Typography>
                </Box>
                <Button size="small" variant="outlined" onClick={() => addProduct(product)}>
                  Add
                </Button>
              </Box>
            ))}
          </Stack>
        </Box>

        <Box sx={{ flex: 1, p: 2.5, bgcolor: "background.paper", borderRadius: 3 }}>
          <Typography variant="subtitle1" sx={{ mb: 1 }}>
            Cart
          </Typography>
          {cart.length === 0 && (
            <Typography color="text.secondary">Add catalog items to begin.</Typography>
          )}
          <Stack spacing={1.5}>
            {cart.map((line, index) => (
              <Box key={`${line.product.id}-${index}`}>
                <Typography sx={{ fontWeight: 600 }}>{line.product.name}</Typography>
                {line.quantity_units != null ? (
                  <TextField
                    type="number"
                    size="small"
                    label="Qty"
                    value={line.quantity_units}
                    onChange={(e) => {
                      const value = Math.max(1, Number(e.target.value) || 1);
                      setCart((prev) =>
                        prev.map((item, i) =>
                          i === index ? { ...item, quantity_units: value } : item,
                        ),
                      );
                    }}
                    sx={{ mt: 1, width: 120 }}
                  />
                ) : (
                  <TextField
                    size="small"
                    label="Grams"
                    value={line.quantity_grams}
                    onChange={(e) => {
                      setCart((prev) =>
                        prev.map((item, i) =>
                          i === index ? { ...item, quantity_grams: e.target.value } : item,
                        ),
                      );
                    }}
                    sx={{ mt: 1, width: 140 }}
                  />
                )}
              </Box>
            ))}
          </Stack>

          <Divider sx={{ my: 2 }} />
          <Typography variant="h5" sx={{ mb: 2 }}>
            Total LKR {money(total)}
          </Typography>
          <Stack spacing={1.5}>
            <TextField
              select
              label="Payment method"
              value={paymentMethod}
              onChange={(e) => setPaymentMethod(e.target.value)}
            >
              {["CASH", "CARD_TERMINAL", "BANK_TRANSFER", "OTHER"].map((m) => (
                <MenuItem key={m} value={m}>
                  {m}
                </MenuItem>
              ))}
            </TextField>
            {paymentMethod === "CARD_TERMINAL" && (
              <TextField
                label="Terminal reference"
                value={cardRef}
                onChange={(e) => setCardRef(e.target.value)}
              />
            )}
            <Button
              variant="contained"
              size="large"
              disabled={busy || !customerId || cart.length === 0}
              onClick={() => void finalize()}
            >
              Complete sale
            </Button>
            {lastSale?.invoice_id && (
              <Button component={RouterLink} to={`/sales/${lastSale.id}`} variant="text">
                Open sale / invoice
              </Button>
            )}
          </Stack>
        </Box>
      </Stack>
    </Box>
  );
}
