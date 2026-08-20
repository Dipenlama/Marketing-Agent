import type { FormEvent } from "react";
import { useEffect, useMemo, useState } from "react";

import type { BrandDna as BusinessDna } from "../../domain/brandDna";
import { loadBrandDna, saveBrandDna } from "../../domain/brandDna";
import { savePendingCampaignPrompt } from "../../domain/campaign";
import { marketingAgentApi } from "../../infrastructure/api/marketingAgentApi";
import { UserMenu } from "../components/UserMenu";

interface BusinessDnaPageProps {
  websiteUrl: string;
  onBack: () => void;
  onCreateCampaign: () => void;
  onOpenProfile: () => void;
}

type DnaField = keyof Pick<BusinessDna, "businessName" | "tone" | "audience" | "sourceSummary">;

export function BusinessDnaPage({ websiteUrl, onBack, onCreateCampaign, onOpenProfile }: BusinessDnaPageProps) {
  const [activeTab, setActiveTab] = useState<"overview" | "details">("overview");
  const [dna, setDna] = useState<BusinessDna>(() => loadBrandDna(websiteUrl) || fallbackDna(websiteUrl));
  const [loading, setLoading] = useState(true);
  const [analysisStage, setAnalysisStage] = useState(0);
  const [error, setError] = useState("");
  const [editingField, setEditingField] = useState<DnaField | null>(null);
  const [draftValue, setDraftValue] = useState("");
  const [message, setMessage] = useState("");
  const [agentReply, setAgentReply] = useState(
    "Review the extracted identity below. Your approval makes it the source of truth for campaign generation."
  );
  const [agentBusy, setAgentBusy] = useState(false);

  useEffect(() => {
    let active = true;
    setLoading(true);
    setError("");

    marketingAgentApi
      .generateBrandDna({ websiteUrl })
      .then((result) => {
        if (active) {
          setDna(result);
          saveBrandDna(websiteUrl, result);
        }
      })
      .catch((requestError: unknown) => {
        if (active) {
          setError(requestError instanceof Error ? requestError.message : "Could not load AI Business DNA.");
        }
      })
      .finally(() => {
        if (active) setLoading(false);
      });

    return () => {
      active = false;
    };
  }, [websiteUrl]);

  useEffect(() => {
    if (!loading) return;
    setAnalysisStage(0);
    const interval = window.setInterval(() => {
      setAnalysisStage((current) => Math.min(current + 1, analysisSteps.length - 1));
    }, 2400);
    return () => window.clearInterval(interval);
  }, [loading]);

  const toneTags = useMemo(() => toTags(dna.tone, ["Professional", "Clear", "Inspiring"]), [dna.tone]);
  const audienceTags = useMemo(() => toTags(dna.audience, ["Customers", "Decision makers"]), [dna.audience]);
  const aestheticTags = toTags(dna.visualStyle, ["modern", "focused", "trustworthy"]);
  const brandValues = dna.brandValues.length ? dna.brandValues : ["Clarity", "Trust", "Impact"];

  function beginEdit(field: DnaField) {
    setEditingField(field);
    setDraftValue(dna[field]);
  }

  function saveEdit() {
    if (editingField && draftValue.trim()) {
      setDna((current) => {
        const updated = { ...current, [editingField]: draftValue.trim() };
        saveBrandDna(websiteUrl, updated);
        return updated;
      });
      setAgentReply("Your changes have been saved to this Business DNA.");
    }
    setEditingField(null);
  }

  function sendMessage(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const text = message.trim();
    if (!text || agentBusy) return;
    setMessage("");
    setAgentBusy(true);
    setAgentReply("Thinking...");

    marketingAgentApi
      .chatWithDnaAgent({
        message: text,
        businessName: dna.businessName,
        tone: dna.tone,
        audience: dna.audience,
        sourceSummary: dna.sourceSummary,
      })
      .then(({ reply, intent, campaignBrief, updates }) => {
        if (Object.keys(updates).length) {
          setDna((current) => {
            const updated = { ...current, ...updates };
            saveBrandDna(websiteUrl, updated);
            return updated;
          });
        }
        setAgentReply(reply);
        if (intent === "campaign") {
          savePendingCampaignPrompt(websiteUrl, campaignBrief || text);
          onCreateCampaign();
        }
      })
      .catch((requestError: unknown) => {
        setAgentReply(
          requestError instanceof Error
            ? `I couldn't process that: ${requestError.message}`
            : "I couldn't process that request. Please try again."
        );
      })
      .finally(() => setAgentBusy(false));
  }

  return (
    <main className="business-dna-screen">
      <header className="dna-topbar">
        <button className="dna-back-button" type="button" onClick={onBack} aria-label="Back to onboarding">
          <span aria-hidden="true">&larr;</span> Back
        </button>
        <div className="dna-user-actions" aria-label="User menu">
          <UserMenu compact onOpenProfile={onOpenProfile} />
        </div>
      </header>

      <section className="dna-review-layout">
        <div className="dna-review-main">
          <header className="dna-review-heading">
            <span className="dna-setup-kicker">Step 2 of 2 · Brand review</span>
            <h1>Your Business DNA</h1>
            <p>Confirm the identity that will guide every campaign. You can return and update it later.</p>
          </header>

          <ol className="dna-setup-progress" aria-label="Business DNA setup progress" aria-live="polite">
            <li className="complete"><span>1</span><div><strong>Website connected</strong><small>{websiteUrl}</small></div></li>
            <li className={loading ? "active" : error ? "error" : "complete"}>
              <span>2</span><div><strong>Brand extracted</strong><small>{loading ? "Analyzing colors, voice, logo, and audience" : error ? "Starter profile shown — review carefully" : "Identity signals are ready"}</small></div>
            </li>
            <li className={!loading ? "active" : ""}><span>3</span><div><strong>Your approval</strong><small>Confirm this DNA before campaign creation</small></div></li>
          </ol>

          {error && <div className="dna-review-notice">AI connection failed, so a starter profile is shown. {error}</div>}

          <div className="dna-tabs" role="tablist" aria-label="Business DNA sections">
            <button
              className={activeTab === "overview" ? "active" : ""}
              type="button"
              role="tab"
              aria-selected={activeTab === "overview"}
              onClick={() => setActiveTab("overview")}
            >
              Brand Overview
            </button>
            <button
              className={activeTab === "details" ? "active" : ""}
              type="button"
              role="tab"
              aria-selected={activeTab === "details"}
              onClick={() => setActiveTab("details")}
            >
              Business Details
            </button>
          </div>

          <div className={`dna-tab-content ${loading ? "is-loading" : ""}`}>
            {activeTab === "overview" ? (
              <BrandOverview dna={dna} websiteUrl={websiteUrl} onEdit={beginEdit} />
            ) : (
              <BusinessDetails
                dna={dna}
                toneTags={toneTags}
                audienceTags={audienceTags}
                aestheticTags={aestheticTags}
                brandValues={brandValues}
                onEdit={beginEdit}
              />
            )}
          </div>

          <footer className="dna-progress-footer">
            <div>
              <span>{loading ? "Building your brand profile" : "Ready for your review"}</span>
              <small>{loading ? "This usually takes under a minute." : "Approval unlocks brand-aware campaign creation."}</small>
            </div>
            <button type="button" onClick={onCreateCampaign} disabled={loading}>Approve DNA &amp; create campaign</button>
          </footer>
        </div>

        <aside className="dna-agent-panel" aria-label="Marketing agent">
          <header>
            <span className="agent-mark">AI</span>
            <strong>IMA Agent</strong>
          </header>
          <div className="agent-copy">
            <p>Hi, I am your AI marketing agent. Our first shared goal is building a reliable brand profile.</p>
            <p>{agentReply}</p>
            <p>Approval keeps campaign colors, voice, imagery, and messaging anchored to this reviewed profile.</p>
          </div>
          <div className="agent-actions">
            <button type="button" onClick={onCreateCampaign} disabled={loading}>Approve &amp; create campaign <span>&rarr;</span></button>
          </div>
          <form className="agent-message-form" onSubmit={sendMessage}>
            <input
              value={message}
              onChange={(event) => setMessage(event.target.value)}
              placeholder="Enter your message"
              aria-label="Message the marketing agent"
              disabled={agentBusy}
            />
            <button type="submit" aria-label="Send message" disabled={agentBusy}>&rarr;</button>
          </form>
        </aside>
      </section>

      {loading && <BrandAnalysisModal websiteUrl={websiteUrl} activeStage={analysisStage} />}

      {editingField && (
        <div className="dna-edit-backdrop" role="presentation" onMouseDown={() => setEditingField(null)}>
          <section className="dna-edit-dialog" role="dialog" aria-modal="true" onMouseDown={(event) => event.stopPropagation()}>
            <h2>Edit {fieldLabel(editingField)}</h2>
            {editingField === "sourceSummary" ? (
              <textarea value={draftValue} onChange={(event) => setDraftValue(event.target.value)} autoFocus />
            ) : (
              <input value={draftValue} onChange={(event) => setDraftValue(event.target.value)} autoFocus />
            )}
            <div>
              <button type="button" onClick={() => setEditingField(null)}>Cancel</button>
              <button type="button" onClick={saveEdit}>Save changes</button>
            </div>
          </section>
        </div>
      )}
    </main>
  );
}

