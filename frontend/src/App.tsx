import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import { AuthProvider } from "./context/AuthContext";
import { StadiumBackdrop3D } from "./components/layout/StadiumBackdrop3D";
import { MatchCentrePage } from "./pages/MatchCentrePage";
import { AuthPage } from "./pages/AuthPage";
import { AdminConsolePage } from "./pages/AdminConsolePage";

export function App() {
  return (
    <AuthProvider>
      <StadiumBackdrop3D />
      <BrowserRouter>
        <Routes>
          <Route path="/" element={<MatchCentrePage />} />
          <Route path="/matches/:matchId" element={<MatchCentrePage />} />
          <Route path="/login" element={<AuthPage mode="login" />} />
          <Route path="/register" element={<AuthPage mode="register" />} />
          <Route path="/admin" element={<AdminConsolePage />} />
          <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
      </BrowserRouter>
    </AuthProvider>
  );
}

export default App;
