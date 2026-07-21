import type { ChangeEvent, FormEvent } from "react";
import { useState } from "react";

import { marketingAgentApi } from "../../infrastructure/api/marketingAgentApi";
import { WorkspaceSidebar, type WorkspaceRoute } from "../components/WorkspaceSidebar";

type SectionRoute = Exclude<WorkspaceRoute, "/campaigns" | "/business-dna">;

interface WorkspacePageProps {
  route: SectionRoute;
  websiteUrl: string;
  onNavigate: (route: WorkspaceRoute) => void;
}

const pageTitles: Record<SectionRoute, { title: string; subtitle: string }> = {
  "/overview": { title: "Overview", subtitle: "Your brand workspace at a glance" },
  "/catalog": { title: "Catalog", subtitle: "Products and services available for campaigns" },
  "/assets": { title: "Assets", subtitle: "Generated and uploaded campaign media" },
  "/photoshoot": { title: "Photoshoot", subtitle: "Create brand-aware product imagery" },
  "/brand-book": { title: "Brand Book", subtitle: "Reusable visual and messaging direction" },
  "/websites": { title: "Websites", subtitle: "Prepare an on-brand website brief" },
};

export function WorkspacePage({ route, websiteUrl, onNavigate }: WorkspacePageProps) {
  const heading = pageTitles[route];

  return (
    <main className="campaign-dashboard">
      <WorkspaceSidebar activeRoute={route} onNavigate={onNavigate} />
      <section className="campaign-workspace workspace-section-page">
        <header className="campaign-userbar">
          <button type="button" aria-label="More options">...</button>
          <span>D</span>
        </header>
        <header className="workspace-page-heading">
          <h1>{heading.title}</h1>
          <p>{heading.subtitle}</p>
        </header>
        <div className="workspace-page-content">
          {route === "/overview" && <OverviewContent websiteUrl={websiteUrl} onNavigate={onNavigate} />}
          {route === "/catalog" && <CatalogContent />}
          {route === "/assets" && <AssetsContent onNavigate={onNavigate} />}
          {route === "/photoshoot" && <PhotoshootContent websiteUrl={websiteUrl} />}
          {route === "/brand-book" && <BrandBookContent websiteUrl={websiteUrl} />}
          {route === "/websites" && <WebsitesContent websiteUrl={websiteUrl} />}
        </div>
      </section>
    </main>
  );
}

function OverviewContent({ websiteUrl, onNavigate }: { websiteUrl: string; onNavigate: (route: WorkspaceRoute) => void }) {
  const hostname = websiteUrl.replace(/^https?:\/\//, "").replace(/^www\./, "").split("/")[0];
  return (
    <>
      <section className="workspace-overview-hero">
        <div>
          <span>Active brand</span>
          <h2>{hostname || "Your business"}</h2>
          <a href={websiteUrl} target="_blank" rel="noreferrer">{websiteUrl}</a>
        </div>
        <button type="button" onClick={() => onNavigate("/campaigns")}>Create campaign</button>
      </section>
      <div className="workspace-action-grid">
        <WorkspaceAction title="Business DNA" detail="Review your brand profile" action="Open profile" onClick={() => onNavigate("/business-dna")} />
        <WorkspaceAction title="Campaigns" detail="Generate social campaign posters" action="Create" onClick={() => onNavigate("/campaigns")} />
        <WorkspaceAction title="Photoshoot" detail="Create product-focused imagery" action="Start" onClick={() => onNavigate("/photoshoot")} />
      </div>
    </>
  );
}

function WorkspaceAction({ title, detail, action, onClick }: { title: string; detail: string; action: string; onClick: () => void }) {
  return (
    <article className="workspace-action-card">
      <span>{title.slice(0, 1)}</span>
      <h3>{title}</h3>
      <p>{detail}</p>
      <button type="button" onClick={onClick}>{action}</button>
    </article>
  );
}

function CatalogContent() {
  const [items, setItems] = useState(["Primary service", "Featured offer"]);
  const [newItem, setNewItem] = useState("");

  function addItem(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!newItem.trim()) return;
    setItems((current) => [...current, newItem.trim()]);
    setNewItem("");
  }

  return (
    <section className="workspace-tool-panel">
      <form className="catalog-add-form" onSubmit={addItem}>
        <input value={newItem} onChange={(event) => setNewItem(event.target.value)} placeholder="Product or service name" />
        <button type="submit">Add item</button>
      </form>
      <div className="catalog-grid">
        {items.map((item, index) => (
          <article key={`${item}-${index}`}>
            <div>{item.slice(0, 1).toUpperCase()}</div>
            <h3>{item}</h3>
            <button type="button" onClick={() => setItems((current) => current.filter((_, itemIndex) => itemIndex !== index))}>Remove</button>
          </article>
        ))}
      </div>
    </section>
  );
}

