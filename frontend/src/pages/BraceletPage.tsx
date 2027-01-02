import {
  Alert,
  Box,
  Button,
  MenuItem,
  Stack,
  TextField,
  Typography,
} from "@mui/material";
import { useEffect, useMemo, useState } from "react";

import { ApiError, apiRequest, newIdempotencyKey } from "../api/client";
import type { Customer, Page, Product, Sale } from "../api/types";

type ComponentLine = { product_id: string; quantity_units: number };

export function BraceletPage() {
  const [customers, setCustomers] = useState<Customer[]>([]);
  const [products, setProducts] = useState<Product[]>([]);
  const [customerId, setCustomerId] = useState("");
  const [assemblyId, setAssemblyId] = useState("");
  const [components, setComponents] = useState<ComponentLine[]>([]);
  const [quoteTotal, setQuoteTotal] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [message, setMessage] = useState<string | null>(null);

  const unitProducts = useMemo(
    () => products.filter((p) => p.unit_type === "UNIT_BASED"),
    [products],
  );

  useEffect(() => {
    void (async () => {
      try {
        const [c, p] = await Promise.all([
          apiRequest<Page<Customer>>("/v1/customers?page_size=100"),
          apiRequest<Page<Product>>("/v1/products?unit_type=UNIT_BASED&status=ACTIVE&page_size=100"),
        ]);
        setCustomers(c.data);
        setProducts(p.data);
        if (c.data[0]) setCustomerId(c.data[0].id);
        if (p.data[0]) setAssemblyId(p.data[0].id);
      } catch (err) {
        setError(err instanceof ApiError ? err.message : "Failed to load bracelet data");
      }
    })();
  }, []);

  function addComponent(productId: string) {
    setComponents((prev) => {
      const existing = prev.find((c) => c.product_id === productId);
      if (!existing) return [...prev, { product_id: productId, quantity_units: 1 }];
      return prev.map((c) =>
        c.product_id === productId ? { ...c, quantity_units: c.quantity_units + 1 } : c,
      );
    });
  }

  async function quote() {
    setError(null);
    try {
      const result = await apiRequest<{ total: string }>("/v1/bracelets/quotes", {
        body: {
          customer_id: customerId,
          components,
          assembly_product_id: assemblyId || null,
        },
      });
      setQuoteTotal(result.total);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Quote failed");
    }
  }

  async function finalize() {
    setError(null);
    setMessage(null);
    try {
      const total = quoteTotal;
      if (!total) {
        await quote();
      }
      const currentTotal = quoteTotal ?? (await apiRequest<{ total: string }>("/v1/bracelets/quotes", {
        body: {
          customer_id: customerId,
          components,
          assembly_product_id: assemblyId || null,
        },
      })).total;
      const sale = await apiRequest<Sale>("/v1/sales/bracelets/finalize", {
        body: {
          customer_id: customerId,
          components,
          assembly_product_id: assemblyId || null,
          payments: [{ method: "CASH", amount: currentTotal }],
        },
        idempotencyKey: newIdempotencyKey(),
      });
      setMessage(`Bracelet sale complete · ${sale.invoice_number}`);
      setComponents([]);
      setQuoteTotal(null);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Finalize failed");
    }
  }

  return (
    <Box className="rise-in" sx={{ maxWidth: 900 }}>
      <Typography variant="h4" sx={{ mb: 1 }}>
        Bracelet builder
      </Typography>
      <Typography color="text.secondary" sx={{ mb: 2 }}>
        Quote and finalize custom bracelets with optional assembly charge.
      </Typography>
      {error && <Alert severity="error" sx={{ mb: 2 }}>{error}</Alert>}
      {message && <Alert severity="success" sx={{ mb: 2 }}>{message}</Alert>}

      <Stack spacing={2} sx={{ p: 2.5, bgcolor: "background.paper", borderRadius: 3 }}>
        <TextField
          select
          label="Customer"
          value={customerId}
          onChange={(e) => setCustomerId(e.target.value)}
        >
          {customers.map((c) => (
            <MenuItem key={c.id} value={c.id}>
              {c.full_name}
            </MenuItem>
          ))}
        </TextField>
        <TextField
          select
          label="Assembly SKU"
          value={assemblyId}
          onChange={(e) => setAssemblyId(e.target.value)}
        >
          {unitProducts.map((p) => (
            <MenuItem key={p.id} value={p.id}>
              {p.name} · LKR {p.selling_price}
            </MenuItem>
          ))}
        </TextField>

        <Typography variant="subtitle1">Beads / components</Typography>
        {unitProducts.map((p) => (
          <Box key={p.id} sx={{ display: "flex", justifyContent: "space-between", gap: 1 }}>
            <Typography>
              {p.name} · LKR {p.selling_price} · stock {p.stock_on_hand_units}
            </Typography>
            <Button size="small" variant="outlined" onClick={() => addComponent(p.id)}>
              Add
            </Button>
          </Box>
        ))}

        <Typography variant="subtitle1">Selected</Typography>
        {components.length === 0 && (
          <Typography color="text.secondary">No components yet.</Typography>
        )}
        {components.map((c) => {
          const product = unitProducts.find((p) => p.id === c.product_id);
          return (
            <Typography key={c.product_id}>
              {product?.name ?? c.product_id} × {c.quantity_units}
            </Typography>
          );
        })}

        {quoteTotal && (
          <Typography variant="h5">Quote total LKR {quoteTotal}</Typography>
        )}
        <Stack direction="row" spacing={1}>
          <Button variant="outlined" disabled={!components.length} onClick={() => void quote()}>
            Quote
          </Button>
          <Button
            variant="contained"
            disabled={!components.length || !customerId}
            onClick={() => void finalize()}
          >
            Finalize cash sale
          </Button>
        </Stack>
      </Stack>
    </Box>
  );
}
