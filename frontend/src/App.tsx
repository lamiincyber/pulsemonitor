import { LoaderCircle } from "lucide-react";
import { Navigate, Outlet, createBrowserRouter, useLocation } from "react-router";

import { AppLayout } from "@/components/layout/AppLayout";
import { DashboardPage } from "@/pages/DashboardPage";
import { IncidentsPage } from "@/pages/IncidentsPage";
import { MonitoringPage } from "@/pages/MonitoringPage";
import { NotFoundPage } from "@/pages/NotFoundPage";
import { NotificationsPage } from "@/pages/NotificationsPage";
import { PublicStatusPage } from "@/pages/PublicStatusPage";
import { ReportsPage } from "@/pages/ReportsPage";
import { SettingsPage } from "@/pages/SettingsPage";
import { StatusPageSettingsPage } from "@/pages/StatusPageSettingsPage";
import { LoginPage } from "@/pages/auth/LoginPage";
import { ForgotPasswordPage, ResetPasswordPage } from "@/pages/auth/PasswordRecoveryPages";
import { RegisterPage } from "@/pages/auth/RegisterPage";
import { ServiceDetailPage } from "@/pages/services/ServiceDetailPage";
import { EditServicePage, NewServicePage } from "@/pages/services/ServiceFormPage";
import { ServicesPage } from "@/pages/services/ServicesPage";
import { useAuth } from "@/providers/AuthProvider";

function FullScreenLoader() {
  return (
    <div className="grid min-h-dvh place-items-center">
      <LoaderCircle className="size-6 animate-spin text-primary" />
    </div>
  );
}

function RequireAuth() {
  const { isAuthenticated, isLoading } = useAuth();
  const location = useLocation();
  if (isLoading) return <FullScreenLoader />;
  if (!isAuthenticated) return <Navigate to="/login" replace state={{ from: location.pathname }} />;
  return <Outlet />;
}

function GuestOnly() {
  const { isAuthenticated, isLoading } = useAuth();
  if (isLoading) return <FullScreenLoader />;
  return isAuthenticated ? <Navigate to="/" replace /> : <Outlet />;
}

export const router = createBrowserRouter([
  { path: "/status/:slug", element: <PublicStatusPage /> },
  {
    element: <GuestOnly />,
    children: [
      { path: "/login", element: <LoginPage /> },
      { path: "/register", element: <RegisterPage /> },
      { path: "/forgot-password", element: <ForgotPasswordPage /> },
      { path: "/reset-password", element: <ResetPasswordPage /> },
    ],
  },
  {
    element: <RequireAuth />,
    children: [
      {
        element: <AppLayout />,
        children: [
          { index: true, element: <DashboardPage /> },
          { path: "services", element: <ServicesPage /> },
          { path: "services/new", element: <NewServicePage /> },
          { path: "services/:id", element: <ServiceDetailPage /> },
          { path: "services/:id/edit", element: <EditServicePage /> },
          { path: "monitoring", element: <MonitoringPage /> },
          { path: "incidents", element: <IncidentsPage /> },
          { path: "reports", element: <ReportsPage /> },
          { path: "status-page", element: <StatusPageSettingsPage /> },
          { path: "notifications", element: <NotificationsPage /> },
          { path: "settings", element: <SettingsPage /> },
          { path: "*", element: <NotFoundPage /> },
        ],
      },
    ],
  },
]);
