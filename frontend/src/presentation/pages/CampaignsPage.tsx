import type { ChangeEvent } from "react";
import { useRef, useState } from "react";

import { marketingAgentApi } from "../../infrastructure/api/marketingAgentApi";
import { WorkspaceSidebar, type WorkspaceRoute } from "../components/WorkspaceSidebar";

interface CampaignsPageProps {
  websiteUrl: string;
  onNavigate: (route: WorkspaceRoute) => void;
}

interface CampaignSuggestion {
  title: string;
  description: string;
  prompt: string;
  imageDataUrl: string;
  mimeType: string;
  isTemplate?: boolean;
}

interface CampaignCustomization {
  index: number;
  headline: string;
  message: string;
  callToAction: string;
  aspectRatio: string;
  backgroundColor: string;
  accentColor: string;
  instructions: string;
}

const starterSuggestions: CampaignSuggestion[] = [
  {
    title: "Intelligent campaign system",
    description: "Landscape hero direction with a clear safe area for editable campaign copy.",
    prompt: "Create a premium campaign about turning brand strategy into polished marketing assets.",
    imageDataUrl: "/campaign-assets/ima-campaign-hero-01.png",
    mimeType: "image/png",
    isTemplate: true,
  },
  {
    title: "Ideas into assets",
    description: "Square social direction designed to remain clear and recognizable at feed size.",
    prompt: "Create a social campaign showing multiple brand ideas becoming finished campaign assets.",
    imageDataUrl: "/campaign-assets/ima-campaign-social-01.png",
    mimeType: "image/png",
    isTemplate: true,
  },
  {
    title: "Create with confidence",
    description: "Vertical story direction with protected headline and CTA areas for mobile campaigns.",
    prompt: "Create a vertical campaign about building confident, on-brand marketing with AI.",
    imageDataUrl: "/campaign-assets/ima-campaign-story-01.png",
    mimeType: "image/png",
    isTemplate: true,
  },
];

