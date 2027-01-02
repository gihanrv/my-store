import {
  Alert,
  Box,
  Button,
  MenuItem,
  Stack,
  TextField,
  Typography,
} from "@mui/material";
import { type FormEvent, useState } from "react";
import { Navigate } from "react-router-dom";

import { ApiError } from "../api/client";
import { useAuth } from "../auth/AuthContext";

const ROLES = ["FRONT_DESK", "ADMIN", "ACCOUNTANT", "SYSTEM_OWNER"] as const;

export function LoginPage() {
  const { me, loading, login, bootstrap } = useAuth();
  const [mode, setMode] = useState<"login" | "bootstrap">("login");
  const [email, setEmail] = useState("frontdesk@cerridwenhealing.com");
  const [fullName, setFullName] = useState("Front Desk");
  const [role, setRole] = useState<string>("FRONT_DESK");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  if (!loading && me) {
    return <Navigate to="/pos" replace />;
  }

  async function onSubmit(event: FormEvent) {
    event.preventDefault();
    setBusy(true);
    setError(null);
    try {
      if (mode === "login") await login(email);
      else await bootstrap(email, fullName, role);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Sign-in failed");
    } finally {
      setBusy(false);
    }
  }

  return (
    <Box
      sx={{
        minHeight: "100vh",
        display: "grid",
        placeItems: "center",
        px: 2,
        py: 6,
      }}
    >
      <Box
        className="rise-in"
        component="form"
        onSubmit={onSubmit}
        sx={{
          width: "min(440px, 100%)",
          p: { xs: 3, sm: 4 },
          borderRadius: 4,
          bgcolor: "rgba(247,250,247,0.88)",
          border: "1px solid rgba(27,58,47,0.1)",
          backdropFilter: "blur(8px)",
        }}
      >
        <Typography variant="h3" className="brand-glow" sx={{ mb: 1, fontSize: { xs: 28, sm: 34 } }}>
          Cerridwen Spiritual Healing Academy
        </Typography>
        <Typography color="text.secondary" sx={{ mb: 3 }}>
          Local staff sign-in for the management console. Cognito replaces this in production.
        </Typography>

        {error && (
          <Alert severity="error" sx={{ mb: 2 }}>
            {error}
          </Alert>
        )}

        <Stack spacing={2}>
          <TextField
            label="Email"
            type="email"
            value={email}
            onChange={(e) => setEmail(e.target.value)}
            required
            fullWidth
          />
          {mode === "bootstrap" && (
            <>
              <TextField
                label="Full name"
                value={fullName}
                onChange={(e) => setFullName(e.target.value)}
                required
                fullWidth
              />
              <TextField
                select
                label="Role"
                value={role}
                onChange={(e) => setRole(e.target.value)}
                fullWidth
              >
                {ROLES.map((code) => (
                  <MenuItem key={code} value={code}>
                    {code}
                  </MenuItem>
                ))}
              </TextField>
            </>
          )}
          <Button type="submit" variant="contained" size="large" disabled={busy}>
            {mode === "login" ? "Sign in" : "Create local staff user"}
          </Button>
          <Button
            type="button"
            onClick={() => setMode(mode === "login" ? "bootstrap" : "login")}
          >
            {mode === "login" ? "First-time local bootstrap" : "Back to sign in"}
          </Button>
        </Stack>
      </Box>
    </Box>
  );
}
