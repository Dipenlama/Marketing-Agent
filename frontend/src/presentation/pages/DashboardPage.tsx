import type { FormEvent } from "react";
import { useEffect, useMemo, useState } from "react";

import { generateContent } from "../../application/generateContent";
import { ingestDocument } from "../../application/ingestDocument";
import type { GeneratedContent, OutputChannel } from "../../domain/content";
import type { DomainDocument } from "../../domain/domainDocument";
import { marketingAgentApi } from "../../infrastructure/api/marketingAgentApi";

interface DashboardPageProps {
  initialWebsiteUrl: string;
  onBackHome: () => void;
}

interface BrandDna {
  websiteUrl: string;
  clientId: string;
  businessName: string;
  tone: string;
  audience: string;
  colors: string[];
  sourceSummary: string;
}

interface CampaignIdea {
  title: string;
  goal: string;
  channel: OutputChannel;
  cta: string;
  keywords: string;
}

interface PosterSuggestion {
  title: string;
  description: string;
  prompt: string;
  imageDataUrl: string;
  mimeType: string;
}

export function DashboardPage({ initialWebsiteUrl, onBackHome }: DashboardPageProps) {
  const [apiStatus, setApiStatus] = useState<"checking" | "online" | "offline">("checking");
  const [statusMessage, setStatusMessage] = useState("Create Brand DNA, choose an idea, then generate assets.");
  const [brandDna, setBrandDna] = useState<BrandDna>(() => buildBrandDna(initialWebsiteUrl));
  const [documents, setDocuments] = useState<DomainDocument[]>([]);
  const [selectedIdea, setSelectedIdea] = useState<CampaignIdea>(campaignIdeas[0]);
  const [customPrompt, setCustomPrompt] = useState("");
  const [clientDemand, setClientDemand] = useState(
    "Create a simple campaign that feels trustworthy, clear, and suitable for social media."
  );
  const [maxWords, setMaxWords] = useState(110);
  const [draft, setDraft] = useState<GeneratedContent | null>(null);
  const [editableBody, setEditableBody] = useState("");
  const [clientFeedback, setClientFeedback] = useState("");
  const [posterSuggestions, setPosterSuggestions] = useState<PosterSuggestion[]>([]);
  const [isBuildingDna, setIsBuildingDna] = useState(false);
  const [isGenerating, setIsGenerating] = useState(false);
  const [isGeneratingFeedback, setIsGeneratingFeedback] = useState(false);
  const [isGeneratingPoster, setIsGeneratingPoster] = useState(false);

  const validationState = draft?.validation?.passed ? "Approved" : draft ? "Needs review" : "Waiting";
  const activeDocuments = documents.filter((document) => document.clientId === brandDna.clientId);
  const canGenerate = activeDocuments.length > 0 && !isGenerating;

  const evidenceCount = draft?.citations.length ?? 0;
  const estimatedChunks = useMemo(
    () =>
      Math.max(
        activeDocuments.reduce(
          (total, document) => total + Number(document.metadata.chunkEstimate ?? 1),
          0
        ),
        activeDocuments.length
      ),
    [activeDocuments]
  );

  useEffect(() => {
    let mounted = true;
    marketingAgentApi.healthCheck().then((isOnline) => {
      if (mounted) {
        setApiStatus(isOnline ? "online" : "offline");
      }
    });
    return () => {
      mounted = false;
    };
  }, []);

  useEffect(() => {
    if (initialWebsiteUrl) {
      setBrandDna(buildBrandDna(initialWebsiteUrl));
    }
  }, [initialWebsiteUrl]);

  async function handleBuildDna(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setIsBuildingDna(true);
    setDraft(null);
    setEditableBody("");
    setClientFeedback("");
    setPosterSuggestions([]);
    setStatusMessage("Generating Brand DNA with AI and indexing trusted source notes...");

    let nextDna = buildBrandDna(brandDna.websiteUrl);

    try {
      const aiDna = await marketingAgentApi.generateBrandDna({ websiteUrl: brandDna.websiteUrl });
      nextDna = {
        ...nextDna,
        businessName: aiDna.businessName,
        tone: aiDna.tone,
        audience: aiDna.audience,
        colors: aiDna.colors,
        sourceSummary: aiDna.sourceSummary,
      };
      setBrandDna(nextDna);

      const createdDocuments: DomainDocument[] = [];
      for (const source of buildDnaSources(nextDna)) {
        createdDocuments.push(await ingestSource(nextDna.clientId, source));
      }

      setDocuments((current) => [
        ...current.filter((document) => document.clientId !== nextDna.clientId),
        ...createdDocuments,
      ]);
      setStatusMessage(`AI Brand DNA ready for ${nextDna.businessName}. Choose a campaign idea.`);
    } catch (error) {
      setStatusMessage(getErrorMessage(error));
    } finally {
      setIsBuildingDna(false);
    }
  }

  async function handleGenerate(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setIsGenerating(true);
    setStatusMessage("Generating editable marketing asset with citations and validation...");

    try {
      const demand = clientDemand.trim();
      const content = await generateContent({
        clientId: brandDna.clientId,
        campaignGoal: [customPrompt.trim() || selectedIdea.goal, demand].filter(Boolean).join(" | "),
        channel: selectedIdea.channel,
        audiencePersona: brandDna.audience,
        callToAction: selectedIdea.cta,
        maxWords,
        requiredKeywords: selectedIdea.keywords
          .split(",")
          .map((keyword) => keyword.trim())
          .filter(Boolean),
      });

      setDraft(content);
      setEditableBody(content.body);
      setStatusMessage(content.validation?.summary ?? "Asset generated.");
    } catch (error) {
      setStatusMessage(getErrorMessage(error));
    } finally {
      setIsGenerating(false);
    }
  }

  async function handleGenerateFeedback() {
    if (!draft && !editableBody.trim()) {
      setStatusMessage("Generate or write an asset before asking Gemini for feedback.");
      return;
    }

    setIsGeneratingFeedback(true);
    setStatusMessage("Asking Gemini to review the asset against the client's demand...");
    try {
      const result = await marketingAgentApi.generateFeedback({
        clientDemand,
        draft: editableBody || draft?.body || "",
        brandContext: buildBrandContext(brandDna),
      });
      setClientFeedback(result.feedback);
      setStatusMessage("Gemini feedback is ready.");
    } catch (error) {
      setStatusMessage(getErrorMessage(error));
    } finally {
      setIsGeneratingFeedback(false);
    }
  }

  async function handleGeneratePoster() {
    setIsGeneratingPoster(true);
    setStatusMessage("Generating social media poster with Gemini...");
    try {
      const result = await marketingAgentApi.generatePosterSuggestions({
        clientDemand,
        brandContext: buildBrandContext(brandDna),
        campaignGoal: customPrompt.trim() || selectedIdea.goal,
        callToAction: selectedIdea.cta,
        websiteUrl: brandDna.websiteUrl,
      });
      setPosterSuggestions(result.suggestions);
      setStatusMessage("Social media poster suggestions generated from Business DNA.");
    } catch (error) {
      setStatusMessage(getErrorMessage(error));
    } finally {
      setIsGeneratingPoster(false);
    }
  }

  function handleDownloadPoster(suggestion: PosterSuggestion, index: number) {
    if (!suggestion.imageDataUrl) {
      setStatusMessage("Generate a poster before downloading.");
      return;
    }

    const link = document.createElement("a");
    link.href = suggestion.imageDataUrl;
    link.download = `${brandDna.clientId}-social-poster-${index + 1}.${suggestion.mimeType.includes("svg") ? "svg" : "png"}`;
    link.click();
  }

  async function handleCopyAsset() {
    if (!draft) {
      setStatusMessage("Generate an asset before copying.");
      return;
    }

    try {
      await navigator.clipboard.writeText(buildExportText({ ...draft, body: editableBody }));
      setStatusMessage("Editable asset, citations, validation, and audit log copied.");
    } catch {
      setStatusMessage("Browser blocked copy. Select the asset text manually.");
    }
  }

  function handleDownloadAsset() {
    if (!draft) {
      setStatusMessage("Generate an asset before exporting.");
      return;
    }

    const blob = new Blob([buildExportText({ ...draft, body: editableBody })], {
      type: "text/markdown;charset=utf-8",
    });
    const url = URL.createObjectURL(blob);
    const link = document.createElement("a");
    link.href = url;
    link.download = `${brandDna.clientId}-${selectedIdea.channel}-asset.md`;
    link.click();
    URL.revokeObjectURL(url);
    setStatusMessage("Marketing asset downloaded as Markdown.");
  }

  return (
    <main className="dashboard-shell pomelli-workspace">
      <aside className="sidebar" aria-label="Dashboard navigation">
        <button className="brand sidebar-brand" type="button" onClick={onBackHome}>
          <span className="brand-mark">IMA</span>
          <span>Marketing Agent</span>
        </button>
        <nav className="side-nav">
          <a className="active" href="#dna">Brand DNA</a>
          <a href="#ideas">Ideas</a>
          <a href="#assets">Assets</a>
        </nav>
      </aside>

      <section className="dashboard-main">
        <header className="dashboard-header">
          <div>
            <p className="eyebrow">Campaign builder</p>
            <h1>Build on-brand assets from trusted sources</h1>
          </div>
          <button className="ghost-button" type="button" onClick={onBackHome}>
            Back home
          </button>
        </header>

        <section className={`status-banner status-${apiStatus}`} role="status">
          <span>{statusMessage}</span>
          <strong>API {apiStatus === "checking" ? "checking..." : apiStatus}</strong>
        </section>

        <section className="summary-grid" aria-label="Workspace metrics">
          <Summary label="Business DNA" value={brandDna.businessName} detail={brandDna.tone} />
          <Summary label="Indexed sources" value={String(activeDocuments.length)} detail="Brand evidence" />
          <Summary label="Evidence chunks" value={String(estimatedChunks)} detail="Retrieval context" />
          <Summary label="Asset state" value={validationState} detail={`${evidenceCount} citations`} />
        </section>

        <section className="pomelli-grid">
          <article className="panel dna-panel" id="dna">
            <div className="panel-header">
              <div>
                <p className="eyebrow">Step 1</p>
                <h2>Build Brand DNA</h2>
              </div>
            </div>
            <form className="generator-form" onSubmit={handleBuildDna}>
              <label>
                Business website
                <input
                  value={brandDna.websiteUrl}
                  onChange={(event) => setBrandDna({ ...brandDna, websiteUrl: event.target.value })}
                  placeholder="https://your-business.com"
                />
              </label>
              <button className="primary-button full-width" type="submit" disabled={isBuildingDna}>
                {isBuildingDna ? "Building DNA..." : "Analyze website"}
              </button>
            </form>
            <div className="dna-card">
              <div>
                <span>Business</span>
                <strong>{brandDna.businessName}</strong>
              </div>
              <div>
                <span>Tone</span>
                <strong>{brandDna.tone}</strong>
              </div>
              <div>
                <span>Audience</span>
                <strong>{brandDna.audience}</strong>
              </div>
              <div className="swatch-row" aria-label="Extracted colors">
                {brandDna.colors.map((color) => (
                  <span key={color} style={{ background: color }} />
                ))}
              </div>
            </div>
          </article>

          <article className="panel" id="ideas">
            <div className="panel-header">
              <div>
                <p className="eyebrow">Step 2</p>
                <h2>Choose a campaign idea</h2>
              </div>
            </div>
            <div className="idea-list">
              {campaignIdeas.map((idea) => (
                <button
                  className={`idea-button ${selectedIdea.title === idea.title ? "selected" : ""}`}
                  key={idea.title}
                  type="button"
                  onClick={() => setSelectedIdea(idea)}
                >
                  <strong>{idea.title}</strong>
                  <span>{idea.goal}</span>
                </button>
              ))}
            </div>
            <label className="standalone-label">
              Custom idea or campaign prompt
              <textarea
                value={customPrompt}
                onChange={(event) => setCustomPrompt(event.target.value)}
                placeholder="Optional: describe your own campaign angle..."
              />
            </label>
            <label className="standalone-label">
              Client demand
              <textarea
                value={clientDemand}
                onChange={(event) => setClientDemand(event.target.value)}
                placeholder="Describe exactly what the client wants from this campaign..."
              />
            </label>
          </article>

          <article className="panel asset-panel" id="assets">
            <div className="panel-header">
              <div>
                <p className="eyebrow">Step 3</p>
                <h2>Create editable assets</h2>
              </div>
              <div className="panel-actions">
                <button className="ghost-button compact-button" type="button" onClick={handleCopyAsset}>
                  Copy
                </button>
                <button className="ghost-button compact-button" type="button" onClick={handleDownloadAsset}>
                  Export
                </button>
              </div>
            </div>
            <form className="generator-form asset-form" onSubmit={handleGenerate}>
              <label>
                Asset type
                <select
                  value={selectedIdea.channel}
                  onChange={(event) =>
                    setSelectedIdea({ ...selectedIdea, channel: event.target.value as OutputChannel })
                  }
                >
                  <option value="social_caption">Social caption</option>
                  <option value="marketing_email">Marketing email</option>
                  <option value="landing_page">Landing page</option>
                </select>
              </label>
              <label>
                Word limit
                <input
                  type="number"
                  min="20"
                  max="500"
                  value={maxWords}
                  onChange={(event) => setMaxWords(Number(event.target.value))}
                />
              </label>
              <button className="primary-button" type="submit" disabled={!canGenerate}>
                {isGenerating ? "Generating..." : "Generate asset"}
              </button>
            </form>
            <textarea
              className="editable-asset"
              value={
                draft
                  ? editableBody
                  : "Generated and editable campaign asset will appear here after Brand DNA is ready."
              }
              onChange={(event) => setEditableBody(event.target.value)}
              disabled={!draft}
            />
          </article>

          <article className="panel gemini-panel">
            <div className="panel-header">
              <div>
                <p className="eyebrow">Gemini assistant</p>
                <h2>Feedback and social poster</h2>
              </div>
            </div>
            <div className="gemini-actions">
              <button
                className="primary-button"
                type="button"
                onClick={handleGenerateFeedback}
                disabled={isGeneratingFeedback}
              >
                {isGeneratingFeedback ? "Reviewing..." : "Get feedback"}
              </button>
              <button
                className="primary-button"
                type="button"
                onClick={handleGeneratePoster}
                disabled={isGeneratingPoster}
              >
                {isGeneratingPoster ? "Creating..." : "Create social poster"}
              </button>
              <button
                className="ghost-button compact-button"
                type="button"
                onClick={() => posterSuggestions[0] && handleDownloadPoster(posterSuggestions[0], 0)}
                disabled={posterSuggestions.length === 0}
              >
                Download first
              </button>
            </div>
            <div className="gemini-output-grid">
              <section>
                <h3>Client-demand feedback</h3>
                <pre className="feedback-box">
                  {clientFeedback ||
                    "Gemini feedback will appear here after you generate or edit an asset."}
                </pre>
              </section>
              <section className="poster-suggestions-section">
                <h3>Suggestions based on Business DNA</h3>
                {posterSuggestions.length ? (
                  <div className="poster-suggestion-grid">
                    {posterSuggestions.map((suggestion, index) => (
                      <article className="poster-suggestion-card" key={`${suggestion.title}-${index}`}>
                        <img
                          className="poster-preview poster-preview-small"
                          src={suggestion.imageDataUrl}
                          alt={`AI generated social media poster suggestion ${index + 1}`}
                        />
                        <h4>{suggestion.title}</h4>
                        <p>{suggestion.description}</p>
                        <button
                          className="ghost-button compact-button"
                          type="button"
                          onClick={() => handleDownloadPoster(suggestion, index)}
                        >
                          Download
                        </button>
                      </article>
                    ))}
                  </div>
                ) : (
                  <div className="poster-placeholder">More than two social poster suggestions will appear here.</div>
                )}
              </section>
            </div>
          </article>
        </section>
      </section>
    </main>
  );
}

