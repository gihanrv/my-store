import { createTheme } from "@mui/material/styles";

export const theme = createTheme({
  palette: {
    mode: "light",
    primary: { main: "#1B3A2F", light: "#2F5A48", dark: "#0F241C", contrastText: "#F4F7F4" },
    secondary: { main: "#C4A35A", dark: "#9C7E3B", contrastText: "#14231C" },
    background: { default: "#E7EEE8", paper: "#F7FAF7" },
    text: { primary: "#14231C", secondary: "#44584C" },
    success: { main: "#3E7B5A" },
    error: { main: "#9B3B3B" },
  },
  typography: {
    fontFamily: '"Outfit", "Helvetica Neue", sans-serif',
    h1: { fontFamily: '"Fraunces", Georgia, serif', fontWeight: 700 },
    h2: { fontFamily: '"Fraunces", Georgia, serif', fontWeight: 700 },
    h3: { fontFamily: '"Fraunces", Georgia, serif', fontWeight: 600 },
    h4: { fontFamily: '"Fraunces", Georgia, serif', fontWeight: 600 },
    h5: { fontFamily: '"Fraunces", Georgia, serif', fontWeight: 600 },
    h6: { fontFamily: '"Fraunces", Georgia, serif', fontWeight: 600 },
    button: { textTransform: "none", fontWeight: 600 },
  },
  shape: { borderRadius: 14 },
  components: {
    MuiButton: {
      styleOverrides: {
        root: { borderRadius: 999, paddingInline: 18 },
      },
    },
    MuiPaper: {
      defaultProps: { elevation: 0 },
      styleOverrides: {
        root: {
          backgroundImage: "none",
          border: "1px solid rgba(27, 58, 47, 0.08)",
        },
      },
    },
  },
});
