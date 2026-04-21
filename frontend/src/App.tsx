import { useEffect, useState } from "react";
import AppLayout from "./layouts/AppLayout";
import Backtests from "./pages/Backtests";
import Reports from "./pages/Reports";
import Settings from "./pages/Settings";

export type PageKey = "topPicks" | "reports" | "settings";

const pages: Record<PageKey, string> = {
  topPicks: "Top Picks",
  reports: "Reports",
  settings: "Settings"
};

export default function App() {
  const [page, setPage] = useState<PageKey>("topPicks");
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
      case "reports":
        return <Reports />;
      case "settings":
        return <Settings />;
      default:
        return <Backtests />;
    }
  };

  return (
    <AppLayout currentPage={page} onNavigate={setPage} pages={pages} apiStatus={apiStatus}>
      {renderPage()}
    </AppLayout>
  );
}
