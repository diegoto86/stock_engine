import { useEffect, useState } from "react";
import AppLayout from "./layouts/AppLayout";
import Backtests from "./pages/Backtests";
import Dashboard from "./pages/Dashboard";
import Opportunities from "./pages/Opportunities";
import Reports from "./pages/Reports";
import Settings from "./pages/Settings";
import StockDetail from "./pages/StockDetail";

export type PageKey = "dashboard" | "opportunities" | "stock" | "backtests" | "reports" | "settings";

const pages: Record<PageKey, string> = {
  dashboard: "Dashboard",
  opportunities: "Opportunities",
  stock: "Stock Detail",
  backtests: "Backtests",
  reports: "Reports",
  settings: "Settings"
};

export default function App() {
  const [page, setPage] = useState<PageKey>("dashboard");
  const [apiStatus, setApiStatus] = useState("checking");

  useEffect(() => {
    const apiBaseUrl = import.meta.env.VITE_API_BASE_URL ?? "http://localhost:8000";
    fetch(`${apiBaseUrl}/api/v1/health`)
      .then((response) => (response.ok ? response.json() : Promise.reject(response.statusText)))
      .then(() => setApiStatus("online"))
      .catch(() => setApiStatus("offline"));
  }, []);

  const renderPage = () => {
    switch (page) {
      case "opportunities":
        return <Opportunities />;
      case "stock":
        return <StockDetail />;
      case "backtests":
        return <Backtests />;
      case "reports":
        return <Reports />;
      case "settings":
        return <Settings />;
      default:
        return <Dashboard apiStatus={apiStatus} />;
    }
  };

  return (
    <AppLayout currentPage={page} onNavigate={setPage} pages={pages} apiStatus={apiStatus}>
      {renderPage()}
    </AppLayout>
  );
}
