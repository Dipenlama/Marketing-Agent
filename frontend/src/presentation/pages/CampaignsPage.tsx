import { useEffect, useRef, useState } from "react";

import type { CampaignStatus, CampaignVersion, SavedCampaign } from "../../domain/campaign";
import { takePendingCampaignPrompt } from "../../domain/campaign";
import { loadBrandDna, saveBrandDna } from "../../domain/brandDna";
import { marketingAgentApi } from "../../infrastructure/api/marketingAgentApi";
import { WorkspaceSidebar, type WorkspaceRoute } from "../components/WorkspaceSidebar";
import { UserMenu } from "../components/UserMenu";
import { WorkspaceBackButton } from "../components/WorkspaceBackButton";

interface CampaignsPageProps {
  websiteUrl: string;
  onNavigate: (route: WorkspaceRoute) => void;
  active: boolean;
}

interface CampaignSuggestion {
  title: string;
  description: string;
  prompt: string;
  imageDataUrl: string;
  mimeType: string;
  isTemplate?: boolean;
  assetId?: string;
  aspectRatio?: string;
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

type CustomizableField = Exclude<keyof CampaignCustomization, "index">;

type GenerationStepState = "waiting" | "running" | "complete" | "error";
type GenerationStepId = "brand" | "generate" | "save";

interface GenerationStep {
  id: GenerationStepId;
  label: string;
  detail: string;
  state: GenerationStepState;
}

const initialGenerationSteps: GenerationStep[] = [
  { id: "brand", label: "Business DNA", detail: "Reviewed and ready", state: "complete" },
  { id: "generate", label: "Create concepts", detail: "Waiting for your brief", state: "waiting" },
  { id: "save", label: "Save campaign", detail: "Draft will be saved automatically", state: "waiting" },
];

const starterSuggestions: CampaignSuggestion[] = [
  {
    title: "Intelligent campaign system",
    description: "Landscape hero direction with a clear safe area for editable campaign copy.",
    prompt: "Create a premium campaign about turning brand strategy into polished marketing assets.",
    imageDataUrl: "/campaign-assets/ima-campaign-hero-01.png",
    mimeType: "image/png",
    isTemplate: true,
    aspectRatio: "16:9",
  },
  {
    title: "Ideas into assets",
    description: "Square social direction designed to remain clear and recognizable at feed size.",
    prompt: "Create a social campaign showing multiple brand ideas becoming finished campaign assets.",
    imageDataUrl: "/campaign-assets/ima-campaign-social-01.png",
    mimeType: "image/png",
    isTemplate: true,
    aspectRatio: "1:1",
  },
  {
    title: "Create with confidence",
    description: "Vertical story direction with protected headline and CTA areas for mobile campaigns.",
    prompt: "Create a vertical campaign about building confident, on-brand marketing with AI.",
    imageDataUrl: "/campaign-assets/ima-campaign-story-01.png",
    mimeType: "image/png",
    isTemplate: true,
    aspectRatio: "9:16",
  },
];

export function CampaignsPage({ websiteUrl, onNavigate, active }: CampaignsPageProps) {
  const [prompt, setPrompt] = useState("");
  const [aspectRatio, setAspectRatio] = useState("4:5");
  const [callToAction, setCallToAction] = useState("Learn more");
  const [suggestions, setSuggestions] = useState<CampaignSuggestion[]>(starterSuggestions);
  const [selectedSuggestion, setSelectedSuggestion] = useState("");
  const [status, setStatus] = useState("Start from a suggestion or describe the campaign you want to create.");
  const [isGenerating, setIsGenerating] = useState(false);
  const [customization, setCustomization] = useState<CampaignCustomization | null>(null);
  const [customizationBaseline, setCustomizationBaseline] = useState<CampaignCustomization | null>(null);
  const [customizationSourceRatio, setCustomizationSourceRatio] = useState("");
  const [customizationHistory, setCustomizationHistory] = useState<CampaignCustomization[]>([]);
  const [isCustomizing, setIsCustomizing] = useState(false);
  const [isUndoing, setIsUndoing] = useState(false);
  const [businessId, setBusinessId] = useState("");
  const [savedCampaigns, setSavedCampaigns] = useState<SavedCampaign[]>([]);
  const [activeCampaignId, setActiveCampaignId] = useState("");
  const [deletingCampaignId, setDeletingCampaignId] = useState("");
  const [campaignPendingDelete, setCampaignPendingDelete] = useState<SavedCampaign | null>(null);
  const [versions, setVersions] = useState<CampaignVersion[]>([]);
  const [showVersions, setShowVersions] = useState(false);
  const [previewVersionId, setPreviewVersionId] = useState("");
  const [isSaving, setIsSaving] = useState(false);
  const [downloadingSuggestion, setDownloadingSuggestion] = useState<number | null>(null);
  const [generationSteps, setGenerationSteps] = useState<GenerationStep[]>(initialGenerationSteps);
  const customizerRef = useRef<HTMLElement>(null);
  const customizerTriggerRef = useRef<HTMLButtonElement | null>(null);
  const isCustomizingRef = useRef(false);
  const customizationHistoryRef = useRef<CampaignCustomization[]>([]);
  const lastCustomizationEditRef = useRef<{ field: CustomizableField; at: number } | null>(null);
  const undoCustomizationRef = useRef<() => void>(() => undefined);

  const activeCampaign = savedCampaigns.find((campaign) => campaign.id === activeCampaignId);
  const previewVersion = versions.find((version) => version.id === previewVersionId);
  const editorBusy = isCustomizing || isUndoing;
  const customizationRequiresAi = Boolean(
    customization && customizationBaseline && (
      customization.headline.trim() !== customizationBaseline.headline.trim()
      || customization.message.trim() !== customizationBaseline.message.trim()
      || customization.callToAction.trim() !== customizationBaseline.callToAction.trim()
      || customization.aspectRatio !== customizationBaseline.aspectRatio
      || customization.backgroundColor !== customizationBaseline.backgroundColor
      || customization.accentColor !== customizationBaseline.accentColor
      || customization.instructions.trim() !== customizationBaseline.instructions.trim()
      || Boolean(customizationSourceRatio && customization.aspectRatio !== customizationSourceRatio)
    )
  );
  const currentPosterRatio = customizationSourceRatio || customizationBaseline?.aspectRatio || "4:5";
  const customizationRatioChanged = Boolean(customization && customization.aspectRatio !== currentPosterRatio);

  useEffect(() => {
    if (!websiteUrl) return;
    let cancelled = false;
    async function loadCampaignLibrary() {
      try {
        const business = await marketingAgentApi.ensureBusiness({
          name: getWebsiteName(websiteUrl),
          websiteUrl,
        });
        const campaigns = await marketingAgentApi.listCampaigns();
        if (!cancelled) {
          setBusinessId(business.id);
          setSavedCampaigns(campaigns);
        }
      } catch {
        // Campaign generation reports backend errors in the main status area.
      }
    }
    void loadCampaignLibrary();
    return () => { cancelled = true; };
  }, [websiteUrl]);

  useEffect(() => {
    if (!active || !websiteUrl) return;
    const pendingPrompt = takePendingCampaignPrompt(websiteUrl);
    if (pendingPrompt) {
      void generateBrief(pendingPrompt);
    }
    // Runs whenever this page becomes active, to pick up a campaign request
    // handed off from the IMA Agent chat on the Business DNA page.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [active, websiteUrl]);

  useEffect(() => {
    isCustomizingRef.current = editorBusy;
  }, [editorBusy]);

  useEffect(() => {
    if (!customization) return;
    const dialog = customizerRef.current;
    const focusableSelector = "button:not(:disabled), input:not(:disabled), textarea:not(:disabled), select:not(:disabled), [href], [tabindex]:not([tabindex='-1'])";
    const firstFocusable = dialog?.querySelector<HTMLElement>(focusableSelector);
    firstFocusable?.focus();

    function handleDialogKeyDown(event: KeyboardEvent) {
      if (event.key === "Escape" && !isCustomizingRef.current) {
        event.preventDefault();
        closeCustomizer();
        return;
      }
      if ((event.ctrlKey || event.metaKey) && !event.shiftKey && event.key.toLowerCase() === "z") {
        event.preventDefault();
        undoCustomizationRef.current();
        return;
      }
      if (event.key !== "Tab" || !dialog) return;
      const focusable = Array.from(dialog.querySelectorAll<HTMLElement>(focusableSelector));
      if (!focusable.length) return;
      const first = focusable[0];
      const last = focusable[focusable.length - 1];
      if (event.shiftKey && document.activeElement === first) {
        event.preventDefault();
        last.focus();
      } else if (!event.shiftKey && document.activeElement === last) {
        event.preventDefault();
        first.focus();
      }
    }

    document.addEventListener("keydown", handleDialogKeyDown);
    return () => document.removeEventListener("keydown", handleDialogKeyDown);
  }, [customization?.index]);

  async function refreshCampaignLibrary(currentBusinessId = businessId) {
    if (!currentBusinessId) return;
    setSavedCampaigns(await marketingAgentApi.listCampaigns());
  }

  async function getReviewedBrandDna() {
    const saved = loadBrandDna(websiteUrl);
    if (saved) return saved;
    const scraped = await marketingAgentApi.generateBrandDna({ websiteUrl });
    saveBrandDna(websiteUrl, scraped);
    return scraped;
  }

  async function generateBrief(suggestionPrompt?: string) {
    const campaignDemand = suggestionPrompt?.trim() || prompt.trim();
    if (campaignDemand.length < 12) {
      setStatus("Add a specific campaign description before generating concepts.");
      return;
    }
    if (suggestionPrompt) {
      setPrompt(suggestionPrompt);
    }
    setIsGenerating(true);
    setStatus("Preparing your reviewed brand profile.");
    setGenerationSteps([
      { id: "brand", label: "Business DNA", detail: "Loading reviewed profile", state: "running" },
      { id: "generate", label: "Create concepts", detail: "Waiting", state: "waiting" },
      { id: "save", label: "Save campaign", detail: "Waiting", state: "waiting" },
    ]);

    try {
      const dna = await getReviewedBrandDna();
      updateGenerationStep("brand", "complete", `${dna.businessName} profile applied`);
      updateGenerationStep("generate", "running", "Creating three campaign directions");
      setStatus("Generating distinct concepts with your website imagery and brand system.");
      const imageBrief = buildCampaignImageBrief({
        businessName: dna.businessName,
        colors: dna.colors,
        tone: dna.tone,
        audience: dna.audience,
        campaignDemand,
        aspectRatio,
        callToAction,
        fonts: dna.fonts,
        visualStyle: dna.visualStyle,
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
          `Fonts: ${dna.fonts.join(", ") || "use the website typography"}`,
          `Visual style: ${dna.visualStyle}`,
          `Brand values: ${dna.brandValues.join(", ")}`,
          "Treat these scraped and user-reviewed guidelines as mandatory. Do not substitute the application UI palette.",
        ].join("\n"),
        campaignGoal: campaignDemand,
        callToAction,
        websiteUrl,
        aspectRatio,
      });
      const generatedSuggestions = result.suggestions.length
        ? result.suggestions.map((suggestion) => ({ ...suggestion, aspectRatio }))
        : starterSuggestions;
      setSuggestions(generatedSuggestions);
      setSelectedSuggestion("");
      updateGenerationStep("generate", "complete", `${generatedSuggestions.length} concepts created`);
      updateGenerationStep("save", "running", "Saving campaign and assets");
      setStatus(`${result.suggestions.length} concepts are ready. Saving your reusable draft.`);

      setIsSaving(true);
      try {
        const business = await marketingAgentApi.ensureBusiness({
          name: dna.businessName,
          websiteUrl,
        });
        setBusinessId(business.id);
        const campaign = await marketingAgentApi.createCampaign({
          businessId: business.id,
          name: `${dna.businessName}: ${generatedSuggestions[0]?.title || "AI campaign"}`.slice(0, 240),
          objective: campaignDemand.slice(0, 120),
          audience: dna.audience,
          channel: "social_media",
          brief: {
            demand: campaignDemand,
            websiteUrl,
            callToAction,
            aspectRatio,
            brandColors: dna.colors,
            brandFonts: dna.fonts,
            visualStyle: dna.visualStyle,
            tone: dna.tone,
          },
        });
        const persistedSuggestions: CampaignSuggestion[] = [];
        for (const suggestion of generatedSuggestions) {
          const asset = await marketingAgentApi.saveCampaignAsset(campaign.id, {
            assetType: assetTypeForRatio(aspectRatio),
            title: suggestion.title,
            description: suggestion.description,
            prompt: suggestion.prompt,
            mimeType: suggestion.mimeType,
            imageDataUrl: suggestion.imageDataUrl,
          });
          persistedSuggestions.push({
            ...suggestion,
            assetId: asset.id,
            imageDataUrl: asset.contentUrl,
            isTemplate: false,
          });
        }
        setSuggestions(persistedSuggestions);
        setActiveCampaignId(campaign.id);
        await refreshCampaignLibrary(business.id);
        updateGenerationStep("save", "complete", "Draft and assets saved");
        setStatus(`${persistedSuggestions.length} AI suggestions are ready and saved as a draft.`);
      } catch (saveError) {
        updateGenerationStep("save", "error", "Generated, but the draft could not be saved");
        setStatus(
          `${result.suggestions.length} suggestions are ready, but could not be saved: ${
            saveError instanceof Error ? saveError.message : "persistence failed"
          }`
        );
      } finally {
        setIsSaving(false);
      }
    } catch (error) {
      setGenerationSteps((current) => current.map((step) =>
        step.state === "running" ? { ...step, state: "error", detail: "This stage failed — try again" } : step
      ));
      setStatus(error instanceof Error ? error.message : "Campaign generation failed. Please try again.");
    } finally {
      setIsGenerating(false);
    }
  }

  function updateGenerationStep(id: GenerationStepId, state: GenerationStepState, detail: string) {
    setGenerationSteps((current) => current.map((step) =>
      step.id === id ? { ...step, state, detail } : step
    ));
  }

  function handleSuggestionAction(suggestion: CampaignSuggestion, index: number, trigger?: HTMLButtonElement) {
    if (suggestion.imageDataUrl && !suggestion.isTemplate) {
      setSelectedSuggestion(suggestion.title);
      const reviewedDna = loadBrandDna(websiteUrl);
      const nextCustomization = {
        index,
        headline: suggestion.title,
        message: suggestion.description,
        callToAction,
        aspectRatio: suggestion.aspectRatio || aspectRatio,
        backgroundColor: reviewedDna?.colors[0] || "#101516",
        accentColor: reviewedDna?.colors[1] || "#56cbb3",
        instructions: "Keep the website photo prominent and preserve clear, readable text hierarchy.",
      };
      customizerTriggerRef.current = trigger || null;
      setCustomizationSourceRatio("");
      customizationHistoryRef.current = [];
      setCustomizationHistory([]);
      lastCustomizationEditRef.current = null;
      setCustomization(nextCustomization);
      setCustomizationBaseline(nextCustomization);
      return;
    }
    void generateBrief(suggestion.prompt || suggestion.description);
  }

  async function applyCustomization() {
    if (!customization) return;
    setIsCustomizing(true);
    const currentSuggestion = suggestions[customization.index];

    if (!customizationRequiresAi) {
      setStatus(`Saving copy changes to "${customization.headline}"...`);
      try {
        const updatedSuggestion: CampaignSuggestion = {
          ...currentSuggestion,
          title: customization.headline,
          description: customization.message,
          aspectRatio: customization.aspectRatio,
        };
        setSuggestions((current) => current.map((suggestion, index) =>
          index === customization.index ? updatedSuggestion : suggestion
        ));
        if (activeCampaignId && currentSuggestion?.assetId) {
          const imageDataUrl = await resolveAssetDataUrl(
            currentSuggestion.imageDataUrl,
            currentSuggestion.mimeType
          );
          const savedAsset = await marketingAgentApi.updateCampaignAsset(
            activeCampaignId,
            currentSuggestion.assetId,
            {
              assetType: assetTypeForRatio(customization.aspectRatio),
              title: customization.headline,
              description: customization.message,
              prompt: currentSuggestion.prompt,
              mimeType: currentSuggestion.mimeType,
              imageDataUrl,
              changeNote: "Updated campaign copy",
            }
          );
          setSuggestions((current) => current.map((suggestion, index) =>
            index === customization.index
              ? { ...updatedSuggestion, assetId: savedAsset.id, imageDataUrl: savedAsset.contentUrl }
              : suggestion
          ));
          await refreshCampaignLibrary();
        }
        setCallToAction(customization.callToAction);
        setStatus(`Copy updated without regenerating the visual.`);
        finishClosingCustomizer();
      } catch (error) {
        setStatus(error instanceof Error ? error.message : "Could not save copy changes.");
      } finally {
        setIsCustomizing(false);
      }
      return;
    }

    setStatus(`Regenerating the visual for "${customization.headline}" with AI...`);

    try {
      const dna = await getReviewedBrandDna();
      const customizationDemand = [
        `Customize only this selected campaign poster.`,
        `Recompose the complete poster for aspect ratio ${customization.aspectRatio}; do not pad, letterbox, center, or scale the previous composition.`,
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
        callToAction: customization.callToAction,
        fonts: dna.fonts,
        visualStyle: dna.visualStyle,
      });
      const referenceImageDataUrl = await extractEmbeddedPosterPhoto(
        currentSuggestion.imageDataUrl,
        currentSuggestion.mimeType
      );
      if (!referenceImageDataUrl) {
        throw new Error("The selected poster does not contain a reusable source photo. Generate a fresh campaign poster before converting its format.");
      }
      const result = await marketingAgentApi.generatePoster({
        clientDemand: imageBrief,
        brandContext: [
          `Business: ${dna.businessName}`,
          `Website: ${websiteUrl}`,
          `Tone: ${dna.tone}`,
          `Audience: ${dna.audience}`,
          `Summary: ${dna.sourceSummary}`,
          `Required colors: ${customization.backgroundColor}, ${customization.accentColor}`,
          `Fonts: ${dna.fonts.join(", ")}`,
          `Visual style: ${dna.visualStyle}`,
          `Brand values: ${dna.brandValues.join(", ")}`,
        ].join("\n"),
        campaignGoal: customization.message,
        callToAction: customization.callToAction,
        websiteUrl,
        aspectRatio: customization.aspectRatio,
        referenceImageDataUrl,
      });
      const customizedSuggestion: CampaignSuggestion = {
        ...currentSuggestion,
        title: customization.headline,
        description: customization.message,
        prompt: result.prompt,
        imageDataUrl: result.imageDataUrl,
        mimeType: result.mimeType,
        isTemplate: false,
        aspectRatio: customization.aspectRatio,
      };
      setSuggestions((current) =>
        current.map((suggestion, index) =>
          index === customization.index ? customizedSuggestion : suggestion
        )
      );
      if (activeCampaignId && currentSuggestion?.assetId) {
        const savedAsset = await marketingAgentApi.updateCampaignAsset(
          activeCampaignId,
          currentSuggestion.assetId,
          {
            assetType: assetTypeForRatio(customization.aspectRatio),
            title: customization.headline,
            description: customization.message,
            prompt: result.prompt,
            mimeType: result.mimeType,
            imageDataUrl: result.imageDataUrl,
            changeNote: customization.instructions || "Customized poster with AI",
          }
        );
        setSuggestions((current) => current.map((suggestion, index) =>
          index === customization.index
            ? { ...customizedSuggestion, assetId: savedAsset.id, imageDataUrl: savedAsset.contentUrl }
            : suggestion
        ));
        await refreshCampaignLibrary();
      }
      setCallToAction(customization.callToAction);
      setAspectRatio(customization.aspectRatio);
      setStatus(`Customized campaign "${customization.headline}" is ready.`);
      finishClosingCustomizer();
    } catch (error) {
      setStatus(error instanceof Error ? error.message : "Campaign customization failed.");
    } finally {
      setIsCustomizing(false);
    }
  }

  function closeCustomizer() {
    if (editorBusy) return;
    finishClosingCustomizer();
  }

  function updateCustomizationField(field: CustomizableField, value: string) {
    if (!customization || customization[field] === value || editorBusy) return;
    const now = Date.now();
    const previousEdit = lastCustomizationEditRef.current;
    const needsCheckpoint = !previousEdit || previousEdit.field !== field || now - previousEdit.at > 800;
    if (needsCheckpoint) {
      const nextHistory = [...customizationHistoryRef.current, { ...customization }].slice(-30);
      customizationHistoryRef.current = nextHistory;
      setCustomizationHistory(nextHistory);
    }
    lastCustomizationEditRef.current = { field, at: now };
    setCustomization({ ...customization, [field]: value });
  }

  function undoCustomization() {
    if (isCustomizingRef.current) return;
    if (customizationHistoryRef.current.length) {
      const nextHistory = customizationHistoryRef.current.slice(0, -1);
      const previous = customizationHistoryRef.current[customizationHistoryRef.current.length - 1];
      customizationHistoryRef.current = nextHistory;
      setCustomizationHistory(nextHistory);
      setCustomization(previous);
      lastCustomizationEditRef.current = null;
      return;
    }
    void undoSavedCustomization();
  }
  undoCustomizationRef.current = undoCustomization;

  async function undoSavedCustomization() {
    if (!customization || !activeCampaignId) return;
    const currentSuggestion = suggestions[customization.index];
    if (!currentSuggestion?.assetId) return;
    setIsUndoing(true);
    setStatus(`Restoring the previous version of "${currentSuggestion.title}"...`);
    try {
      const restored = await marketingAgentApi.undoCampaignAsset(
        activeCampaignId,
        currentSuggestion.assetId
      );
      const restoredRatio = ratioForAssetType(restored.assetType);
      const restoredCustomization: CampaignCustomization = {
        ...customization,
        headline: restored.title,
        message: restored.description,
        aspectRatio: restoredRatio,
      };
      setSuggestions((current) => current.map((suggestion, index) =>
        index === customization.index
          ? {
              ...suggestion,
              title: restored.title,
              description: restored.description,
              prompt: restored.prompt,
              mimeType: restored.mimeType,
              imageDataUrl: restored.contentUrl,
              aspectRatio: restoredRatio,
            }
          : suggestion
      ));
      setCustomization(restoredCustomization);
      setCustomizationBaseline(restoredCustomization);
      setCustomizationSourceRatio("");
      customizationHistoryRef.current = [];
      setCustomizationHistory([]);
      lastCustomizationEditRef.current = null;
      if (showVersions) setVersions(await marketingAgentApi.listCampaignVersions(activeCampaignId));
      await refreshCampaignLibrary();
      setStatus(`Restored the previous ${formatRatio(restoredRatio)} poster.`);
    } catch (error) {
      setStatus(error instanceof Error ? error.message : "Could not undo the saved poster change.");
    } finally {
      setIsUndoing(false);
    }
  }

  function finishClosingCustomizer() {
    setCustomization(null);
    setCustomizationBaseline(null);
    setCustomizationSourceRatio("");
    customizationHistoryRef.current = [];
    setCustomizationHistory([]);
    lastCustomizationEditRef.current = null;
    window.setTimeout(() => customizerTriggerRef.current?.focus(), 0);
  }

  async function downloadSuggestion(suggestion: CampaignSuggestion, index: number) {
    if (!suggestion.imageDataUrl) return;
    setDownloadingSuggestion(index);
    setStatus(`Preparing "${suggestion.title}" for download...`);
    try {
      const response = await fetch(suggestion.imageDataUrl);
      if (!response.ok) throw new Error(`Asset download failed (${response.status}).`);
      const blob = await response.blob();
      const mimeType = blob.type || suggestion.mimeType;
      const objectUrl = URL.createObjectURL(blob);
      const link = document.createElement("a");
      link.href = objectUrl;
      link.download = `${slugify(suggestion.title) || `campaign-suggestion-${index + 1}`}.${fileExtensionForMime(mimeType)}`;
      document.body.appendChild(link);
      link.click();
      link.remove();
      window.setTimeout(() => URL.revokeObjectURL(objectUrl), 1_000);
      setStatus(`Downloaded "${suggestion.title}".`);
    } catch (error) {
      setStatus(error instanceof Error ? error.message : "Could not download this campaign asset.");
    } finally {
      setDownloadingSuggestion(null);
    }
  }

  function openSavedCampaign(campaign: SavedCampaign) {
    setActiveCampaignId(campaign.id);
    setSuggestions(campaign.assets.map((asset) => ({
      title: asset.title,
      description: asset.description,
      prompt: asset.prompt,
      imageDataUrl: asset.contentUrl,
      mimeType: asset.mimeType,
      assetId: asset.id,
      isTemplate: false,
      aspectRatio: ratioForAssetType(asset.assetType),
    })));
    setPrompt(String(campaign.brief.demand || campaign.objective));
    setSelectedSuggestion("");
    setShowVersions(false);
    setStatus(`Opened saved campaign "${campaign.name}".`);
    window.scrollTo({ top: 0, behavior: "smooth" });
  }

  async function confirmDeleteCampaign() {
    const campaign = campaignPendingDelete;
    if (!campaign) return;
    setDeletingCampaignId(campaign.id);
    try {
      await marketingAgentApi.deleteCampaign(campaign.id);
      setSavedCampaigns((current) => current.filter((saved) => saved.id !== campaign.id));
      if (activeCampaignId === campaign.id) {
        setActiveCampaignId("");
        setSuggestions(starterSuggestions);
        setSelectedSuggestion("");
        setShowVersions(false);
      }
      setStatus(`Deleted "${campaign.name}".`);
      setCampaignPendingDelete(null);
    } catch (error) {
      setStatus(error instanceof Error ? error.message : "Could not delete this campaign.");
    } finally {
      setDeletingCampaignId("");
    }
  }

  async function transitionActiveCampaign(nextStatus: CampaignStatus) {
    if (!activeCampaign) return;
    setIsSaving(true);
    try {
      await marketingAgentApi.transitionCampaign(
        activeCampaign.id,
        nextStatus,
        nextStatus === "needs_review" ? "Submitted for human review" : "Approved by user"
      );
      await refreshCampaignLibrary();
      setStatus(`Campaign moved to ${formatStatus(nextStatus)}.`);
    } catch (error) {
      setStatus(error instanceof Error ? error.message : "Could not update campaign status.");
    } finally {
      setIsSaving(false);
    }
  }

  async function toggleVersionHistory() {
    if (!activeCampaignId) return;
    if (!showVersions) {
      try {
        setVersions(await marketingAgentApi.listCampaignVersions(activeCampaignId));
      } catch (error) {
        setStatus(error instanceof Error ? error.message : "Could not load version history.");
        return;
      }
    }
    setShowVersions((current) => !current);
  }

  async function restoreVersionCopy(version: CampaignVersion) {
    if (!activeCampaignId || !version.assetId) return;
    const currentSuggestion = suggestions.find((suggestion) => suggestion.assetId === version.assetId);
    if (!currentSuggestion) {
      setStatus("This version belongs to an asset that is not currently available.");
      return;
    }
    setIsSaving(true);
    try {
      const title = snapshotText(version, "title", currentSuggestion.title);
      const description = snapshotText(version, "description", currentSuggestion.description);
      const promptValue = snapshotText(version, "prompt", currentSuggestion.prompt);
      const mimeType = snapshotText(version, "mime_type", currentSuggestion.mimeType);
      const assetType = snapshotText(
        version,
        "asset_type",
        assetTypeForRatio(currentSuggestion.aspectRatio || aspectRatio)
      );
      const imageDataUrl = await resolveAssetDataUrl(currentSuggestion.imageDataUrl, mimeType);
      const savedAsset = await marketingAgentApi.updateCampaignAsset(
        activeCampaignId,
        version.assetId,
        {
          assetType,
          title,
          description,
          prompt: promptValue,
          mimeType,
          imageDataUrl,
          changeNote: `Restored copy from version ${version.versionNumber}`,
        }
      );
      setSuggestions((current) => current.map((suggestion) =>
        suggestion.assetId === version.assetId
          ? { ...suggestion, title, description, prompt: promptValue, imageDataUrl: savedAsset.contentUrl }
          : suggestion
      ));
      setVersions(await marketingAgentApi.listCampaignVersions(activeCampaignId));
      await refreshCampaignLibrary();
      setStatus(`Restored copy from version ${version.versionNumber}. The current visual was preserved.`);
    } catch (error) {
      setStatus(error instanceof Error ? error.message : "Could not restore this version.");
    } finally {
      setIsSaving(false);
    }
  }

  return (
    <main className="campaign-dashboard">
      <WorkspaceSidebar activeRoute="/campaigns" onNavigate={onNavigate} />

      <section className="campaign-workspace">
        <header className="campaign-userbar">
          <UserMenu compact onOpenProfile={() => onNavigate("/profile")} />
        </header>

        <section className="campaign-heading">
          <WorkspaceBackButton onClick={() => onNavigate("/overview")} label="Back to overview" />
          <h1>Campaigns</h1>
          <p>Turn one focused brief into saved, brand-aware campaign directions.</p>
        </section>

        <CampaignGenerationProgress steps={generationSteps} message={status} />

        <section className="campaign-composer" aria-label="Campaign brief generator">
          <textarea
            value={prompt}
            onChange={(event) => setPrompt(event.target.value)}
            placeholder="Describe the subject, audience, offer, message, and visual direction you want"
            aria-label="Campaign description"
            aria-invalid={prompt.length > 0 && prompt.trim().length < 12}
            minLength={12}
            required
          />
          <div className="campaign-primary-controls">
            <fieldset className="campaign-format-control">
              <legend>Format</legend>
              <div>
                {[
                  ["1:1", "Square"],
                  ["4:5", "Portrait"],
                  ["9:16", "Story"],
                  ["16:9", "Wide"],
                ].map(([value, label]) => (
                  <button
                    className={aspectRatio === value ? "active" : ""}
                    type="button"
                    key={value}
                    onClick={() => setAspectRatio(value)}
                    aria-pressed={aspectRatio === value}
                  >
                    <strong>{value}</strong><span>{label}</span>
                  </button>
                ))}
              </div>
            </fieldset>
          </div>
          <div className="campaign-composer-controls">
            <button className="generate-brief-button" type="button" onClick={() => void generateBrief()} disabled={isGenerating || prompt.trim().length < 12}>
              {isGenerating ? "Creating campaign..." : "Generate campaign"}
            </button>
          </div>
        </section>

        <p className="campaign-disclaimer">AI can make mistakes, so review campaign details before publishing.</p>

        {activeCampaign && (
          <section className="campaign-lifecycle" aria-label="Active campaign workflow">
            <header>
              <div>
                <span>Active campaign</span>
                <strong>{activeCampaign.name}</strong>
                <small>{activeCampaign.assets.length} saved assets</small>
              </div>
              <button type="button" onClick={() => void toggleVersionHistory()}>
                {showVersions ? "Hide history" : "View version history"}
              </button>
            </header>
            <CampaignLifecycleSteps status={activeCampaign.status} />
            <footer>
              <p>{lifecycleGuidance(activeCampaign.status)}</p>
              <div className="campaign-active-actions">
              {activeCampaign.status === "draft" && (
                <button type="button" onClick={() => void transitionActiveCampaign("needs_review")} disabled={isSaving}>
                  Send to human review
                </button>
              )}
              {activeCampaign.status === "needs_review" && (
                <button type="button" onClick={() => void transitionActiveCampaign("approved")} disabled={isSaving}>
                  Approve after review
                </button>
              )}
              {activeCampaign.status === "approved" && (
                <button
                  type="button"
                  onClick={() => void marketingAgentApi.downloadCampaignExport(activeCampaign.id, activeCampaign.name)}
                >
                  Export package
                </button>
              )}
              </div>
            </footer>
          </section>
        )}

        {showVersions && versions.length > 0 && (
          <section className="campaign-version-history" aria-label="Campaign version history">
            {versions.map((version) => (
              <article key={version.id}>
                <div className="campaign-version-thumb" aria-hidden="true">
                  {version.assetId && suggestions.find((suggestion) => suggestion.assetId === version.assetId)?.imageDataUrl
                    ? <img src={suggestions.find((suggestion) => suggestion.assetId === version.assetId)?.imageDataUrl} alt="" />
                    : <span>V{version.versionNumber}</span>}
                </div>
                <div>
                  <strong>Version {version.versionNumber}</strong>
                  <span>{version.changeNote || "Campaign updated"}</span>
                  <time>{new Date(version.createdAt).toLocaleString()}</time>
                </div>
                <div className="campaign-version-actions">
                  <button type="button" onClick={() => setPreviewVersionId(version.id)}>Preview details</button>
                  <button type="button" onClick={() => void restoreVersionCopy(version)} disabled={!version.assetId || isSaving}>Restore copy</button>
                </div>
              </article>
            ))}
            {previewVersion && (
              <aside className="campaign-version-preview" aria-live="polite">
                <div><span>Version {previewVersion.versionNumber}</span><button type="button" onClick={() => setPreviewVersionId("")}>Close preview</button></div>
                <h3>{snapshotText(previewVersion, "title", "Campaign asset")}</h3>
                <p>{snapshotText(previewVersion, "description", "No description was recorded for this version.")}</p>
                <small>Restoring applies this copy and metadata while preserving the current image.</small>
              </aside>
            )}
          </section>
        )}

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
                  onClick={(event) => handleSuggestionAction(suggestion, index, event.currentTarget)}
                  disabled={isGenerating}
                >
                  {suggestion.imageDataUrl ? (
                    <>
                      <img
                        src={suggestion.imageDataUrl}
                        alt={`${suggestion.isTemplate ? "Campaign template" : "AI campaign suggestion"}: ${suggestion.title}`}
                        style={{ aspectRatio: cssAspectRatio(suggestion.aspectRatio) }}
                      />
                      {suggestion.isTemplate && <span className="campaign-template-affordance">Template · Generate with your brand</span>}
                    </>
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
                    <button type="button" onClick={(event) => handleSuggestionAction(suggestion, index, event.currentTarget)} disabled={isGenerating}>
                      {suggestion.imageDataUrl && !suggestion.isTemplate ? "Customize" : "Create campaign"}
                    </button>
                    {suggestion.imageDataUrl && (
                      <button
                        type="button"
                        onClick={() => void downloadSuggestion(suggestion, index)}
                        disabled={downloadingSuggestion === index}
                      >
                        {downloadingSuggestion === index ? "Preparing..." : "Download"}
                      </button>
                    )}
                  </div>
                </div>
              </article>
            ))}
          </div>
        </section>

        <section className="campaign-library" aria-labelledby="campaign-library-title">
          <div className="campaign-library-heading">
            <div>
              <h2 id="campaign-library-title">Saved campaigns</h2>
              <p>Return to a draft, review its assets, and continue where you left off.</p>
            </div>
            <span>{savedCampaigns.length}</span>
          </div>
          {savedCampaigns.length > 0 ? (
            <div className="campaign-library-list">
              {savedCampaigns.map((campaign) => (
                <article className={campaign.id === activeCampaignId ? "active" : ""} key={campaign.id}>
                  <button type="button" onClick={() => openSavedCampaign(campaign)}>
                    <span className={`campaign-status status-${campaign.status}`}>{formatStatus(campaign.status)}</span>
                    <strong>{campaign.name}</strong>
                    <small>
                      {campaignWebsiteLabel(campaign)} · {campaign.assets.length} assets · Updated {new Date(campaign.updatedAt).toLocaleDateString()}
                    </small>
                  </button>
                  <div className="campaign-library-thumbnails" aria-hidden="true">
                    {campaign.assets.slice(0, 3).map((asset) => (
                      <img key={asset.id} src={asset.contentUrl} alt="" />
                    ))}
                  </div>
                  <button
                    type="button"
                    className="campaign-library-delete"
                    aria-label={`Delete "${campaign.name}"`}
                    onClick={() => setCampaignPendingDelete(campaign)}
                    disabled={deletingCampaignId === campaign.id}
                  >
                    {deletingCampaignId === campaign.id ? "Deleting..." : "Delete"}
                  </button>
                </article>
              ))}
            </div>
          ) : (
            <p className="campaign-library-empty">Your generated campaigns will appear here automatically.</p>
          )}
        </section>
      </section>

      {customization && (
        <div className="campaign-customizer-backdrop" role="presentation" onMouseDown={closeCustomizer}>
          <section
            className="campaign-customizer"
            ref={customizerRef}
            role="dialog"
            aria-modal="true"
            aria-labelledby="campaign-customizer-title"
            aria-describedby="campaign-customizer-description"
            onMouseDown={(event) => event.stopPropagation()}
          >
            <header>
              <div>
                <span>Campaign editor</span>
                <h2 id="campaign-customizer-title">Customize this design</h2>
              </div>
              <div className="campaign-editor-header-actions">
                <button
                  className="campaign-undo-button"
                  type="button"
                  onClick={undoCustomization}
                  disabled={editorBusy || (customizationHistory.length === 0 && !suggestions[customization.index]?.assetId)}
                  title={customizationHistory.length
                    ? `Undo last edit (${customizationHistory.length} available)`
                    : suggestions[customization.index]?.assetId
                      ? "Undo the last saved customization, including its format"
                      : "Nothing to undo"}
                ><i aria-hidden="true">&#8630;</i> {isUndoing ? "Undoing..." : "Undo"}</button>
                <button type="button" onClick={closeCustomizer} disabled={editorBusy} aria-label="Close campaign editor">Close</button>
              </div>
            </header>

            <div className="campaign-customizer-layout">
              <section className="campaign-customizer-preview">
                <div
                  className={`campaign-copy-preview ${editorBusy ? "is-rebuilding" : ""}`}
                  style={{ aspectRatio: cssAspectRatio(currentPosterRatio) }}
                >
                  <img
                    src={suggestions[customization.index]?.imageDataUrl}
                    alt={`Preview of ${customization.headline}`}
                    onLoad={(event) => {
                      const detected = nearestAspectRatio(event.currentTarget.naturalWidth, event.currentTarget.naturalHeight);
                      if (detected && detected !== customizationSourceRatio) setCustomizationSourceRatio(detected);
                    }}
                  />
                  {editorBusy && <span className="campaign-rebuild-overlay">{isUndoing ? "Restoring the previous poster format" : `Recomposing for ${formatRatio(customization.aspectRatio)}`}</span>}
                </div>
                <small id="campaign-customizer-description">
                  {customizationRatioChanged
                    ? `Actual poster: ${formatRatio(currentPosterRatio)}. Regenerate to rebuild the image, copy layout, logo, and CTA for ${formatRatio(customization.aspectRatio)}.`
                    : "Your saved poster and downloaded file will use the same design."}
                </small>
              </section>

              <form
                className="campaign-customizer-form"
                onSubmit={(event) => {
                  event.preventDefault();
                  void applyCustomization();
                }}
              >
                <fieldset className="campaign-customizer-group instant-group" disabled={editorBusy}>
                  <legend><span>Campaign copy</span> Message</legend>
                  <p>Keep the headline short and the message focused on one audience benefit.</p>
                  <label>
                    Headline
                    <input
                      value={customization.headline}
                      onChange={(event) => updateCustomizationField("headline", event.target.value)}
                      maxLength={80}
                      required
                    />
                  </label>
                  <label>
                    Campaign message
                    <textarea
                      value={customization.message}
                      onChange={(event) => updateCustomizationField("message", event.target.value)}
                      required
                    />
                  </label>
                  <label>
                    CTA
                    <input
                      value={customization.callToAction}
                      onChange={(event) => updateCustomizationField("callToAction", event.target.value)}
                      maxLength={28}
                    />
                  </label>
                </fieldset>
                <fieldset className="campaign-customizer-group ai-group" disabled={editorBusy}>
                  <legend><span>Design system</span> Visual direction</legend>
                  <p>All changes rebuild one consistent, downloadable poster.</p>
                  <div className="campaign-customizer-row">
                  <label>
                    Format
                    <select
                      value={customization.aspectRatio}
                      onChange={(event) => updateCustomizationField("aspectRatio", event.target.value)}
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
                    <span><input type="color" value={customization.backgroundColor} onChange={(event) => updateCustomizationField("backgroundColor", event.target.value)} />{customization.backgroundColor}</span>
                  </label>
                  <label>
                    Accent
                    <span><input type="color" value={customization.accentColor} onChange={(event) => updateCustomizationField("accentColor", event.target.value)} />{customization.accentColor}</span>
                  </label>
                  </div>
                  <label>
                    Creative direction
                    <textarea
                      value={customization.instructions}
                      onChange={(event) => updateCustomizationField("instructions", event.target.value)}
                    />
                  </label>
                </fieldset>
                <div className="campaign-customizer-actions">
                  <button type="button" onClick={closeCustomizer} disabled={editorBusy}>Cancel</button>
                  <button type="submit" disabled={editorBusy}>
                    {isCustomizing
                      ? customizationRequiresAi ? "Regenerating visual..." : "Saving copy..."
                      : customizationRequiresAi ? "Regenerate visual with AI" : "Save copy changes"}
                  </button>
                </div>
              </form>
            </div>
          </section>
        </div>
      )}

      {campaignPendingDelete && (
        <div
          className="campaign-delete-backdrop"
          role="presentation"
          onMouseDown={() => setCampaignPendingDelete(null)}
        >
          <section
            className="campaign-delete-dialog"
            role="dialog"
            aria-modal="true"
            aria-labelledby="campaign-delete-title"
            aria-describedby="campaign-delete-description"
            onMouseDown={(event) => event.stopPropagation()}
          >
            <h2 id="campaign-delete-title">Delete this campaign?</h2>
            <p id="campaign-delete-description">
              "{campaignPendingDelete.name}" and its saved assets will be permanently removed. This cannot be undone.
            </p>
            <div className="campaign-delete-actions">
              <button
                type="button"
                onClick={() => setCampaignPendingDelete(null)}
                disabled={deletingCampaignId === campaignPendingDelete.id}
              >
                Cancel
              </button>
              <button
                type="button"
                className="campaign-delete-confirm"
                onClick={() => void confirmDeleteCampaign()}
                disabled={deletingCampaignId === campaignPendingDelete.id}
              >
                {deletingCampaignId === campaignPendingDelete.id ? "Deleting..." : "Delete campaign"}
              </button>
            </div>
          </section>
        </div>
      )}
    </main>
  );
}

