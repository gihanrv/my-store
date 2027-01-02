import { Alert, Box, Button, MenuItem, Stack, TextField, Typography } from "@mui/material";
import { useState } from "react";

import { ApiError, apiRequest } from "../api/client";
import type { FinancialReport } from "../api/types";
import { useAuth } from "../auth/AuthContext";

export function ReportsPage() {
  const { hasPermission } = useAuth();
  const [period, setPeriod] = useState<"daily" | "weekly" | "monthly">("daily");
  const [date, setDate] = useState(new Date().toISOString().slice(0, 10));
  const [report, setReport] = useState<FinancialReport | null>(null);
  const [error, setError] = useState<string | null>(null);

  if (!hasPermission("reports:financial:read")) {
    return <Alert severity="warning">Financial reports require accountant access.</Alert>;
  }

  async function load() {
    setError(null);
    try {
      const path =
        period === "daily"
          ? `/v1/reports/daily?date=${date}`
          : period === "weekly"
            ? `/v1/reports/weekly?anchor=${date}`
            : `/v1/reports/monthly?year=${date.slice(0, 4)}&month=${Number(date.slice(5, 7))}`;
      const data = await apiRequest<FinancialReport>(path);
      setReport(data);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Report failed");
    }
  }

  async function exportCsv() {
    setError(null);
    try {
      const params = new URLSearchParams({ period, date });
      const response = await apiRequest<Response>(`/v1/reports/export?${params.toString()}`, {
        raw: true,
      });
      const text = await response.text();
      const blob = new Blob([text], { type: "text/csv" });
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = `report-${period}.csv`;
      a.click();
      URL.revokeObjectURL(url);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Export failed");
    }
  }

  return (
    <Box className="rise-in" sx={{ maxWidth: 900 }}>
      <Typography variant="h4" sx={{ mb: 1 }}>
        Financial reports
      </Typography>
      <Typography color="text.secondary" sx={{ mb: 2 }}>
        Asia/Colombo operational totals — not audited financial statements.
      </Typography>
      {error && <Alert severity="error" sx={{ mb: 2 }}>{error}</Alert>}

      <Stack direction={{ xs: "column", sm: "row" }} spacing={1.5} sx={{ mb: 3 }}>
        <TextField
          select
          label="Period"
          value={period}
          onChange={(e) => setPeriod(e.target.value as typeof period)}
          sx={{ minWidth: 160 }}
        >
          <MenuItem value="daily">Daily</MenuItem>
          <MenuItem value="weekly">Weekly</MenuItem>
          <MenuItem value="monthly">Monthly</MenuItem>
        </TextField>
        <TextField
          type="date"
          label="Date"
          value={date}
          onChange={(e) => setDate(e.target.value)}
          slotProps={{ inputLabel: { shrink: true } }}
        />
        <Button variant="contained" onClick={() => void load()}>
          Run
        </Button>
        {hasPermission("reports:export") && (
          <Button variant="outlined" onClick={() => void exportCsv()}>
            Export CSV
          </Button>
        )}
      </Stack>

      {report && (
        <Box sx={{ p: 2.5, bgcolor: "background.paper", borderRadius: 3 }} className="rise-in">
          <Typography variant="h5" sx={{ mb: 1 }}>
            {report.label} ({report.timezone})
          </Typography>
          <Typography color="text.secondary" sx={{ mb: 2 }}>
            {report.disclaimer}
          </Typography>
          <Stack spacing={0.75}>
            <Typography>Sales count: {report.sales_count}</Typography>
            <Typography>Sales gross: LKR {report.sales_gross}</Typography>
            <Typography>Payments: LKR {report.payments_total}</Typography>
            <Typography>Refunds: LKR {report.refunds_total}</Typography>
            <Typography>Expenses: LKR {report.expenses_total}</Typography>
            <Typography variant="h6">Net operational: LKR {report.net_operational}</Typography>
          </Stack>
        </Box>
      )}
    </Box>
  );
}
