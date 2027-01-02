import { Alert, Box, Button, MenuItem, Stack, TextField, Typography } from "@mui/material";
import { type FormEvent, useState } from "react";

import { ApiError, apiRequest } from "../api/client";
import { useAuth } from "../auth/AuthContext";

type CodeResponse = {
  id: string;
  purpose: string;
  code: string;
  expires_at: string;
  max_amount: string | null;
};

export function AuthCodesPage() {
  const { hasPermission } = useAuth();
  const [purpose, setPurpose] = useState("DISCOUNT");
  const [maxAmount, setMaxAmount] = useState("500.00");
  const [hours, setHours] = useState("2");
  const [created, setCreated] = useState<CodeResponse | null>(null);
  const [error, setError] = useState<string | null>(null);

  if (!hasPermission("auth_codes:generate")) {
    return <Alert severity="warning">Only ADMIN / SYSTEM_OWNER can generate authorization codes.</Alert>;
  }

  async function onCreate(event: FormEvent) {
    event.preventDefault();
    setError(null);
    setCreated(null);
    try {
      const expires = new Date(Date.now() + Number(hours) * 3600_000).toISOString();
      const result = await apiRequest<CodeResponse>("/v1/authorization-codes", {
        body: {
          purpose,
          expires_at: expires,
          max_amount: maxAmount || null,
        },
      });
      setCreated(result);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to create code");
    }
  }

  return (
    <Box className="rise-in" sx={{ maxWidth: 640 }}>
      <Typography variant="h4" sx={{ mb: 1 }}>
        Authorization codes
      </Typography>
      <Typography color="text.secondary" sx={{ mb: 2 }}>
        Single-use codes for discounts and refunds. Shown once — copy before leaving.
      </Typography>
      {error && <Alert severity="error" sx={{ mb: 2 }}>{error}</Alert>}

      <Box
        component="form"
        onSubmit={onCreate}
        sx={{ p: 2.5, bgcolor: "background.paper", borderRadius: 3 }}
      >
        <Stack spacing={1.5}>
          <TextField
            select
            label="Purpose"
            value={purpose}
            onChange={(e) => setPurpose(e.target.value)}
          >
            <MenuItem value="DISCOUNT">DISCOUNT</MenuItem>
            <MenuItem value="REFUND">REFUND</MenuItem>
          </TextField>
          <TextField
            label="Max amount (LKR)"
            value={maxAmount}
            onChange={(e) => setMaxAmount(e.target.value)}
          />
          <TextField
            label="Valid for (hours)"
            value={hours}
            onChange={(e) => setHours(e.target.value)}
          />
          <Button type="submit" variant="contained">
            Generate code
          </Button>
        </Stack>
      </Box>

      {created && (
        <Alert severity="success" sx={{ mt: 2 }}>
          <Typography sx={{ fontWeight: 700 }}>Code: {created.code}</Typography>
          <Typography variant="body2">
            {created.purpose} · expires {new Date(created.expires_at).toLocaleString()}
          </Typography>
        </Alert>
      )}
    </Box>
  );
}
