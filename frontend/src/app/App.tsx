import { useState } from "react";

import { DashboardPage } from "../presentation/pages/DashboardPage";
import { LandingPage } from "../presentation/pages/LandingPage";

export function App() {
  const [page, setPage] = useState<"landing" | "dashboard">("landing");
  const [initialWebsiteUrl, setInitialWebsiteUrl] = useState("");

  return page === "landing" ? (
    <LandingPage
      onOpenDashboard={(websiteUrl = "") => {
        setInitialWebsiteUrl(websiteUrl);
        setPage("dashboard");
      }}
    />
  ) : (
    <DashboardPage initialWebsiteUrl={initialWebsiteUrl} onBackHome={() => setPage("landing")} />
  );
}
