import {
  Alert,
  Box,
  Button,
  MenuItem,
  Stack,
  TextField,
  Typography,
} from "@mui/material";
import { type FormEvent, useEffect, useState } from "react";

import { ApiError, apiRequest } from "../api/client";
import type { Category, Page, Product } from "../api/types";
import { useAuth } from "../auth/AuthContext";

export function ProductsPage() {
  const { hasPermission } = useAuth();
  const [products, setProducts] = useState<Product[]>([]);
  const [categories, setCategories] = useState<Category[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [message, setMessage] = useState<string | null>(null);
  const [categoryName, setCategoryName] = useState("Services");
  const [form, setForm] = useState({
    sku: "",
    name: "",
    category_id: "",
    unit_type: "SERVICE",
    purchase_cost: "0.00",
    selling_price: "3500.00",
    duration_minutes: "30",
    stock_on_hand_units: "10",
    price_per_gram: "2.00",
    stock_on_hand_grams: "100.000",
  });

  async function load() {
    const [p, c] = await Promise.all([
      apiRequest<Page<Product>>("/v1/products?page_size=100"),
      apiRequest<Category[]>("/v1/categories"),
    ]);
    setProducts(p.data);
    setCategories(c);
    if (c[0]) {
      setForm((prev) => ({ ...prev, category_id: prev.category_id || c[0].id }));
    }
  }

  async function createCategory() {
    setError(null);
    setMessage(null);
    try {
      const created = await apiRequest<Category>("/v1/categories", {
        body: { name: categoryName },
      });
      setMessage(`Category ${created.name} created`);
      await load();
      setForm((prev) => ({ ...prev, category_id: created.id }));
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Category create failed");
    }
  }

  useEffect(() => {
    void load().catch((err) =>
      setError(err instanceof ApiError ? err.message : "Failed to load catalog"),
    );
  }, []);

  async function onCreate(event: FormEvent) {
    event.preventDefault();
    setError(null);
    setMessage(null);
    try {
      const body: Record<string, unknown> = {
        sku: form.sku,
        name: form.name,
        category_id: form.category_id,
        unit_type: form.unit_type,
        purchase_cost: form.purchase_cost,
      };
      if (form.unit_type === "SERVICE") {
        body.selling_price = form.selling_price;
        body.duration_minutes = Number(form.duration_minutes);
      } else if (form.unit_type === "UNIT_BASED") {
        body.selling_price = form.selling_price;
        body.stock_on_hand_units = Number(form.stock_on_hand_units);
      } else {
        body.price_per_gram = form.price_per_gram;
        body.stock_on_hand_grams = form.stock_on_hand_grams;
      }
      await apiRequest("/v1/products", { body });
      setMessage("Catalog item created");
      await load();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Create failed");
    }
  }

  return (
    <Box className="rise-in" sx={{ maxWidth: 1000 }}>
      <Typography variant="h4" sx={{ mb: 1 }}>
        Catalog
      </Typography>
      <Typography color="text.secondary" sx={{ mb: 2 }}>
        Products, weight items, and timed services (fixed LKR).
      </Typography>
      {error && <Alert severity="error" sx={{ mb: 2 }}>{error}</Alert>}
      {message && <Alert severity="success" sx={{ mb: 2 }}>{message}</Alert>}

      {hasPermission("products:write") && (
        <Box
          component="form"
          onSubmit={onCreate}
          sx={{ p: 2.5, mb: 3, bgcolor: "background.paper", borderRadius: 3 }}
        >
          <Typography variant="h6" sx={{ mb: 2 }}>
            Add item
          </Typography>
          <Stack spacing={1.5}>
            <Stack direction={{ xs: "column", sm: "row" }} spacing={1}>
              <TextField
                label="New category"
                value={categoryName}
                onChange={(e) => setCategoryName(e.target.value)}
                fullWidth
              />
              <Button type="button" variant="outlined" onClick={() => void createCategory()}>
                Add category
              </Button>
            </Stack>
            <TextField
              label="SKU"
              value={form.sku}
              onChange={(e) => setForm({ ...form, sku: e.target.value })}
              required
            />
            <TextField
              label="Name"
              value={form.name}
              onChange={(e) => setForm({ ...form, name: e.target.value })}
              required
            />
            <TextField
              select
              label="Category"
              value={form.category_id}
              onChange={(e) => setForm({ ...form, category_id: e.target.value })}
              required
            >
              {categories.map((c) => (
                <MenuItem key={c.id} value={c.id}>
                  {c.name}
                </MenuItem>
              ))}
            </TextField>
            <TextField
              select
              label="Type"
              value={form.unit_type}
              onChange={(e) => setForm({ ...form, unit_type: e.target.value })}
            >
              {["SERVICE", "UNIT_BASED", "WEIGHT_BASED"].map((t) => (
                <MenuItem key={t} value={t}>
                  {t}
                </MenuItem>
              ))}
            </TextField>
            <TextField
              label="Purchase cost"
              value={form.purchase_cost}
              onChange={(e) => setForm({ ...form, purchase_cost: e.target.value })}
            />
            {(form.unit_type === "SERVICE" || form.unit_type === "UNIT_BASED") && (
              <TextField
                label="Selling price (LKR)"
                value={form.selling_price}
                onChange={(e) => setForm({ ...form, selling_price: e.target.value })}
              />
            )}
            {form.unit_type === "SERVICE" && (
              <TextField
                label="Duration (minutes)"
                value={form.duration_minutes}
                onChange={(e) => setForm({ ...form, duration_minutes: e.target.value })}
              />
            )}
            {form.unit_type === "UNIT_BASED" && (
              <TextField
                label="Stock units"
                value={form.stock_on_hand_units}
                onChange={(e) => setForm({ ...form, stock_on_hand_units: e.target.value })}
              />
            )}
            {form.unit_type === "WEIGHT_BASED" && (
              <>
                <TextField
                  label="Price per gram"
                  value={form.price_per_gram}
                  onChange={(e) => setForm({ ...form, price_per_gram: e.target.value })}
                />
                <TextField
                  label="Stock grams"
                  value={form.stock_on_hand_grams}
                  onChange={(e) => setForm({ ...form, stock_on_hand_grams: e.target.value })}
                />
              </>
            )}
            <Button type="submit" variant="contained">
              Create
            </Button>
          </Stack>
        </Box>
      )}

      <Stack spacing={1}>
        {products.map((product) => (
          <Box key={product.id} sx={{ p: 2, bgcolor: "background.paper", borderRadius: 2 }}>
            <Typography sx={{ fontWeight: 600 }}>
              {product.name}{" "}
              <Typography component="span" color="text.secondary">
                ({product.unit_type})
              </Typography>
            </Typography>
            <Typography variant="body2" color="text.secondary">
              {product.sku}
              {product.selling_price ? ` · LKR ${product.selling_price}` : ""}
              {product.price_per_gram ? ` · LKR ${product.price_per_gram}/g` : ""}
              {product.duration_minutes ? ` · ${product.duration_minutes} min` : ""}
              {product.stock_on_hand_units != null ? ` · stock ${product.stock_on_hand_units}` : ""}
              {hasPermission("products:cost:read") && product.purchase_cost
                ? ` · cost ${product.purchase_cost}`
                : ""}
            </Typography>
          </Box>
        ))}
      </Stack>
    </Box>
  );
}