const analysisSteps = [
  "Connecting to your website",
  "Finding colors, fonts, and logo",
  "Understanding voice and audience",
  "Preparing your Business DNA",
];

function BrandAnalysisModal({ websiteUrl, activeStage }: { websiteUrl: string; activeStage: number }) {
  const hostname = websiteUrl.replace(/^https?:\/\//, "").replace(/^www\./, "").split("/")[0];
  return (
    <div className="dna-analysis-backdrop" role="presentation">
      <section className="dna-analysis-dialog" role="dialog" aria-modal="true" aria-labelledby="dna-analysis-title" aria-describedby="dna-analysis-description" aria-busy="true">
        <div className="dna-analysis-symbol" aria-hidden="true"><span /><i /></div>
        <span className="dna-analysis-kicker">Business DNA analysis</span>
        <h2 id="dna-analysis-title">Learning what makes your brand recognizable</h2>
        <p id="dna-analysis-description">We are reviewing <strong>{hostname || "your website"}</strong>. Keep this window open while the identity is prepared.</p>
        <div className="dna-analysis-progress" aria-hidden="true"><i /></div>
        <ol aria-live="polite">
          {analysisSteps.map((step, index) => (
            <li className={index < activeStage ? "complete" : index === activeStage ? "active" : ""} key={step}>
              <span>{index < activeStage ? "OK" : index + 1}</span><strong>{step}</strong>
            </li>
          ))}
        </ol>
        <small>Analysis time depends on the size and availability of the website.</small>
      </section>
    </div>
  );
}

function BrandOverview({ dna, websiteUrl, onEdit }: { dna: BusinessDna; websiteUrl: string; onEdit: (field: DnaField) => void }) {
  return (
    <div className="dna-overview-grid">
      <section className="dna-info-card dna-name-card">
        <button className="dna-edit-button" type="button" onClick={() => onEdit("businessName")}>Edit</button>
        <h2>{dna.businessName}</h2>
        <a href={websiteUrl} target="_blank" rel="noreferrer">{websiteUrl}</a>
      </section>
      <section className="dna-info-card dna-logo-card">
        {dna.logoUrl
          ? <img src={dna.logoUrl} alt={`${dna.businessName} logo`} />
          : <div className="generated-wordmark">{initials(dna.businessName)}</div>}
        <div><strong>{dna.businessName}</strong><small>Scraped website identity</small></div>
      </section>
      <section className="dna-info-card dna-font-card">
        <h3>Fonts</h3>
        {(dna.fonts.length ? dna.fonts : ["Georgia", "Arial"]).slice(0, 2).map((font) => (
          <div key={font}><span style={{ fontFamily: font }}>Aa</span><strong>{font}</strong></div>
        ))}
      </section>
      <section className="dna-info-card dna-color-card">
        <h3>Colors</h3>
        <div className="dna-color-swatches">
          {dna.colors.map((color) => <span key={color} style={{ backgroundColor: color }} title={color} />)}
        </div>
      </section>
    </div>
  );
}

function BusinessDetails({ dna, toneTags, audienceTags, aestheticTags, brandValues, onEdit }: {
  dna: BusinessDna;
  toneTags: string[];
  audienceTags: string[];
  aestheticTags: string[];
  brandValues: string[];
  onEdit: (field: DnaField) => void;
}) {
  return (
    <div className="dna-details-grid">
      <DnaDetailCard title="Audience" tags={audienceTags} onEdit={() => onEdit("audience")} />
      <DnaDetailCard title="Brand values" tags={brandValues} />
      <DnaDetailCard title="Brand aesthetic" tags={aestheticTags} />
      <DnaDetailCard title="Brand tone of voice" tags={toneTags} onEdit={() => onEdit("tone")} />
      <section className="dna-info-card dna-summary-card">
        <button className="dna-edit-button" type="button" onClick={() => onEdit("sourceSummary")}>Edit</button>
        <h3>Business overview</h3>
        <p>{dna.sourceSummary}</p>
      </section>
    </div>
  );
}

function DnaDetailCard({ title, tags, onEdit }: { title: string; tags: string[]; onEdit?: () => void }) {
  return (
    <section className="dna-info-card dna-detail-card">
      {onEdit && <button className="dna-edit-button" type="button" onClick={onEdit}>Edit</button>}
      <h3>{title}</h3>
      <div className="dna-tag-list">{tags.map((tag) => <span key={tag}>{tag}</span>)}</div>
    </section>
  );
}

function fallbackDna(websiteUrl: string): BusinessDna {
  const host = websiteUrl.replace(/^https?:\/\//, "").replace(/^www\./, "").split("/")[0];
  const name = host.split(".")[0].replace(/[-_]+/g, " ");
  return {
    businessName: name ? name.replace(/\b\w/g, (letter) => letter.toUpperCase()) : "Your Business",
    tone: "Professional, clear, inspiring",
    audience: "Customers and decision makers",
    sourceSummary: "A modern business focused on delivering useful products and services to its audience.",
    colors: ["#c8d878", "#1a3430", "#353839", "#f4f0e5"],
    fonts: ["Georgia", "Arial"],
    logoUrl: "",
    visualStyle: "Modern, focused, trustworthy",
    brandValues: ["Clarity", "Trust", "Impact"],
  };
}

function toTags(value: string, fallback: string[]) {
  const tags = value.split(/[,;/|]+/).map((item) => item.trim()).filter(Boolean).slice(0, 5);
  return tags.length > 1 ? tags : fallback;
}

function initials(name: string) {
  return name.split(/\s+/).filter(Boolean).slice(0, 3).map((word) => word[0]).join("").toUpperCase();
}

function fieldLabel(field: DnaField) {
  return { businessName: "business name", tone: "tone of voice", audience: "audience", sourceSummary: "business overview" }[field];
}
