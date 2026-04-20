import type { ReactNode } from "react";
import type { PageKey } from "../App";

type AppLayoutProps = {
  children: ReactNode;
  currentPage: PageKey;
  onNavigate: (page: PageKey) => void;
  pages: Record<PageKey, string>;
  apiStatus: string;
};

export default function AppLayout({ children, currentPage, onNavigate, pages, apiStatus }: AppLayoutProps) {
  return (
    <div className="app-shell">
      <aside className="sidebar">
        <div>
          <p className="eyebrow">Local research</p>
          <h1>stock_engine</h1>
        </div>
        <nav>
          {(Object.keys(pages) as PageKey[]).map((page) => (
            <button
              className={page === currentPage ? "active" : ""}
              key={page}
              onClick={() => onNavigate(page)}
              type="button"
            >
              {pages[page]}
            </button>
          ))}
        </nav>
        <p className={`status ${apiStatus}`}>API: {apiStatus}</p>
      </aside>
      <main>{children}</main>
    </div>
  );
}
