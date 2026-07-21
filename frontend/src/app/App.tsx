import { useEffect, useState } from "react";

import type { WorkspaceRoute } from "../presentation/components/WorkspaceSidebar";
import { BusinessDnaPage } from "../presentation/pages/BusinessDnaPage";
import { CampaignsPage } from "../presentation/pages/CampaignsPage";
import { LandingPage } from "../presentation/pages/LandingPage";
import { WorkspacePage } from "../presentation/pages/WorkspacePage";

type AppRoute = "/" | WorkspaceRoute;
type SectionRoute = Exclude<WorkspaceRoute, "/campaigns" | "/business-dna">;

const workspaceRoutes: WorkspaceRoute[] = [
  "/overview",
  "/business-dna",
  "/catalog",
  "/assets",
  "/campaigns",
  "/photoshoot",
  "/brand-book",
  "/websites",
];

export function App() {
  const [route, setRoute] = useState<AppRoute>(() => getCurrentRoute());
  const [websiteUrl, setWebsiteUrl] = useState(() =>
    window.localStorage.getItem("ima.websiteUrl") || "https://softwarica.edu.np/"
  );

  useEffect(() => {
    function handlePopState() {
      setRoute(getCurrentRoute());
    }
    window.addEventListener("popstate", handlePopState);
    return () => window.removeEventListener("popstate", handlePopState);
  }, []);

  function navigate(nextRoute: WorkspaceRoute) {
    if (window.location.pathname !== nextRoute) {
      window.history.pushState({}, "", nextRoute);
    }
    setRoute(nextRoute);
  }

  if (route === "/") {
    return (
      <LandingPage
        onOpenDashboard={(nextWebsiteUrl = "") => {
          const selectedWebsite = nextWebsiteUrl || "https://softwarica.edu.np/";
          window.localStorage.setItem("ima.websiteUrl", selectedWebsite);
          setWebsiteUrl(selectedWebsite);
          navigate("/campaigns");
        }}
      />
    );
  }

  return (
    <>
      <div style={{ display: route === "/campaigns" ? "contents" : "none" }}>
        <CampaignsPage websiteUrl={websiteUrl} onNavigate={navigate} />
      </div>

      {route === "/business-dna" && (
        <BusinessDnaPage
          websiteUrl={websiteUrl}
          onBack={() => navigate("/campaigns")}
          onCreateCampaign={() => navigate("/campaigns")}
        />
      )}

      {isSectionRoute(route) && (
        <WorkspacePage route={route} websiteUrl={websiteUrl} onNavigate={navigate} />
      )}
    </>
  );
}

function getCurrentRoute(): AppRoute {
  const path = window.location.pathname.toLowerCase().replace(/\/$/, "") || "/";
  if (path === "/campaings") return "/campaigns";
  return workspaceRoutes.includes(path as WorkspaceRoute) ? (path as WorkspaceRoute) : "/";
}

function isSectionRoute(route: AppRoute): route is SectionRoute {
  return route !== "/" && route !== "/campaigns" && route !== "/business-dna";
}
