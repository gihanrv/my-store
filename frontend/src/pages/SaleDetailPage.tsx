import { Alert, Box, Button, Stack, Typography } from "@mui/material";
import { useEffect, useState } from "react";
import { useParams } from "react-router-dom";

import { ApiError, apiRequest } from "../api/client";
import type { Invoice, Sale } from "../api/types";
import { useAuth } from "../auth/AuthContext";

export function SaleDetailPage() {
  const { saleId = "" } = useParams();
  const { hasPermission } = useAuth();
  const [sale, setSale] = useState<Sale | null>(null);
  const [invoice, setInvoice] = useState<Invoice | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [message, setMessage] = useState<string | null>(null);

  useEffect(() => {
    void (async () => {
      try {
        const s = await apiRequest<Sale>(`/v1/sales/${saleId}`);
        setSale(s);
        if (s.invoice_id) {
          const inv = await apiRequest<Invoice>(`/v1/invoices/${s.invoice_id}`);
          setInvoice(inv);
        }
      } catch (err) {
        setError(err instanceof ApiError ? err.message : "Failed to load sale");
      }
    })();
  }, [saleId]);

  async function downloadInvoice() {
    if (!invoice) return;
    setError(null);
    try {
      const result = await apiRequest<{ download_url: string }>(
        `/v1/invoices/${invoice.id}/download`,
      );
      const path = result.download_url.startsWith("http")
        ? new URL(result.download_url).pathname + new URL(result.download_url).search
        : result.download_url;
      const response = await apiRequest<Response>(path, { raw: true });
      const blob = await response.blob();
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = `${invoice.invoice_number}.pdf`;
      a.click();
      URL.revokeObjectURL(url);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Download failed");
    }
  }

  async function resend() {
    if (!invoice) return;
    setError(null);
    setMessage(null);
    try {
      await apiRequest(`/v1/invoices/${invoice.id}/resend-email`, { method: "POST" });
      setMessage("Invoice email resent");
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Resend failed");
    }
  }

  if (!sale) {
    return error ? <Alert severity="error">{error}</Alert> : <Typography>Loading…</Typography>;
  }

  return (
    <Box className="rise-in" sx={{ maxWidth: 800 }}>
      <Typography variant="h4" sx={{ mb: 1 }}>
        {sale.sale_number ?? "Sale"}
      </Typography>
      <Typography color="text.secondary" sx={{ mb: 2 }}>
        {sale.sale_type} · {sale.status} · LKR {sale.total}
      </Typography>
      {error && <Alert severity="error" sx={{ mb: 2 }}>{error}</Alert>}
      {message && <Alert severity="success" sx={{ mb: 2 }}>{message}</Alert>}

      <Box sx={{ p: 2.5, mb: 2, bgcolor: "background.paper", borderRadius: 3 }}>
        <Typography variant="h6" sx={{ mb: 1 }}>
          Lines
        </Typography>
        <Stack spacing={1}>
          {sale.items.map((item) => (
            <Typography key={item.id}>
              {item.name} · {item.quantity_units ?? `${item.quantity_grams}g`} · LKR {item.line_total}
            </Typography>
          ))}
        </Stack>
      </Box>

      <Box sx={{ p: 2.5, mb: 2, bgcolor: "background.paper", borderRadius: 3 }}>
        <Typography variant="h6" sx={{ mb: 1 }}>
          Payments
        </Typography>
        {sale.payments.map((payment) => (
          <Typography key={payment.id}>
            {payment.method} · LKR {payment.amount} · {payment.reconciliation_status}
          </Typography>
        ))}
      </Box>

      {invoice && (
        <Box sx={{ p: 2.5, bgcolor: "background.paper", borderRadius: 3 }}>
          <Typography variant="h6" sx={{ mb: 1 }}>
            Invoice {invoice.invoice_number}
          </Typography>
          <Typography color="text.secondary" sx={{ mb: 2 }}>
            Status {invoice.status}
            {invoice.email_status ? ` · email ${invoice.email_status}` : ""}
          </Typography>
          <Stack direction="row" spacing={1}>
            <Button variant="contained" onClick={() => void downloadInvoice()}>
              Download PDF
            </Button>
            {hasPermission("invoices:resend") && (
              <Button variant="outlined" onClick={() => void resend()}>
                Resend email
              </Button>
            )}
          </Stack>
        </Box>
      )}
    </Box>
  );
}
