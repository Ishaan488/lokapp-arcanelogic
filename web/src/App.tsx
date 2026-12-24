import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import { Navbar } from "./components/Navbar";
import { ProtectedRoute } from "./components/ProtectedRoute";
import { AuthProvider } from "./context/AuthContext";
import { AdminConsolePage } from "./pages/AdminConsolePage";
import { LoginPage } from "./pages/LoginPage";
import { MyComplaintDetailPage } from "./pages/MyComplaintDetailPage";
import { MyComplaintsPage } from "./pages/MyComplaintsPage";
import { ProfilePage } from "./pages/ProfilePage";
import { PublicDetailPage } from "./pages/PublicDetailPage";
import { PublicFeedPage } from "./pages/PublicFeedPage";
import { RegisterPage } from "./pages/RegisterPage";
import { ReportIssuePage } from "./pages/ReportIssuePage";
import { StaffComplaintDetailPage } from "./pages/StaffComplaintDetailPage";
import { StaffQueuePage } from "./pages/StaffQueuePage";

export function App() {
  return (
    <AuthProvider>
      <BrowserRouter>
        <div className="flex min-h-screen flex-col bg-slate-50">
          <Navbar />
          <main className="flex-1">
            <Routes>
              {/* Public transparency routes */}
              <Route path="/" element={<PublicFeedPage />} />
              <Route path="/complaints/:identifier" element={<PublicDetailPage />} />

              {/* Auth routes */}
              <Route path="/login" element={<LoginPage />} />
              <Route path="/register" element={<RegisterPage />} />

              {/* Any authenticated user */}
              <Route
                path="/profile"
                element={
                  <ProtectedRoute>
                    <ProfilePage />
                  </ProtectedRoute>
                }
              />

              {/* Citizen routes */}
              <Route
                path="/report"
                element={
                  <ProtectedRoute allowedRoles={["CITIZEN"]}>
                    <ReportIssuePage />
                  </ProtectedRoute>
                }
              />
              <Route
                path="/my/complaints"
                element={
                  <ProtectedRoute allowedRoles={["CITIZEN"]}>
                    <MyComplaintsPage />
                  </ProtectedRoute>
                }
              />
              <Route
                path="/my/complaints/:identifier"
                element={
                  <ProtectedRoute allowedRoles={["CITIZEN"]}>
                    <MyComplaintDetailPage />
                  </ProtectedRoute>
                }
              />

              {/* Municipal Staff, Supervisor & Admin portal */}
              <Route
                path="/portal"
                element={
                  <ProtectedRoute
                    allowedRoles={[
                      "MUNICIPAL_STAFF",
                      "DEPARTMENT_SUPERVISOR",
                      "MUNICIPAL_ADMIN",
                    ]}
                  >
                    <StaffQueuePage />
                  </ProtectedRoute>
                }
              />
              <Route
                path="/portal/complaints/:identifier"
                element={
                  <ProtectedRoute
                    allowedRoles={[
                      "MUNICIPAL_STAFF",
                      "DEPARTMENT_SUPERVISOR",
                      "MUNICIPAL_ADMIN",
                    ]}
                  >
                    <StaffComplaintDetailPage />
                  </ProtectedRoute>
                }
              />

              {/* Municipal Administrator Console */}
              <Route
                path="/admin"
                element={
                  <ProtectedRoute allowedRoles={["MUNICIPAL_ADMIN"]}>
                    <AdminConsolePage />
                  </ProtectedRoute>
                }
              />

              <Route path="*" element={<Navigate to="/" replace />} />
            </Routes>
          </main>
          <footer className="border-t border-slate-200 bg-white py-4 text-center text-xs text-slate-500">
            LOK App v0.1 — Crowdsourced Civic Issue Reporting &amp; Resolution System
          </footer>
        </div>
      </BrowserRouter>
    </AuthProvider>
  );
}

export default App;