async function ingestSource(
  clientId: string,
  source: { title: string; sourceType: string; text: string }
) {
  const text = source.text.trim();
  if (!text) {
    throw new Error("Source text is required.");
  }

  return ingestDocument({
    clientId,
    title: source.title,
    sourceType: source.sourceType,
    text,
    metadata: {
      uploadedFrom: "brand-dna-workspace",
      chunkEstimate: String(text.split("\n").filter(Boolean).length || 1),
    },
  });
}

function Summary({ label, value, detail }: { label: string; value: string; detail: string }) {
  return (
    <article className="summary-card">
      <span>{label}</span>
      <strong>{value}</strong>
      <small>{detail}</small>
    </article>
  );
}

function getErrorMessage(error: unknown) {
  return error instanceof Error ? error.message : "Something went wrong.";
}

function buildBrandContext(dna: BrandDna) {
  return [
    `Business: ${dna.businessName}`,
    `Website: ${dna.websiteUrl}`,
    `Tone: ${dna.tone}`,
    `Audience: ${dna.audience}`,
    `Summary: ${dna.sourceSummary}`,
  ].join("\n");
}

function buildBrandDna(websiteUrl: string): BrandDna {
  const safeUrl = websiteUrl.trim() || "https://demo-retail.example";
  const hostname = safeUrl
    .replace(/^https?:\/\//, "")
    .replace(/^www\./, "")
    .split("/")[0]
    .trim();
  const slug = hostname.replace(/[^a-z0-9]+/gi, "-").replace(/^-|-$/g, "").toLowerCase() || "demo-retail";
  const businessName = hostname
    .split(".")[0]
    .split("-")
    .filter(Boolean)
    .map((part) => part.charAt(0).toUpperCase() + part.slice(1))
    .join(" ") || "Demo Retail";

  return {
    websiteUrl: safeUrl,
    clientId: slug,
    businessName,
    tone: "Clear, helpful, confident",
    audience: "Busy small-business customers and value-conscious shoppers",
    colors: ["#10202b", "#0f8f82", "#7dd3c7", "#f4f7f4"],
    sourceSummary: `${businessName} needs campaign assets that stay consistent with its website tone and approved source material.`,
  };
}

function buildDnaSources(dna: BrandDna) {
  return [
    {
      title: `${dna.businessName} Brand DNA`,
      sourceType: "brand_guideline",
      text: `${dna.businessName} communicates in a ${dna.tone.toLowerCase()} voice.\nPrimary audience: ${dna.audience}.\nWebsite reference: ${dna.websiteUrl}.\nUse concise, practical messaging and avoid unsupported claims.`,
    },
    {
      title: `${dna.businessName} Campaign Facts`,
      sourceType: "product_sheet",
      text: `${dna.sourceSummary}\nApproved campaign focus: useful offers, clear calls to action, and easy-to-review marketing copy.\nGenerated content should be suitable for social posts, emails, landing pages, and ads.`,
    },
    {
      title: `${dna.businessName} Policy Notes`,
      sourceType: "policy",
      text: "Do not invent prices, guarantees, health claims, legal claims, or unavailable offers.\nEvery important factual claim should be supported by source evidence.\nReviewers should receive citations and validation notes before publishing.",
    },
  ];
}

function buildExportText(content: GeneratedContent) {
  const citations = content.citations.length
    ? content.citations.map((citation) => `- ${citation.citation}: ${citation.text}`).join("\n")
    : "- No citations returned.";

  const validation = content.validation?.findings.length
    ? content.validation.findings
        .map((finding) => `- ${finding.severity.toUpperCase()} ${finding.rule}: ${finding.message}`)
        .join("\n")
    : `- ${content.validation?.summary ?? "No validation summary returned."}`;

  return [
    `# ${content.title}`,
    "",
    content.body,
    "",
    "## Citations",
    citations,
    "",
    "## Validation",
    validation,
    "",
    "## Audit",
    `- Audit log ID: ${content.auditLogId ?? "Pending"}`,
  ].join("\n");
}

const campaignIdeas: CampaignIdea[] = [
  {
    title: "Launch announcement",
    goal: "Introduce the business offer with a clear, source-backed value message",
    channel: "social_caption",
    cta: "Explore the offer",
    keywords: "launch, offer, useful",
  },
  {
    title: "Trust-building email",
    goal: "Create an email that explains the brand promise and encourages customers to learn more",
    channel: "marketing_email",
    cta: "Learn more today",
    keywords: "trust, brand, helpful",
  },
  {
    title: "Landing page section",
    goal: "Write a concise landing page section that matches the brand tone and uses approved facts",
    channel: "landing_page",
    cta: "Get started",
    keywords: "simple, campaign, approved",
  },
];