function AssetsContent({ onNavigate }: { onNavigate: (route: WorkspaceRoute) => void }) {
  return (
    <section className="workspace-empty-state">
      <span>A</span>
      <h2>No saved assets yet</h2>
      <p>Generated campaign and photoshoot images will be collected here.</p>
      <button type="button" onClick={() => onNavigate("/campaigns")}>Create first campaign</button>
    </section>
  );
}

function PhotoshootContent({ websiteUrl }: { websiteUrl: string }) {
  const [prompt, setPrompt] = useState("Create a clean studio product image with professional lighting.");
  const [fileName, setFileName] = useState("");
  const [imageUrl, setImageUrl] = useState("");
  const [status, setStatus] = useState("");
  const [loading, setLoading] = useState(false);

  function selectImage(event: ChangeEvent<HTMLInputElement>) {
    setFileName(event.target.files?.[0]?.name ?? "");
  }

  async function generate(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setLoading(true);
    setStatus("Creating product image...");
    try {
      const dna = await marketingAgentApi.generateBrandDna({ websiteUrl });
      const result = await marketingAgentApi.generatePoster({
        clientDemand: `${prompt} ${fileName ? `Reference product: ${fileName}.` : ""}`,
        brandContext: `Business: ${dna.businessName}\nTone: ${dna.tone}\nColors: ${dna.colors.join(", ")}`,
        campaignGoal: "Studio-quality product photoshoot",
        callToAction: "",
        websiteUrl,
      });
      setImageUrl(result.imageDataUrl);
      setStatus("Photoshoot image ready.");
    } catch (error) {
      setStatus(error instanceof Error ? error.message : "Photoshoot generation failed.");
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="photoshoot-layout">
      <form className="workspace-tool-panel photoshoot-form" onSubmit={generate}>
        <label>Product image<input type="file" accept="image/*" onChange={selectImage} /></label>
        <label>Creative direction<textarea value={prompt} onChange={(event) => setPrompt(event.target.value)} /></label>
        <button type="submit" disabled={loading}>{loading ? "Creating..." : "Generate photoshoot"}</button>
        <p role="status">{status}</p>
      </form>
      <section className="photoshoot-result">
        {imageUrl ? <img src={imageUrl} alt="AI generated product photoshoot" /> : <span>Product image preview</span>}
      </section>
    </div>
  );
}

function BrandBookContent({ websiteUrl }: { websiteUrl: string }) {
  const [profile, setProfile] = useState<{ businessName: string; tone: string; audience: string; colors: string[] } | null>(null);
  const [status, setStatus] = useState("");

  async function analyze() {
    setStatus("Building brand book...");
    try {
      const dna = await marketingAgentApi.generateBrandDna({ websiteUrl });
      setProfile(dna);
      setStatus("Brand book ready.");
    } catch (error) {
      setStatus(error instanceof Error ? error.message : "Brand book generation failed.");
    }
  }

  return (
    <section className="workspace-tool-panel brand-book-panel">
      <div className="brand-book-title">
        <div className="generated-wordmark">{profile?.businessName.slice(0, 2).toUpperCase() || "AI"}</div>
        <div><h2>{profile?.businessName || "Your brand book"}</h2><p>{status || "Generate reusable brand direction from the connected website."}</p></div>
        <button type="button" onClick={analyze}>Generate brand book</button>
      </div>
      <div className="brand-book-grid">
        <article><h3>Tone of voice</h3><p>{profile?.tone || "Generated tone will appear here."}</p></article>
        <article><h3>Audience</h3><p>{profile?.audience || "Generated audience will appear here."}</p></article>
        <article className="brand-book-colors"><h3>Color palette</h3><div>{(profile?.colors || ["#c9da70", "#19483f", "#353839", "#f5f1e8"]).map((color) => <span key={color} style={{ background: color }} title={color} />)}</div></article>
      </div>
    </section>
  );
}

function WebsitesContent({ websiteUrl }: { websiteUrl: string }) {
  const [brief, setBrief] = useState("Create a clear homepage that introduces the brand, key services, and a strong call to action.");
  const [savedBrief, setSavedBrief] = useState("");
  return (
    <div className="website-builder-layout">
      <form className="workspace-tool-panel photoshoot-form" onSubmit={(event) => { event.preventDefault(); setSavedBrief(brief.trim()); }}>
        <label>Connected website<input value={websiteUrl} readOnly /></label>
        <label>Website brief<textarea value={brief} onChange={(event) => setBrief(event.target.value)} /></label>
        <button type="submit">Prepare website brief</button>
      </form>
      <section className="website-brief-preview">
        <span>WEBSITE BRIEF</span>
        <h2>{savedBrief ? "Brief ready" : "New website"}</h2>
        <p>{savedBrief || "Your prepared website direction will appear here."}</p>
      </section>
    </div>
  );
}
