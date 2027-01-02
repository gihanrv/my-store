import { Alert, Box, Button, Stack, TextField, Typography } from "@mui/material";
import { type FormEvent, useEffect, useState } from "react";

import { ApiError, apiRequest } from "../api/client";
import type { Customer, Page } from "../api/types";
import { useAuth } from "../auth/AuthContext";

export function CustomersPage() {
  const { hasPermission } = useAuth();
  const [rows, setRows] = useState<Customer[]>([]);
  const [q, setQ] = useState("");
  const [fullName, setFullName] = useState("");
  const [email, setEmail] = useState("");
  const [phone, setPhone] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [message, setMessage] = useState<string | null>(null);

  async function load(search = q) {
    const page = await apiRequest<Page<Customer>>(
      `/v1/customers?page_size=50${search ? `&q=${encodeURIComponent(search)}` : ""}`,
    );
    setRows(page.data);
  }

  useEffect(() => {
    void load().catch((err) =>
      setError(err instanceof ApiError ? err.message : "Failed to load customers"),
    );
  }, []);

  async function onCreate(event: FormEvent) {
    event.preventDefault();
    setError(null);
    setMessage(null);
    try {
      await apiRequest("/v1/customers", {
        body: {
          full_name: fullName,
          email: email || null,
          phone: phone || null,
        },
      });
      setFullName("");
      setEmail("");
      setPhone("");
      setMessage("Customer created");
      await load();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Create failed");
    }
  }

  return (
    <Box className="rise-in" sx={{ maxWidth: 960 }}>
      <Typography variant="h4" sx={{ mb: 1 }}>
        Customers
      </Typography>
      {error && <Alert severity="error" sx={{ mb: 2 }}>{error}</Alert>}
      {message && <Alert severity="success" sx={{ mb: 2 }}>{message}</Alert>}

      <Stack direction={{ xs: "column", md: "row" }} spacing={1.5} sx={{ mb: 3 }}>
        <TextField
          label="Search"
          value={q}
          onChange={(e) => setQ(e.target.value)}
          fullWidth
        />
        <Button variant="outlined" onClick={() => void load()}>
          Search
        </Button>
      </Stack>

      {hasPermission("customers:write") && (
        <Box
          component="form"
          onSubmit={onCreate}
          sx={{ p: 2.5, mb: 3, bgcolor: "background.paper", borderRadius: 3 }}
        >
          <Typography variant="h6" sx={{ mb: 2 }}>
            Register customer
          </Typography>
          <Stack spacing={1.5}>
            <TextField
              label="Full name"
              value={fullName}
              onChange={(e) => setFullName(e.target.value)}
              required
            />
            <TextField
              label="Email"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
            />
            <TextField
              label="Phone"
              value={phone}
              onChange={(e) => setPhone(e.target.value)}
            />
            <Button type="submit" variant="contained">
              Save customer
            </Button>
          </Stack>
        </Box>
      )}

      <Stack spacing={1}>
        {rows.map((row) => (
          <Box
            key={row.id}
            sx={{
              p: 2,
              bgcolor: "background.paper",
              borderRadius: 2,
              display: "flex",
              justifyContent: "space-between",
              gap: 2,
            }}
          >
            <Box>
              <Typography sx={{ fontWeight: 600 }}>{row.full_name}</Typography>
              <Typography variant="body2" color="text.secondary">
                {row.customer_number} · {row.email ?? "no email"} · {row.phone ?? "no phone"}
              </Typography>
            </Box>
            <Typography variant="body2">{row.status}</Typography>
          </Box>
        ))}
      </Stack>
    </Box>
  );
}
