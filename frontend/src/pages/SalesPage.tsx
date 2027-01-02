import { Alert, Box, Button, Stack, Typography } from "@mui/material";
import { useEffect, useState } from "react";
import { Link as RouterLink } from "react-router-dom";

import { ApiError, apiRequest } from "../api/client";
import type { Page, Sale } from "../api/types";

export function SalesPage() {
  const [rows, setRows] = useState<Sale[]>([]);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    void (async () => {
      try {
        const page = await apiRequest<Page<Sale>>("/v1/sales?page_size=50");
        setRows(page.data);
      } catch (err) {
        setError(err instanceof ApiError ? err.message : "Failed to load sales");
      }
    })();
  }, []);

  return (
    <Box className="rise-in" sx={{ maxWidth: 960 }}>
      <Typography variant="h4" sx={{ mb: 2 }}>
        Sales
      </Typography>
      {error && <Alert severity="error">{error}</Alert>}
      <Stack spacing={1}>
        {rows.map((sale) => (
          <Box
            key={sale.id}
            sx={{
              p: 2,
              bgcolor: "background.paper",
              borderRadius: 2,
              display: "flex",
              justifyContent: "space-between",
              gap: 2,
              alignItems: "center",
            }}
          >
            <Box>
              <Typography sx={{ fontWeight: 600 }}>
                {sale.sale_number ?? sale.id.slice(0, 8)} · {sale.sale_type}
              </Typography>
              <Typography variant="body2" color="text.secondary">
                {sale.status} · LKR {sale.total}
                {sale.invoice_number ? ` · ${sale.invoice_number}` : ""}
              </Typography>
            </Box>
            <Button component={RouterLink} to={`/sales/${sale.id}`} variant="outlined">
              Open
            </Button>
          </Box>
        ))}
      </Stack>
    </Box>
  );
}
