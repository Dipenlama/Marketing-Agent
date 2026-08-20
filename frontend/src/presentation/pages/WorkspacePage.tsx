import { loadBrandDna } from "../../domain/brandDna";
import { BrandBookWorkspace } from "../components/BrandBookWorkspace";
import { UserMenu } from "../components/UserMenu";
import { WorkspaceBackButton } from "../components/WorkspaceBackButton";
import { WorkspaceSidebar, type WorkspaceRoute } from "../components/WorkspaceSidebar";

type SectionRoute = Exclude<WorkspaceRoute, "/campaigns" | "/business-dna" | "/profile">;

interface WorkspacePageProps {
  route: SectionRoute;
  websiteUrl: string;
  onNavigate: (route: WorkspaceRoute) => void;
  onBackToLanding: () => void;
}

const pageTitles: Record<SectionRoute, { title: string; subtitle: string }> = {
  "/overview": { title: "Overview", subtitle: "Your brand workspace at a glance" },
  "/brand-book": { title: "Brand Book", subtitle: "The practical guide generated from your reviewed Business DNA" },
};

export function WorkspacePage({ route, websiteUrl, onNavigate, onBackToLanding }: WorkspacePageProps) {
  const heading = pageTitles[route];
  const dna = loadBrandDna(websiteUrl);
  return (
    <main className="campaign-dashboard">
      <WorkspaceSidebar activeRoute={route} onNavigate={onNavigate} />
      <section className={`campaign-workspace workspace-section-page ${route === "/overview" ? "overview-page" : ""}`}>
        <header className="campaign-userbar"><UserMenu compact onOpenProfile={() => onNavigate("/profile")} /></header>
        <header className="workspace-page-heading">
          <WorkspaceBackButton
            onClick={route === "/overview" ? onBackToLanding : () => onNavigate("/overview")}
            label={route === "/overview" ? "Back to onboarding" : "Back to overview"}
          />
          <h1>{heading.title}</h1><p>{heading.subtitle}</p>
        </header>
        <div className="workspace-page-content">
          {route === "/overview" && <OverviewContent websiteUrl={websiteUrl} brandName={dna?.businessName || ""} onNavigate={onNavigate} />}
          {route === "/brand-book" && <BrandBookWorkspace dna={dna} websiteUrl={websiteUrl} onNavigate={onNavigate} />}
        </div>
      </section>
    </main>
  );
}

function OverviewContent({ websiteUrl, brandName, onNavigate }: { websiteUrl: string; brandName: string; onNavigate: (route: WorkspaceRoute) => void }) {
  const hostname = websiteUrl.replace(/^https?:\/\//, "").replace(/^www\./, "").split("/")[0];
  return (
    <>
      <section className="workspace-overview-hero"><div><span>Active brand</span><h2>{brandName || hostname || "Your business"}</h2><a href={websiteUrl} target="_blank" rel="noreferrer">{websiteUrl}</a></div><button type="button" onClick={() => onNavigate("/campaigns")}>Create campaign</button></section>
      <div className="workspace-action-grid">
        <WorkspaceAction mark="DNA" title="Business DNA" detail="Review the identity that guides every generated result." action="Review DNA" onClick={() => onNavigate("/business-dna")} />
        <WorkspaceAction mark="+" title="Campaigns" detail="Plan, generate, customize, approve, and export campaign assets." action="Create campaign" onClick={() => onNavigate("/campaigns")} />
        <WorkspaceAction mark="B" title="Brand Book" detail="Use or export your palette, typography, voice, and brand rules." action="Open guide" onClick={() => onNavigate("/brand-book")} />
      </div>
    </>
  );
}

function WorkspaceAction({ mark, title, detail, action, onClick }: { mark: string; title: string; detail: string; action: string; onClick: () => void }) {
  return <article className="workspace-action-card"><span>{mark}</span><h3>{title}</h3><p>{detail}</p><button type="button" onClick={onClick}>{action}</button></article>;
}