export function CampaignsPage({ websiteUrl, onNavigate }: CampaignsPageProps) {
  const [prompt, setPrompt] = useState("");
  const [aspectRatio, setAspectRatio] = useState("4:5");
  const [includeProduct, setIncludeProduct] = useState(true);
  const [uploadedImageName, setUploadedImageName] = useState("");
  const [callToAction, setCallToAction] = useState("Learn more");
  const [suggestions, setSuggestions] = useState<CampaignSuggestion[]>(starterSuggestions);
  const [selectedSuggestion, setSelectedSuggestion] = useState("");
  const [status, setStatus] = useState("Start from a suggestion or describe the campaign you want to create.");
  const [isGenerating, setIsGenerating] = useState(false);
  const [customization, setCustomization] = useState<CampaignCustomization | null>(null);
  const [isCustomizing, setIsCustomizing] = useState(false);
  const fileInputRef = useRef<HTMLInputElement>(null);

  async function generateBrief(suggestionPrompt?: string) {
    const campaignDemand = suggestionPrompt?.trim() || prompt.trim() || "Create three distinctive, trustworthy social media campaign poster suggestions.";
    if (suggestionPrompt) {
      setPrompt(suggestionPrompt);
    }
    setIsGenerating(true);
    setStatus("Gemini is analyzing your Business DNA and creating campaign suggestions...");

    try {
      const dna = await marketingAgentApi.generateBrandDna({ websiteUrl });
      const imageBrief = buildCampaignImageBrief({
        businessName: dna.businessName,
        colors: dna.colors,
        tone: dna.tone,
        audience: dna.audience,
        campaignDemand,
        aspectRatio,
        includeProduct,
        uploadedImageName,
        callToAction,
      });
      const result = await marketingAgentApi.generatePosterSuggestions({
        clientDemand: imageBrief,
        brandContext: [
          `Business: ${dna.businessName}`,
          `Website: ${websiteUrl}`,
          `Tone: ${dna.tone}`,
          `Audience: ${dna.audience}`,
          `Summary: ${dna.sourceSummary}`,
          `Colors: ${dna.colors.join(", ")}`,
          "Site UI: carbon #101516, raised surface #283130, teal #56CBB3, coral #FF8263, off-white #F4F1EB.",
          "Typography: Georgia italic display headings with clean system sans-serif body text.",
          "Components: 8px media cards, generous spacing, and pill-shaped action buttons.",
        ].join("\n"),
        campaignGoal: campaignDemand,
        callToAction,
        websiteUrl,
      });

      setSuggestions(result.suggestions.length ? result.suggestions : starterSuggestions);
      setSelectedSuggestion("");
      setStatus(`${result.suggestions.length} AI campaign suggestions are ready.`);
    } catch (error) {
      setStatus(error instanceof Error ? error.message : "Campaign generation failed. Please try again.");
    } finally {
      setIsGenerating(false);
    }
  }

  function handleSuggestionAction(suggestion: CampaignSuggestion, index: number) {
    if (suggestion.imageDataUrl && !suggestion.isTemplate) {
      setSelectedSuggestion(suggestion.title);
      setCustomization({
        index,
        headline: suggestion.title,
        message: suggestion.description,
        callToAction,
        aspectRatio,
        backgroundColor: "#101516",
        accentColor: "#56cbb3",
        instructions: "Keep the website photo prominent and preserve clear, readable text hierarchy.",
      });
      return;
    }
    void generateBrief(suggestion.prompt || suggestion.description);
  }

  async function applyCustomization() {
    if (!customization) return;
    setIsCustomizing(true);
    setStatus(`Customizing "${customization.headline}" with AI...`);

    try {
      const dna = await marketingAgentApi.generateBrandDna({ websiteUrl });
      const customizationDemand = [
        `Customize only this selected campaign poster.`,
        `Use this exact headline if possible: "${customization.headline}".`,
        `Campaign message: ${customization.message}.`,
        `CTA: "${customization.callToAction}".`,
        `Preferred background color: ${customization.backgroundColor}.`,
        `Preferred accent color: ${customization.accentColor}.`,
        `Additional direction: ${customization.instructions}.`,
        "Use a real image extracted from the connected website and do not use a broken external image link.",
      ].join("\n");
      const imageBrief = buildCampaignImageBrief({
        businessName: dna.businessName,
        colors: [customization.backgroundColor, customization.accentColor, ...dna.colors],
        tone: dna.tone,
        audience: dna.audience,
        campaignDemand: customizationDemand,
        aspectRatio: customization.aspectRatio,
        includeProduct,
        uploadedImageName,
        callToAction: customization.callToAction,
      });
      const result = await marketingAgentApi.generatePoster({
        clientDemand: imageBrief,
        brandContext: [
          `Business: ${dna.businessName}`,
          `Website: ${websiteUrl}`,
          `Tone: ${dna.tone}`,
          `Audience: ${dna.audience}`,
          `Summary: ${dna.sourceSummary}`,
          `Required colors: ${customization.backgroundColor}, ${customization.accentColor}`,
        ].join("\n"),
        campaignGoal: customization.message,
        callToAction: customization.callToAction,
        websiteUrl,
      });

      setSuggestions((current) =>
        current.map((suggestion, index) =>
          index === customization.index
            ? {
                ...suggestion,
                title: customization.headline,
                description: customization.message,
                prompt: result.prompt,
                imageDataUrl: result.imageDataUrl,
                mimeType: result.mimeType,
                isTemplate: false,
              }
            : suggestion
        )
      );
      setCallToAction(customization.callToAction);
      setAspectRatio(customization.aspectRatio);
      setStatus(`Customized campaign "${customization.headline}" is ready.`);
      setCustomization(null);
    } catch (error) {
      setStatus(error instanceof Error ? error.message : "Campaign customization failed.");
    } finally {
      setIsCustomizing(false);
    }
  }

  function handleImageUpload(event: ChangeEvent<HTMLInputElement>) {
    const file = event.target.files?.[0];
    if (!file) return;
    setUploadedImageName(file.name);
    setStatus(`${file.name} added as visual direction for the next campaign brief.`);
  }

  function downloadSuggestion(suggestion: CampaignSuggestion, index: number) {
    if (!suggestion.imageDataUrl) return;
    const link = document.createElement("a");
    link.href = suggestion.imageDataUrl;
    link.download = `campaign-suggestion-${index + 1}.${suggestion.mimeType.includes("svg") ? "svg" : "png"}`;
    link.click();
  }

  return (
    <main className="campaign-dashboard">
      <WorkspaceSidebar activeRoute="/campaigns" onNavigate={onNavigate} />

      <section className="campaign-workspace">
        <header className="campaign-userbar">
          <button type="button" aria-label="More options">...</button>
          <span>D</span>
        </header>

        <section className="campaign-heading">
          <h1>Campaigns</h1>
          <p>{status}</p>
        </section>

        <section className="campaign-composer" aria-label="Campaign brief generator">
          <textarea
            value={prompt}
            onChange={(event) => setPrompt(event.target.value)}
            placeholder="Describe the campaign you want to create"
            aria-label="Campaign description"
          />
          <button
            className="campaign-mic"
            type="button"
            onClick={() => setStatus("Voice input is ready when microphone access is enabled in your browser.")}
            aria-label="Use voice input"
          >
            Mic
          </button>
          <div className="campaign-composer-controls">
            <details className="campaign-options">
              <summary>Optional settings</summary>
              <div>
                <button
                  className={includeProduct ? "active" : ""}
                  type="button"
                  onClick={() => setIncludeProduct((current) => !current)}
                >
                  {includeProduct ? "Product included" : "Brand story only"}
                </button>
                <button type="button" onClick={() => fileInputRef.current?.click()}>
                  {uploadedImageName ? uploadedImageName : "Add reference image"}
                </button>
                <input ref={fileInputRef} type="file" accept="image/*" onChange={handleImageUpload} hidden />
                <label>
                  <span>Format</span>
                  <select value={aspectRatio} onChange={(event) => setAspectRatio(event.target.value)}>
                    <option value="1:1">Square 1:1</option>
                    <option value="4:5">Portrait 4:5</option>
                    <option value="9:16">Story 9:16</option>
                    <option value="16:9">Landscape 16:9</option>
                  </select>
                </label>
                <label>
                  <span>CTA</span>
                  <input value={callToAction} onChange={(event) => setCallToAction(event.target.value)} />
                </label>
              </div>
            </details>
            <button className="generate-brief-button" type="button" onClick={() => void generateBrief()} disabled={isGenerating}>
              {isGenerating ? "Creating campaign..." : "Generate campaign"}
            </button>
          </div>
        </section>

        <p className="campaign-disclaimer">AI can make mistakes, so review campaign details before publishing.</p>

        <section className="campaign-suggestions" aria-labelledby="campaign-suggestions-title">
          <div className="campaign-suggestions-heading">
            <div>
              <h2 id="campaign-suggestions-title">Suggestions based on Business DNA</h2>
              <p>Choose a starter idea to create its posters immediately.</p>
            </div>
            <span>{suggestions.length} suggestions</span>
          </div>

          <div className="campaign-suggestion-grid">
            {suggestions.map((suggestion, index) => (
              <article
                className={`campaign-suggestion ${selectedSuggestion === suggestion.title ? "selected" : ""}`}
                key={`${suggestion.title}-${index}`}
              >
                <button
                  className="campaign-poster-button"
                  type="button"
                  onClick={() => handleSuggestionAction(suggestion, index)}
                  disabled={isGenerating}
                >
                  {suggestion.imageDataUrl ? (
                    <img src={suggestion.imageDataUrl} alt={`AI campaign suggestion: ${suggestion.title}`} />
                  ) : (
                    <div className={`starter-poster starter-poster-${index + 1}`}>
                      <small>{index === 0 ? "INSIGHT" : index === 1 ? "IMPACT" : "AMBITION"}</small>
                      <strong>{suggestion.title}</strong>
                      <span>Campaign direction based on your brand</span>
                    </div>
                  )}
                </button>
                <div className="campaign-suggestion-copy">
                  <h3>{suggestion.title}</h3>
                  <p>{suggestion.description}</p>
                  <div>
                    <button type="button" onClick={() => handleSuggestionAction(suggestion, index)} disabled={isGenerating}>
                      {suggestion.imageDataUrl && !suggestion.isTemplate ? "Customize" : "Create campaign"}
                    </button>
                    {suggestion.imageDataUrl && (
                      <button type="button" onClick={() => downloadSuggestion(suggestion, index)}>Download</button>
                    )}
                  </div>
                </div>
              </article>
            ))}
          </div>
        </section>
      </section>

      {customization && (
        <div className="campaign-customizer-backdrop" role="presentation" onMouseDown={() => !isCustomizing && setCustomization(null)}>
          <section
            className="campaign-customizer"
            role="dialog"
            aria-modal="true"
            aria-labelledby="campaign-customizer-title"
            onMouseDown={(event) => event.stopPropagation()}
          >
            <header>
              <div>
                <span>Campaign editor</span>
                <h2 id="campaign-customizer-title">Customize this design</h2>
              </div>
              <button type="button" onClick={() => setCustomization(null)} disabled={isCustomizing}>Close</button>
            </header>

            <div className="campaign-customizer-layout">
              <section className="campaign-customizer-preview">
                <img
                  src={suggestions[customization.index]?.imageDataUrl}
                  alt={`Preview of ${customization.headline}`}
                />
                <small>AI will regenerate this selected poster only.</small>
              </section>

              <form
                className="campaign-customizer-form"
                onSubmit={(event) => {
                  event.preventDefault();
                  void applyCustomization();
                }}
              >
                <label>
                  Headline
                  <input
                    value={customization.headline}
                    onChange={(event) => setCustomization({ ...customization, headline: event.target.value })}
                    maxLength={80}
                    required
                  />
                </label>
                <label>
                  Campaign message
                  <textarea
                    value={customization.message}
                    onChange={(event) => setCustomization({ ...customization, message: event.target.value })}
                    required
                  />
                </label>
                <div className="campaign-customizer-row">
                  <label>
                    CTA
                    <input
                      value={customization.callToAction}
                      onChange={(event) => setCustomization({ ...customization, callToAction: event.target.value })}
                      maxLength={28}
                    />
                  </label>
                  <label>
                    Format
                    <select
                      value={customization.aspectRatio}
                      onChange={(event) => setCustomization({ ...customization, aspectRatio: event.target.value })}
                    >
                      <option value="1:1">Square 1:1</option>
                      <option value="4:5">Portrait 4:5</option>
                      <option value="9:16">Story 9:16</option>
                      <option value="16:9">Landscape 16:9</option>
                    </select>
                  </label>
                </div>
                <div className="campaign-customizer-row color-row">
                  <label>
                    Background
                    <span><input type="color" value={customization.backgroundColor} onChange={(event) => setCustomization({ ...customization, backgroundColor: event.target.value })} />{customization.backgroundColor}</span>
                  </label>
                  <label>
                    Accent
                    <span><input type="color" value={customization.accentColor} onChange={(event) => setCustomization({ ...customization, accentColor: event.target.value })} />{customization.accentColor}</span>
                  </label>
                </div>
                <label>
                  Creative direction
                  <textarea
                    value={customization.instructions}
                    onChange={(event) => setCustomization({ ...customization, instructions: event.target.value })}
                  />
                </label>
                <div className="campaign-customizer-actions">
                  <button type="button" onClick={() => setCustomization(null)} disabled={isCustomizing}>Cancel</button>
                  <button type="submit" disabled={isCustomizing}>
                    {isCustomizing ? "Applying changes..." : "Apply changes with AI"}
                  </button>
                </div>
              </form>
            </div>
          </section>
        </div>
      )}
    </main>
  );
}

