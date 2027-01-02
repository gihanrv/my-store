import { CircularProgress, Box } from "@mui/material";
import { Navigate, Route, Routes } from "react-router-dom";

import { useAuth } from "./auth/AuthContext";
import { StaffShell } from "./layout/StaffShell";
import { AuthCodesPage } from "./pages/AuthCodesPage";
import { BraceletPage } from "./pages/BraceletPage";
import { CustomersPage } from "./pages/CustomersPage";
import { ExpensesPage } from "./pages/ExpensesPage";
import { LoginPage } from "./pages/LoginPage";
import { PosPage } from "./pages/PosPage";
import { ProductsPage } from "./pages/ProductsPage";
import { ReportsPage } from "./pages/ReportsPage";
import { SaleDetailPage } from "./pages/SaleDetailPage";
import { SalesPage } from "./pages/SalesPage";

function Protected({ children }: { children: React.ReactNode }) {
  const { me, loading } = useAuth();
  if (loading) {
    return (
      <Box sx={{ minHeight: "100vh", display: "grid", placeItems: "center" }}>
        <CircularProgress />
      </Box>
    );
  }
  if (!me) return <Navigate to="/login" replace />;
  return children;
}

export default function App() {
  return (
    <Routes>
      <Route path="/login" element={<LoginPage />} />
      <Route
        path="/"
        element={
          <Protected>
            <StaffShell />
          </Protected>
        }
      >
        <Route index element={<Navigate to="/pos" replace />} />
        <Route path="pos" element={<PosPage />} />
        <Route path="bracelets" element={<BraceletPage />} />
        <Route path="customers" element={<CustomersPage />} />
        <Route path="products" element={<ProductsPage />} />
        <Route path="sales" element={<SalesPage />} />
        <Route path="sales/:saleId" element={<SaleDetailPage />} />
        <Route path="reports" element={<ReportsPage />} />
        <Route path="expenses" element={<ExpensesPage />} />
        <Route path="auth-codes" element={<AuthCodesPage />} />
      </Route>
      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  );
}
