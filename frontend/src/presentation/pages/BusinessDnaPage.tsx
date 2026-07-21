import type { FormEvent } from "react";
import { useEffect, useMemo, useState } from "react";

import { marketingAgentApi } from "../../infrastructure/api/marketingAgentApi";

interface BusinessDnaPageProps {
  websiteUrl: string;
  onBack: () => void;
  onCreateCampaign: () => void;
}

interface BusinessDna {
  businessName: string;
  tone: string;
  audience: string;
  sourceSummary: string;
  colors: string[];
}

type DnaField = keyof Pick<BusinessDna, "businessName" | "tone" | "audience" | "sourceSummary">;

export function BusinessDnaPage({ websiteUrl, onBack, onCreateCampaign }: BusinessDnaPageProps) {
  const [activeTab, setActiveTab] = useState<"overview" | "details">("overview");
  const [dna, setDna] = useState<BusinessDna>(() => fallbackDna(websiteUrl));
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [editingField, setEditingField] = useState<DnaField | null>(null);
  const [draftValue, setDraftValue] = useState("");
  const [message, setMessage] = useState("");
  const [agentReply, setAgentReply] = useState(
    "Your Business DNA is ready. Review the details and adjust anything before creating a campaign."
  );

  useEffect(() => {
    let active = true;
    setLoading(true);
    setError("");

    marketingAgentApi
      .generateBrandDna({ websiteUrl })
      .then((result) => {
        if (active) setDna(result);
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

  const toneTags = useMemo(() => toTags(dna.tone, ["Professional", "Clear", "Inspiring"]), [dna.tone]);
  const audienceTags = useMemo(() => toTags(dna.audience, ["Customers", "Decision makers"]), [dna.audience]);
  const aestheticTags = ["modern", "focused", "trustworthy", "professional"];
  const brandValues = ["Clarity", "Innovation", "Trust", "Impact"];

  function beginEdit(field: DnaField) {
    setEditingField(field);
    setDraftValue(dna[field]);
  }

  function saveEdit() {
    if (editingField && draftValue.trim()) {
      setDna((current) => ({ ...current, [editingField]: draftValue.trim() }));
      setAgentReply("Your changes have been saved to this Business DNA.");
    }
    setEditingField(null);
  }

  function sendMessage(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!message.trim()) return;
    setAgentReply(`I have noted your request: "${message.trim()}". I will use it when creating your campaign.`);
    setMessage("");
  }

  return (
    <main className="business-dna-screen">
      <header className="dna-topbar">
        <button className="dna-back-button" type="button" onClick={onBack} aria-label="Back to onboarding">
          <span aria-hidden="true">&larr;</span> Back
        </button>
        <div className="dna-user-actions" aria-label="User menu">
          <button type="button" aria-label="More options">...</button>
          <span>D</span>
        </div>
      </header>

      <section className="dna-review-layout">
        <div className="dna-review-main">
          <header className="dna-review-heading">
            <h1>Your Business DNA</h1>
            <p>Review the brand intelligence that will shape your campaigns, posters, and content.</p>
          </header>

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
              <span>{loading ? "Generating Business DNA..." : "100% complete"}</span>
              <div><i style={{ width: loading ? "64%" : "100%" }} /></div>
            </div>
            <button type="button" onClick={onCreateCampaign} disabled={loading}>Let's go</button>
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
            <p>Take a look at your Business DNA and make sure you are happy with everything before moving on.</p>
          </div>
          <div className="agent-actions">
            <button type="button" onClick={onCreateCampaign}>Create Campaigns <span>&rarr;</span></button>
            <button type="button" onClick={() => setAgentReply("Product photoshoots will use your colors, tone, and visual direction.")}>Create Photoshoot <span>&rarr;</span></button>
            <button type="button" onClick={() => setAgentReply("Website generation will use this profile as its creative brief.")}>Create Website <span>&rarr;</span></button>
          </div>
          <form className="agent-message-form" onSubmit={sendMessage}>
            <input
              value={message}
              onChange={(event) => setMessage(event.target.value)}
              placeholder="Enter your message"
              aria-label="Message the marketing agent"
            />
            <button type="submit" aria-label="Send message">&rarr;</button>
          </form>
        </aside>
      </section>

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

function BrandOverview({ dna, websiteUrl, onEdit }: { dna: BusinessDna; websiteUrl: string; onEdit: (field: DnaField) => void }) {
  return (
    <div className="dna-overview-grid">
      <section className="dna-info-card dna-name-card">
        <button className="dna-edit-button" type="button" onClick={() => onEdit("businessName")}>Edit</button>
        <h2>{dna.businessName}</h2>
        <a href={websiteUrl} target="_blank" rel="noreferrer">{websiteUrl}</a>
      </section>
      <section className="dna-info-card dna-logo-card">
        <div className="generated-wordmark">{initials(dna.businessName)}</div>
        <div><strong>{dna.businessName}</strong><small>AI-generated brand profile</small></div>
      </section>
      <section className="dna-info-card dna-font-card">
        <h3>Fonts</h3>
        <div><span className="serif-sample">Aa</span><strong>Georgia</strong></div>
        <div><span>Aa</span><strong>Inter</strong></div>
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