function CampaignGenerationProgress({ steps, message }: { steps: GenerationStep[]; message: string }) {
  return (
    <section className="campaign-generation-progress" aria-label="Campaign generation progress" aria-live="polite">
      <ol>
        {steps.map((step, index) => (
          <li className={`state-${step.state}`} key={step.id}>
            <span>{step.state === "complete" ? "✓" : step.state === "error" ? "!" : index + 1}</span>
            <div><strong>{step.label}</strong><small>{step.detail}</small></div>
          </li>
        ))}
      </ol>
      <p>{message}</p>
    </section>
  );
}

function CampaignLifecycleSteps({ status }: { status: CampaignStatus }) {
  const stages: Array<{ status: CampaignStatus; label: string; detail: string }> = [
    { status: "draft", label: "Draft", detail: "Create and edit assets" },
    { status: "needs_review", label: "Human review", detail: "You or a teammate checks the campaign" },
    { status: "approved", label: "Approved", detail: "Ready to export or schedule" },
  ];
  const statusOrder: CampaignStatus[] = ["draft", "needs_review", "approved", "scheduled", "published", "archived"];
  const currentIndex = statusOrder.indexOf(status);
  return (
    <ol className="campaign-lifecycle-steps">
      {stages.map((stage, index) => {
        const stageIndex = statusOrder.indexOf(stage.status);
        const state = stageIndex < currentIndex ? "complete" : stageIndex === currentIndex ? "current" : "upcoming";
        return (
          <li className={state} key={stage.status}>
            <span>{state === "complete" ? "✓" : index + 1}</span>
            <div><strong>{stage.label}</strong><small>{stage.detail}</small></div>
          </li>
        );
      })}
    </ol>
  );
}

