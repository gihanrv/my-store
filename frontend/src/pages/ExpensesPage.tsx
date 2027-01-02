import { Alert, Box, Button, Stack, TextField, Typography } from "@mui/material";
import { type FormEvent, useEffect, useState } from "react";

import { ApiError, apiRequest } from "../api/client";
import type { Expense, Page } from "../api/types";
import { useAuth } from "../auth/AuthContext";

export function ExpensesPage() {
  const { hasPermission } = useAuth();
  const [rows, setRows] = useState<Expense[]>([]);
  const [amount, setAmount] = useState("50.00");
  const [category, setCategory] = useState("Supplies");
  const [incurredOn, setIncurredOn] = useState(new Date().toISOString().slice(0, 10));
  const [notes, setNotes] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [message, setMessage] = useState<string | null>(null);

  async function load() {
    const page = await apiRequest<Page<Expense>>("/v1/expenses?page_size=50");
    setRows(page.data);
  }

  useEffect(() => {
    if (!hasPermission("expenses:read")) return;
    void load().catch((err) =>
      setError(err instanceof ApiError ? err.message : "Failed to load expenses"),
    );
  }, [hasPermission]);

  if (!hasPermission("expenses:read")) {
    return <Alert severity="warning">Expenses require accountant access.</Alert>;
  }

  async function onCreate(event: FormEvent) {
    event.preventDefault();
    setError(null);
    setMessage(null);
    try {
      await apiRequest("/v1/expenses", {
        body: {
          amount,
          category,
          incurred_on: incurredOn,
          notes: notes || null,
        },
      });
      setMessage("Expense recorded");
      await load();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Create failed");
    }
  }

  return (
    <Box className="rise-in" sx={{ maxWidth: 800 }}>
      <Typography variant="h4" sx={{ mb: 2 }}>
        Expenses
      </Typography>
      {error && <Alert severity="error" sx={{ mb: 2 }}>{error}</Alert>}
      {message && <Alert severity="success" sx={{ mb: 2 }}>{message}</Alert>}

      {hasPermission("expenses:write") && (
        <Box
          component="form"
          onSubmit={onCreate}
          sx={{ p: 2.5, mb: 3, bgcolor: "background.paper", borderRadius: 3 }}
        >
          <Stack spacing={1.5}>
            <TextField label="Amount (LKR)" value={amount} onChange={(e) => setAmount(e.target.value)} />
            <TextField label="Category" value={category} onChange={(e) => setCategory(e.target.value)} />
            <TextField
              type="date"
              label="Incurred on"
              value={incurredOn}
              onChange={(e) => setIncurredOn(e.target.value)}
              slotProps={{ inputLabel: { shrink: true } }}
            />
            <TextField label="Notes" value={notes} onChange={(e) => setNotes(e.target.value)} />
            <Button type="submit" variant="contained">
              Save expense
            </Button>
          </Stack>
        </Box>
      )}

      <Stack spacing={1}>
        {rows.map((row) => (
          <Box key={row.id} sx={{ p: 2, bgcolor: "background.paper", borderRadius: 2 }}>
            <Typography sx={{ fontWeight: 600 }}>
              {row.category} · LKR {row.amount}
            </Typography>
            <Typography variant="body2" color="text.secondary">
              {row.incurred_on}
              {row.notes ? ` · ${row.notes}` : ""}
            </Typography>
          </Box>
        ))}
      </Stack>
    </Box>
  );
}
