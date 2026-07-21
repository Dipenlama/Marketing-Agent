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
}

const starterSuggestions: CampaignSuggestion[] = [
  {
    title: "Build trust through expertise",
    description: "A polished campaign focused on credibility, practical value, and a confident invitation to learn more.",
    prompt: "Trust-building expertise campaign",
    imageDataUrl: "",
    mimeType: "",
  },
  {
    title: "Empower your audience",
    description: "An inspiring social concept that connects the brand promise to the ambitions of its audience.",
    prompt: "Audience empowerment campaign",
    imageDataUrl: "",
    mimeType: "",
  },
  {
    title: "Turn ambition into action",
    description: "A direct campaign idea with energetic messaging and a clear next step for prospective customers.",
    prompt: "Ambition into action campaign",
    imageDataUrl: "",
    mimeType: "",
  },
];

export function CampaignsPage({ websiteUrl, onNavigate }: CampaignsPageProps) {
  const [prompt, setPrompt] = useState("");
  const [aspectRatio, setAspectRatio] = useState("4:5");
  const [includeProduct, setIncludeProduct] = useState(true);
  const [uploadedImageName, setUploadedImageName] = useState("");
  const [suggestions, setSuggestions] = useState<CampaignSuggestion[]>(starterSuggestions);
  const [selectedSuggestion, setSelectedSuggestion] = useState("");
  const [status, setStatus] = useState("Start from a suggestion or describe the campaign you want to create.");
  const [isGenerating, setIsGenerating] = useState(false);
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
      const result = await marketingAgentApi.generatePosterSuggestions({
        clientDemand: [
          campaignDemand,
          `Preferred aspect ratio: ${aspectRatio}.`,
          includeProduct ? "Feature the product or service clearly." : "Focus on the brand story.",
          uploadedImageName ? `Use the uploaded image direction: ${uploadedImageName}.` : "Use relevant imagery from the website when available.",
        ].join(" "),
        brandContext: [
          `Business: ${dna.businessName}`,
          `Website: ${websiteUrl}`,
          `Tone: ${dna.tone}`,
          `Audience: ${dna.audience}`,
          `Summary: ${dna.sourceSummary}`,
          `Colors: ${dna.colors.join(", ")}`,
        ].join("\n"),
        campaignGoal: campaignDemand,
        callToAction: "Learn more",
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

  function selectSuggestion(suggestion: CampaignSuggestion) {
    setSelectedSuggestion(suggestion.title);
    setPrompt(suggestion.prompt || suggestion.description);
    setStatus(`Selected "${suggestion.title}". Edit the prompt or generate a fresh brief.`);
    window.scrollTo({ top: 0, behavior: "smooth" });
  }

  function handleSuggestionAction(suggestion: CampaignSuggestion) {
    if (suggestion.imageDataUrl) {
      selectSuggestion(suggestion);
      return;
    }
    void generateBrief(suggestion.prompt || suggestion.description);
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
                  onClick={() => handleSuggestionAction(suggestion)}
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
                    <button type="button" onClick={() => handleSuggestionAction(suggestion)} disabled={isGenerating}>
                      {suggestion.imageDataUrl ? "Use as prompt" : "Create campaign"}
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
    </main>
  );
}