function lifecycleGuidance(status: CampaignStatus) {
  if (status === "draft") return "Next: send this campaign to yourself or a teammate for a deliberate content and visual check.";
  if (status === "needs_review") return "Review the copy, claims, CTA, and imagery. Approval confirms the campaign is ready for use.";
  if (status === "approved") return "Approved campaigns are ready to export. Further edits will create a traceable new version.";
  return `This campaign is ${formatStatus(status).toLowerCase()}. Its approval history remains available.`;
}

function snapshotText(version: CampaignVersion, key: string, fallback: string) {
  const value = version.snapshot[key];
  return typeof value === "string" && value.trim() ? value : fallback;
}

interface CampaignImageBriefInput {
  businessName: string;
  colors: string[];
  tone: string;
  audience: string;
  campaignDemand: string;
  aspectRatio: string;
  callToAction: string;
  fonts: string[];
  visualStyle: string;
}

function buildCampaignImageBrief(input: CampaignImageBriefInput) {
  const output = outputSpec(input.aspectRatio);
  return [
    "Project context: frontend campaign workspace at /campaigns.",
    `Brand name: ${input.businessName}.`,
    `Primary brand colors: ${input.colors.join(", ")}.`,
    `Use only the scraped brand palette: ${input.colors.join(", ")}.`,
    `Typography direction: ${input.fonts.join(", ") || "match the connected website"}.`,
    `Visual style: ${input.visualStyle}.`,
    `Target audience and mood: ${input.audience}; ${input.tone}.`,
    `Campaign focal content: ${input.campaignDemand}.`,
    "Keep the main product or service visually prominent.",
    "Use relevant imagery from the connected website when available.",
    `Deliverables: create 3 unique ${output.label} variations at ${output.size}, aspect ratio ${input.aspectRatio}.`,
    `Optional CTA text: "${input.callToAction}". Keep text minimal and readable.`,
    `Composition: ${output.composition}`,
    "Match the connected website's visual language. Do not copy the marketing-agent application's own colors or button styling.",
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

function fileExtensionForMime(mimeType: string) {
  if (mimeType.includes("svg")) return "svg";
  if (mimeType.includes("jpeg")) return "jpg";
  if (mimeType.includes("webp")) return "webp";
  return "png";
}

function getWebsiteName(websiteUrl: string) {
  try {
    return new URL(websiteUrl).hostname.replace(/^www\./, "").split(".")[0] || "My business";
  } catch {
    return "My business";
  }
}

function assetTypeForRatio(aspectRatio: string) {
  if (aspectRatio === "16:9") return "campaign_hero";
  if (aspectRatio === "9:16") return "social_story";
  if (aspectRatio === "1:1") return "social_square";
  return "social_portrait";
}

function formatStatus(status: CampaignStatus) {
  return status.replace(/_/g, " ").replace(/^./, (letter) => letter.toUpperCase());
}

function campaignWebsiteLabel(campaign: SavedCampaign) {
  const websiteUrl = campaign.brief?.websiteUrl;
  return typeof websiteUrl === "string" && websiteUrl ? getWebsiteName(websiteUrl) : "Unknown site";
}

function ratioForAssetType(assetType: string) {
  if (assetType === "campaign_hero") return "16:9";
  if (assetType === "social_story") return "9:16";
  if (assetType === "social_square") return "1:1";
  return "4:5";
}

function cssAspectRatio(aspectRatio = "4:5") {
  return aspectRatio.replace(":", " / ");
}

function formatRatio(aspectRatio: string) {
  const labels: Record<string, string> = {
    "1:1": "Square 1:1",
    "4:5": "Portrait 4:5",
    "9:16": "Story 9:16",
    "16:9": "Landscape 16:9",
  };
  return labels[aspectRatio] || aspectRatio;
}

function nearestAspectRatio(width: number, height: number) {
  if (!width || !height) return "";
  const actual = width / height;
  const ratios: Array<[string, number]> = [["1:1", 1], ["4:5", 4 / 5], ["9:16", 9 / 16], ["16:9", 16 / 9]];
  return ratios.reduce((best, candidate) =>
    Math.abs(candidate[1] - actual) < Math.abs(best[1] - actual) ? candidate : best
  )[0];
}

async function resolveAssetDataUrl(source: string, fallbackMimeType: string) {
  if (source.startsWith("data:")) return source;
  const response = await fetch(source);
  if (!response.ok) throw new Error("Could not load the existing campaign visual for this copy update.");
  const blob = await response.blob();
  const mimeType = blob.type || fallbackMimeType;
  const encoded = await new Promise<string>((resolve, reject) => {
    const reader = new FileReader();
    reader.onload = () => resolve(String(reader.result));
    reader.onerror = () => reject(new Error("Could not prepare the campaign visual for saving."));
    reader.readAsDataURL(blob.slice(0, blob.size, mimeType));
  });
  return encoded;
}

async function extractEmbeddedPosterPhoto(source: string, fallbackMimeType: string) {
  const posterDataUrl = await resolveAssetDataUrl(source, fallbackMimeType);
  if (!posterDataUrl.startsWith("data:image/svg+xml")) return "";
  const separator = posterDataUrl.indexOf(",");
  if (separator < 0) return "";
  const header = posterDataUrl.slice(0, separator);
  const payload = posterDataUrl.slice(separator + 1);
  let svg = "";
  try {
    svg = header.includes(";base64") ? atob(payload) : decodeURIComponent(payload);
  } catch {
    return "";
  }
  const match = svg.match(/<image\b[^>]*(?:href|xlink:href)="(data:image\/(?!svg\+xml)[^"]+)"/i);
  return match?.[1]?.replace(/&amp;/g, "&") || "";
}
