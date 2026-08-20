import { useEffect, useState } from "react";

import { AUTH_TOKEN_KEY, clearAuth, loadAuthUser, storeAuth, storeAuthUser, type AuthUser } from "../domain/auth";
import { isBrandDnaReviewed, markBrandDnaReviewed } from "../domain/brandDna";
import { marketingAgentApi } from "../infrastructure/api/marketingAgentApi";
import type { WorkspaceRoute } from "../presentation/components/WorkspaceSidebar";
import { AuthPage } from "../presentation/pages/AuthPage";
import { BusinessDnaPage } from "../presentation/pages/BusinessDnaPage";
import { CampaignsPage } from "../presentation/pages/CampaignsPage";
import { LandingPage } from "../presentation/pages/LandingPage";
import { ProfilePage } from "../presentation/pages/ProfilePage";
import { WorkspacePage } from "../presentation/pages/WorkspacePage";

type AuthRoute = "/login" | "/signup";
type AppRoute = "/" | AuthRoute | WorkspaceRoute;
type SectionRoute = Exclude<WorkspaceRoute, "/campaigns" | "/business-dna" | "/profile">;

const workspaceRoutes: WorkspaceRoute[] = [
  "/overview",
  "/business-dna",
  "/campaigns",
  "/brand-book",
  "/profile",
];

export function App() {
  const [websiteUrl, setWebsiteUrl] = useState(() =>
    window.localStorage.getItem("ima.websiteUrl") || "https://softwarica.edu.np/"
  );
  const [route, setRoute] = useState<AppRoute>(getCurrentRoute);
  const [user, setUser] = useState<AuthUser | null>(loadAuthUser);
  const [authReady, setAuthReady] = useState(false);

  useEffect(() => {
    let cancelled = false;
    async function restoreSession() {
      if (!window.localStorage.getItem(AUTH_TOKEN_KEY)) {
        if (!cancelled) {
          clearAuth();
          setUser(null);
          moveToAuthRoute(getCurrentRoute() === "/signup" ? "/signup" : "/login");
          setAuthReady(true);
        }
        return;
      }
      try {
        const restored = await marketingAgentApi.getCurrentUser();
        if (cancelled) return;
        storeAuthUser(restored);
        setUser(restored);
        const current = getCurrentRoute();
        if (current === "/login" || current === "/signup") {
          window.history.replaceState({}, "", "/");
          setRoute("/");
        } else {
          setRoute(guardCampaignRoute(current, websiteUrl));
        }
      } catch {
        if (!cancelled) {
          clearAuth();
          setUser(null);
          moveToAuthRoute("/login");
        }
      } finally {
        if (!cancelled) setAuthReady(true);
      }
    }
    void restoreSession();
    return () => { cancelled = true; };
  }, []);

  useEffect(() => {
    function handlePopState() {
      const requested = getCurrentRoute();
      setRoute(user ? guardCampaignRoute(requested, websiteUrl) : requested === "/signup" ? "/signup" : "/login");
    }
    window.addEventListener("popstate", handlePopState);
    return () => window.removeEventListener("popstate", handlePopState);
  }, [user, websiteUrl]);

  function navigate(nextRoute: AppRoute) {
    if (!user && nextRoute !== "/login" && nextRoute !== "/signup") {
      moveToAuthRoute("/login");
      return;
    }
    const guardedRoute = guardCampaignRoute(nextRoute, websiteUrl);
    if (window.location.pathname !== guardedRoute) {
      window.history.pushState({}, "", guardedRoute);
    }
    setRoute(guardedRoute);
  }

  function moveToAuthRoute(nextRoute: AuthRoute) {
    window.history.replaceState({}, "", nextRoute);
    setRoute(nextRoute);
  }

  async function logout() {
    await marketingAgentApi.logout();
    clearAuth();
    setUser(null);
    window.history.pushState({}, "", "/login");
    setRoute("/login");
  }

  if (!authReady) {
    return <main className="auth-loading"><span>AI</span><p>Preparing your workspace</p></main>;
  }

  if (!user) {
    const mode = route === "/signup" ? "signup" : "login";
    return (
      <AuthPage
        mode={mode}
        onChangeMode={(nextMode) => {
          const nextRoute = nextMode === "signup" ? "/signup" : "/login";
          window.history.pushState({}, "", nextRoute);
          setRoute(nextRoute);
        }}
        onAuthenticated={(token, authenticatedUser) => {
          storeAuth(token, authenticatedUser);
          setUser(authenticatedUser);
          window.history.replaceState({}, "", "/");
          setRoute("/");
        }}
      />
    );
  }

  if (route === "/") {
    return (
      <LandingPage
        user={user}
        onOpenProfile={() => navigate("/profile")}
        onOpenDashboard={(nextWebsiteUrl = "") => {
          const selectedWebsite = nextWebsiteUrl || "https://softwarica.edu.np/";
          window.localStorage.setItem("ima.websiteUrl", selectedWebsite);
          setWebsiteUrl(selectedWebsite);
          window.history.pushState({}, "", "/business-dna");
          setRoute("/business-dna");
        }}
      />
    );
  }

  if (route === "/profile") {
    return (
      <ProfilePage
        user={user}
        onNavigate={navigate}
        onUpdated={(updated) => { storeAuthUser(updated); setUser(updated); }}
        onLogout={() => { void logout(); }}
      />
    );
  }

  return (
    <>
      <div style={{ display: route === "/campaigns" ? "contents" : "none" }}>
        <CampaignsPage websiteUrl={websiteUrl} onNavigate={navigate} active={route === "/campaigns"} />
      </div>

      {route === "/business-dna" && (
        <BusinessDnaPage
          websiteUrl={websiteUrl}
          onBack={() => navigate("/")}
          onOpenProfile={() => navigate("/profile")}
          onCreateCampaign={() => {
            markBrandDnaReviewed(websiteUrl);
            navigate("/campaigns");
          }}
        />
      )}

      {isSectionRoute(route) && (
        <WorkspacePage
          route={route}
          websiteUrl={websiteUrl}
          onNavigate={navigate}
          onBackToLanding={() => navigate("/")}
        />
      )}
    </>
  );
}

function getCurrentRoute(): AppRoute {
  const path = window.location.pathname.toLowerCase().replace(/\/$/, "") || "/";
  if (path === "/campaings") return "/campaigns";
  if (path === "/login" || path === "/signup") return path;
  return workspaceRoutes.includes(path as WorkspaceRoute) ? (path as WorkspaceRoute) : "/";
}

function isSectionRoute(route: AppRoute): route is SectionRoute {
  return workspaceRoutes.includes(route as WorkspaceRoute)
    && route !== "/campaigns"
    && route !== "/business-dna"
    && route !== "/profile";
}

function guardCampaignRoute(route: AppRoute, websiteUrl: string): AppRoute {
  return route === "/campaigns" && !isBrandDnaReviewed(websiteUrl) ? "/business-dna" : route;
}