interface CampaignImageBriefInput {
  businessName: string;
  colors: string[];
  tone: string;
  audience: string;
  campaignDemand: string;
  aspectRatio: string;
  includeProduct: boolean;
  uploadedImageName: string;
  callToAction: string;
}

function buildCampaignImageBrief(input: CampaignImageBriefInput) {
  const output = outputSpec(input.aspectRatio);
  return [
    "Project context: frontend campaign workspace at /campaigns.",
    `Brand name: ${input.businessName}.`,
    `Primary brand colors: ${input.colors.join(", ")}.`,
    "Site colors to prioritize: #56CBB3, #101516, #283130, #FF8263, #F4F1EB.",
    "Typography direction: Georgia display headings and clean system sans-serif body copy.",
    `Target audience and mood: ${input.audience}; ${input.tone}.`,
    `Campaign focal content: ${input.campaignDemand}.`,
    input.includeProduct ? "Keep the main product or service visually prominent." : "Focus on the brand story without a product hero.",
    input.uploadedImageName
      ? `Use the supplied reference image direction named ${input.uploadedImageName}.`
      : "Use relevant imagery from the connected website when available.",
    `Deliverables: create 3 unique ${output.label} variations at ${output.size}, aspect ratio ${input.aspectRatio}.`,
    `Optional CTA text: "${input.callToAction}". Keep text minimal and readable.`,
    `Composition: ${output.composition}`,
    "Match the existing 8px media-card radius, generous spacing, dark surface treatment, and lime pill-button style.",
    "Provide low-text concepts and preserve a safe area for editable HTML overlay copy.",
    "Do not generate copyrighted logos, trademarked characters, watermarks, unsupported claims, or illegible pseudo-text.",
    `Suggested export naming: ${slugify(input.businessName)}_campaign_${output.fileType}_[variation].png.`,
  ].join("\n");
}

function outputSpec(aspectRatio: string) {
  if (aspectRatio === "16:9") return { label: "hero", size: "1600x900", fileType: "hero", composition: "Place the focal subject on the left and reserve 35% on the right for text." };
  if (aspectRatio === "9:16") return { label: "story", size: "1080x1920", fileType: "story", composition: "Reserve the top 24% for a headline and a clean lower strip for the CTA." };
  if (aspectRatio === "1:1") return { label: "social square", size: "1080x1080", fileType: "social", composition: "Use a centered focal point with a protected lower-quarter CTA area." };
  return { label: "social portrait", size: "1080x1350", fileType: "portrait", composition: "Use a strong central subject and reserve the upper third for editable text." };
}

function slugify(value: string) {
  return value.toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/^-|-$/g, "") || "brand";
}
