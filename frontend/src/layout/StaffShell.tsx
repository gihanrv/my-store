import MenuIcon from "@mui/icons-material/Menu";
import {
  AppBar,
  Box,
  Button,
  Drawer,
  IconButton,
  List,
  ListItemButton,
  ListItemText,
  Toolbar,
  Typography,
  useMediaQuery,
} from "@mui/material";
import { useTheme } from "@mui/material/styles";
import { useMemo, useState } from "react";
import { NavLink, Outlet, useNavigate } from "react-router-dom";

import { useAuth } from "../auth/AuthContext";

type NavItem = { to: string; label: string; permission?: string };

export function StaffShell() {
  const { me, logout, hasPermission } = useAuth();
  const navigate = useNavigate();
  const theme = useTheme();
  const compact = useMediaQuery(theme.breakpoints.down("md"));
  const [open, setOpen] = useState(false);

  const items = useMemo(() => {
    const all: NavItem[] = [
      { to: "/pos", label: "Checkout", permission: "sales:write" },
      { to: "/bracelets", label: "Bracelets", permission: "sales:write" },
      { to: "/customers", label: "Customers", permission: "customers:read" },
      { to: "/products", label: "Catalog", permission: "products:read" },
      { to: "/sales", label: "Sales", permission: "sales:read" },
      { to: "/reports", label: "Reports", permission: "reports:financial:read" },
      { to: "/expenses", label: "Expenses", permission: "expenses:write" },
      { to: "/auth-codes", label: "Auth codes", permission: "auth_codes:generate" },
    ];
    return all.filter((item) => !item.permission || hasPermission(item.permission));
  }, [hasPermission]);

  const nav = (
    <List sx={{ px: 1 }}>
      {items.map((item) => (
        <ListItemButton
          key={item.to}
          component={NavLink}
          to={item.to}
          onClick={() => setOpen(false)}
          sx={{
            borderRadius: 2,
            mb: 0.5,
            "&.active": { bgcolor: "rgba(27,58,47,0.12)", color: "primary.main" },
          }}
        >
          <ListItemText primary={item.label} />
        </ListItemButton>
      ))}
    </List>
  );

  return (
    <Box sx={{ display: "flex", minHeight: "100vh" }}>
      <AppBar
        position="fixed"
        color="transparent"
        sx={{
          backdropFilter: "blur(10px)",
          bgcolor: "rgba(247,250,247,0.82)",
          borderBottom: "1px solid rgba(27,58,47,0.08)",
          boxShadow: "none",
        }}
      >
        <Toolbar sx={{ gap: 1 }}>
          {compact && (
            <IconButton edge="start" onClick={() => setOpen(true)} aria-label="Open menu">
              <MenuIcon />
            </IconButton>
          )}
          <Box sx={{ flexGrow: 1, minWidth: 0 }}>
            <Typography variant="h6" noWrap className="brand-glow" sx={{ lineHeight: 1.1 }}>
              Cerridwen Spiritual Healing Academy
            </Typography>
            <Typography variant="caption" color="text.secondary">
              Staff console · {me?.full_name} · {me?.roles.join(", ")}
            </Typography>
          </Box>
          <Button
            color="primary"
            variant="outlined"
            onClick={() => {
              logout();
              navigate("/login");
            }}
          >
            Sign out
          </Button>
        </Toolbar>
      </AppBar>

      {!compact && (
        <Box
          component="nav"
          sx={{
            width: 240,
            flexShrink: 0,
            pt: 11,
            px: 1,
            borderRight: "1px solid rgba(27,58,47,0.08)",
            bgcolor: "rgba(247,250,247,0.55)",
          }}
        >
          {nav}
        </Box>
      )}

      <Drawer open={open} onClose={() => setOpen(false)}>
        <Box sx={{ width: 260, pt: 2 }}>{nav}</Box>
      </Drawer>

      <Box component="main" sx={{ flexGrow: 1, pt: 11, px: { xs: 2, md: 3 }, pb: 4 }}>
        <Outlet />
      </Box>
    </Box>
  );
}
