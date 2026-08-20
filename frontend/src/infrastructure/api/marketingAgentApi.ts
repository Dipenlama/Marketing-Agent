import type { GenerateContentInput } from "../../application/generateContent";
import type { IngestDocumentInput } from "../../application/ingestDocument";
import type { GeneratedContent } from "../../domain/content";
import type { DomainDocument } from "../../domain/domainDocument";
import type { BrandDna } from "../../domain/brandDna";
import { AUTH_TOKEN_KEY, type AuthUser } from "../../domain/auth";
import type {
  CampaignStatus,
  CampaignVersion,
  SavedCampaign,
  SavedCampaignAsset,
} from "../../domain/campaign";

const configuredApiBaseUrl = import.meta.env.VITE_API_BASE_URL as string | undefined;
const API_BASE_URLS = Array.from(new Set([
  configuredApiBaseUrl,
  "http://127.0.0.1:8001/api",
  "http://localhost:8001/api",
  "http://127.0.0.1:8000/api",
  "http://localhost:8000/api",
].filter(Boolean) as string[]));

const API_ROOT_URLS = API_BASE_URLS.map((baseUrl) => baseUrl.replace(/\/api$/, ""));
let activeApiBaseUrl = API_BASE_URLS[0];

class ApiResponseError extends Error {}

async function requestJson<T>(path: string, init?: RequestInit): Promise<T> {
  const errors: string[] = [];

  for (const baseUrl of API_BASE_URLS) {
    try {
      const response = await fetch(`${baseUrl}${path}`, withAuth(init));

      if (!response.ok) {
        const detail = await response.text();
        let message = detail;
        try {
          const parsed = JSON.parse(detail) as { detail?: string };
          message = parsed.detail || detail;
        } catch {
          // Keep the plain response body.
        }
        if (response.status === 429 || message.includes("Quota exceeded") || message.includes("RESOURCE_EXHAUSTED")) {
          throw new ApiResponseError("Gemini quota is temporarily exhausted. Please retry after the stated delay or use the local brand-based fallback.");
        }
        throw new ApiResponseError(message || response.statusText || `Request failed (${response.status}).`);
      }

      activeApiBaseUrl = baseUrl;
      return (await response.json()) as T;
    } catch (error) {
      if (error instanceof ApiResponseError) throw error;
      errors.push(`${baseUrl}: ${error instanceof Error ? error.message : "request failed"}`);
    }
  }

  throw new Error(`Backend API is not reachable. Tried ${errors.join("; ")}.`);
}

function withAuth(init?: RequestInit): RequestInit {
  const token = window.localStorage.getItem(AUTH_TOKEN_KEY);
  const headers = new Headers(init?.headers);
  if (token) headers.set("Authorization", `Bearer ${token}`);
  return { ...init, headers };
}

interface AuthUserResponse {
  id: string;
  email: string;
  display_name: string;
  organization: string;
  job_title: string;
  bio: string;
  avatar_color: string;
  created_at: string;
  updated_at: string;
}

function mapAuthUser(data: AuthUserResponse): AuthUser {
  return {
    id: data.id,
    email: data.email,
    displayName: data.display_name,
    organization: data.organization,
    jobTitle: data.job_title,
    bio: data.bio,
    avatarColor: data.avatar_color,
    createdAt: data.created_at,
    updatedAt: data.updated_at,
  };
}

async function requestText(path: string): Promise<string> {
  const errors: string[] = [];
  for (const baseUrl of API_BASE_URLS) {
    try {
      const response = await fetch(`${baseUrl}${path}`, withAuth());
      if (!response.ok) {
        throw new Error(`Backend request failed (${response.status}): ${await response.text()}`);
      }
      activeApiBaseUrl = baseUrl;
      return await response.text();
    } catch (error) {
      errors.push(`${baseUrl}: ${error instanceof Error ? error.message : "request failed"}`);
    }
  }
  throw new Error(`Backend API is not reachable. Tried ${errors.join("; ")}.`);
}

async function requestVoid(path: string, init?: RequestInit): Promise<void> {
  const errors: string[] = [];

  for (const baseUrl of API_BASE_URLS) {
    try {
      const response = await fetch(`${baseUrl}${path}`, withAuth(init));

      if (!response.ok) {
        const detail = await response.text();
        let message = detail;
        try {
          const parsed = JSON.parse(detail) as { detail?: string };
          message = parsed.detail || detail;
        } catch {
          // Keep the plain response body.
        }
        throw new ApiResponseError(message || response.statusText || `Request failed (${response.status}).`);
      }

      activeApiBaseUrl = baseUrl;
      return;
    } catch (error) {
      if (error instanceof ApiResponseError) throw error;
      errors.push(`${baseUrl}: ${error instanceof Error ? error.message : "request failed"}`);
    }
  }

  throw new Error(`Backend API is not reachable. Tried ${errors.join("; ")}.`);
}

function resolveContentUrl(path: string) {
  if (/^https?:\/\//.test(path)) return path;
  return `${activeApiBaseUrl.replace(/\/api$/, "")}${path}`;
}

interface CampaignAssetResponse {
  id: string;
  campaign_id: string;
  asset_type: string;
  title: string;
  description: string;
  prompt: string;
  mime_type: string;
  content_url: string;
  created_at: string;
  updated_at: string;
}

interface CampaignResponse {
  id: string;
  business_id: string;
  name: string;
  objective: string;
  audience: string;
  channel: string;
  status: CampaignStatus;
  brief: Record<string, unknown>;
  created_at: string;
  updated_at: string;
  assets: CampaignAssetResponse[];
}

function mapCampaignAsset(asset: CampaignAssetResponse): SavedCampaignAsset {
  return {
    id: asset.id,
    campaignId: asset.campaign_id,
    assetType: asset.asset_type,
    title: asset.title,
    description: asset.description,
    prompt: asset.prompt,
    mimeType: asset.mime_type,
    contentUrl: resolveContentUrl(asset.content_url),
    createdAt: asset.created_at,
    updatedAt: asset.updated_at,
  };
}

function mapCampaign(campaign: CampaignResponse): SavedCampaign {
  return {
    id: campaign.id,
    businessId: campaign.business_id,
    name: campaign.name,
    objective: campaign.objective,
    audience: campaign.audience,
    channel: campaign.channel,
    status: campaign.status,
    brief: campaign.brief,
    createdAt: campaign.created_at,
    updatedAt: campaign.updated_at,
    assets: campaign.assets.map(mapCampaignAsset),
  };
}

export const marketingAgentApi = {
  async signup(input: {
    displayName: string;
    email: string;
    password: string;
    organization: string;
  }): Promise<{ token: string; user: AuthUser }> {
    const data = await requestJson<{ token: string; user: AuthUserResponse }>("/auth/signup", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        display_name: input.displayName,
        email: input.email,
        password: input.password,
        organization: input.organization,
      }),
    });
    return { token: data.token, user: mapAuthUser(data.user) };
  },

  async login(input: { email: string; password: string }): Promise<{ token: string; user: AuthUser }> {
    const data = await requestJson<{ token: string; user: AuthUserResponse }>("/auth/login", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(input),
    });
    return { token: data.token, user: mapAuthUser(data.user) };
  },

  async getCurrentUser(): Promise<AuthUser> {
    return mapAuthUser(await requestJson<AuthUserResponse>("/auth/me"));
  },

  async updateProfile(input: {
    displayName: string;
    organization: string;
    jobTitle: string;
    bio: string;
    avatarColor: string;
  }): Promise<AuthUser> {
    const data = await requestJson<AuthUserResponse>("/auth/profile", {
      method: "PATCH",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        display_name: input.displayName,
        organization: input.organization,
        job_title: input.jobTitle,
        bio: input.bio,
        avatar_color: input.avatarColor,
      }),
    });
    return mapAuthUser(data);
  },

  async logout(): Promise<void> {
    for (const baseUrl of API_BASE_URLS) {
      try {
        const response = await fetch(`${baseUrl}/auth/logout`, withAuth({ method: "POST" }));
        if (response.ok) return;
      } catch {
        // Local session cleanup still proceeds if the backend is unavailable.
      }
    }
  },

  async healthCheck(): Promise<boolean> {
    for (const rootUrl of API_ROOT_URLS) {
      try {
        const response = await fetch(`${rootUrl}/health`);
        if (response.ok) {
          return true;
        }
      } catch {
        // Try the next local backend port.
      }
    }
    return false;
  },

  async ingestDocument(input: IngestDocumentInput): Promise<DomainDocument> {
    const data = await requestJson<{ id: string; client_id: string; title: string }>(
      "/domains/documents",
      {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        client_id: input.clientId,
        title: input.title,
        source_type: input.sourceType,
        text: input.text,
        metadata: input.metadata,
      }),
      }
    );
    return {
      id: data.id,
      clientId: data.client_id,
      title: data.title,
      sourceType: input.sourceType,
      metadata: input.metadata,
    };
  },

  async generateContent(input: GenerateContentInput): Promise<GeneratedContent> {
    const data = await requestJson<{
      title: string;
      body: string;
      citations: GeneratedContent["citations"];
      validation?: GeneratedContent["validation"];
      audit_log_id?: string;
    }>("/content/generate", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        client_id: input.clientId,
        campaign_goal: input.campaignGoal,
        channel: input.channel,
        audience_persona: input.audiencePersona,
        call_to_action: input.callToAction,
        max_words: input.maxWords,
        required_keywords: input.requiredKeywords,
      }),
    });
    return {
      title: data.title,
      body: data.body,
      citations: data.citations,
      validation: data.validation,
      auditLogId: data.audit_log_id,
    };
  },

  async generateFeedback(input: {
    clientDemand: string;
    draft: string;
    brandContext: string;
  }): Promise<{ feedback: string }> {
    return requestJson<{ feedback: string }>("/gemini/feedback", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        client_demand: input.clientDemand,
        draft: input.draft,
        brand_context: input.brandContext,
      }),
    });
  },

  async chatWithDnaAgent(input: {
    message: string;
    businessName: string;
    tone: string;
    audience: string;
    sourceSummary: string;
  }): Promise<{
    reply: string;
    intent: "campaign" | "chat";
    campaignBrief: string;
    updates: Partial<Pick<BrandDna, "businessName" | "tone" | "audience" | "sourceSummary">>;
  }> {
    const data = await requestJson<{
      reply: string;
      intent?: string;
      campaign_brief?: string;
      updates: Record<string, string>;
    }>("/gemini/dna-agent", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        message: input.message,
        business_name: input.businessName,
        tone: input.tone,
        audience: input.audience,
        source_summary: input.sourceSummary,
      }),
    });

    const updates: Partial<Pick<BrandDna, "businessName" | "tone" | "audience" | "sourceSummary">> = {};
    if (typeof data.updates?.business_name === "string") updates.businessName = data.updates.business_name;
    if (typeof data.updates?.tone === "string") updates.tone = data.updates.tone;
    if (typeof data.updates?.audience === "string") updates.audience = data.updates.audience;
    if (typeof data.updates?.source_summary === "string") updates.sourceSummary = data.updates.source_summary;

    return {
      reply: data.reply,
      intent: data.intent === "campaign" ? "campaign" : "chat",
      campaignBrief: data.campaign_brief || "",
      updates,
    };
  },

  async generateBrandDna(input: {
    websiteUrl: string;
  }): Promise<BrandDna> {
    const data = await requestJson<{
      business_name: string;
      tone: string;
      audience: string;
      source_summary: string;
      colors: string[];
      fonts: string[];
      logo_url: string;
      visual_style: string;
      brand_values: string[];
    }>("/gemini/brand-dna", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ website_url: input.websiteUrl }),
    });

    return {
      businessName: data.business_name,
      tone: data.tone,
      audience: data.audience,
      sourceSummary: data.source_summary,
      colors: data.colors,
      fonts: data.fonts || [],
      logoUrl: data.logo_url || "",
      visualStyle: data.visual_style || "Clean and professional",
      brandValues: data.brand_values || [],
    };
  },

  async generatePoster(input: {
    clientDemand: string;
    brandContext: string;
    campaignGoal: string;
    callToAction: string;
    websiteUrl?: string;
    aspectRatio?: string;
    referenceImageDataUrl?: string;
  }): Promise<{ prompt: string; imageDataUrl: string; mimeType: string }> {
    const data = await requestJson<{
      prompt: string;
      image_data_url: string;
      mime_type: string;
    }>("/gemini/poster", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        client_demand: input.clientDemand,
        brand_context: input.brandContext,
        campaign_goal: input.campaignGoal,
        call_to_action: input.callToAction,
        website_url: input.websiteUrl ?? "",
        aspect_ratio: input.aspectRatio ?? "4:5",
        reference_image_data_url: input.referenceImageDataUrl ?? "",
      }),
    });

    return {
      prompt: data.prompt,
      imageDataUrl: data.image_data_url,
      mimeType: data.mime_type,
    };
  },

  async generatePosterSuggestions(input: {
    clientDemand: string;
    brandContext: string;
    campaignGoal: string;
    callToAction: string;
    websiteUrl?: string;
    aspectRatio?: string;
    referenceImageDataUrl?: string;
  }): Promise<{
    suggestions: Array<{
      title: string;
      description: string;
      prompt: string;
      imageDataUrl: string;
      mimeType: string;
    }>;
  }> {
    const data = await requestJson<{
      suggestions: Array<{
        title: string;
        description: string;
        prompt: string;
        image_data_url: string;
        mime_type: string;
      }>;
    }>("/gemini/poster-suggestions", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        client_demand: input.clientDemand,
        brand_context: input.brandContext,
        campaign_goal: input.campaignGoal,
        call_to_action: input.callToAction,
        website_url: input.websiteUrl ?? "",
        aspect_ratio: input.aspectRatio ?? "4:5",
        reference_image_data_url: input.referenceImageDataUrl ?? "",
      }),
    });

    return {
      suggestions: data.suggestions.map((suggestion) => ({
        title: suggestion.title,
        description: suggestion.description,
        prompt: suggestion.prompt,
        imageDataUrl: suggestion.image_data_url,
        mimeType: suggestion.mime_type,
      })),
    };
  },

  async ensureBusiness(input: { name: string; websiteUrl: string }): Promise<{ id: string; name: string }> {
    const data = await requestJson<{ id: string; name: string }>("/businesses/ensure", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ name: input.name, website_url: input.websiteUrl }),
    });
    return data;
  },

  async createCampaign(input: {
    businessId: string;
    name: string;
    objective: string;
    audience: string;
    channel: string;
    brief: Record<string, unknown>;
  }): Promise<SavedCampaign> {
    const data = await requestJson<CampaignResponse>("/campaigns", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        business_id: input.businessId,
        name: input.name,
        objective: input.objective,
        audience: input.audience,
        channel: input.channel,
        brief: input.brief,
      }),
    });
    return mapCampaign(data);
  },

  async listCampaigns(businessId?: string): Promise<SavedCampaign[]> {
    const query = businessId ? `?business_id=${encodeURIComponent(businessId)}` : "";
    const data = await requestJson<CampaignResponse[]>(`/campaigns${query}`);
    return data.map(mapCampaign);
  },

  async deleteCampaign(campaignId: string): Promise<void> {
    await requestVoid(`/campaigns/${campaignId}`, { method: "DELETE" });
  },

  async saveCampaignAsset(
    campaignId: string,
    input: {
      assetType: string;
      title: string;
      description: string;
      prompt: string;
      mimeType: string;
      imageDataUrl: string;
    }
  ): Promise<SavedCampaignAsset> {
    const data = await requestJson<CampaignAssetResponse>(`/campaigns/${campaignId}/assets`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        asset_type: input.assetType,
        title: input.title,
        description: input.description,
        prompt: input.prompt,
        mime_type: input.mimeType,
        image_data_url: input.imageDataUrl,
      }),
    });
    return mapCampaignAsset(data);
  },

  async updateCampaignAsset(
    campaignId: string,
    assetId: string,
    input: {
      assetType: string;
      title: string;
      description: string;
      prompt: string;
      mimeType: string;
      imageDataUrl: string;
      changeNote: string;
    }
  ): Promise<SavedCampaignAsset> {
    const data = await requestJson<CampaignAssetResponse>(`/campaigns/${campaignId}/assets/${assetId}`, {
      method: "PUT",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        asset_type: input.assetType,
        title: input.title,
        description: input.description,
        prompt: input.prompt,
        mime_type: input.mimeType,
        image_data_url: input.imageDataUrl,
        change_note: input.changeNote,
      }),
    });
    return mapCampaignAsset(data);
  },

  async undoCampaignAsset(campaignId: string, assetId: string): Promise<SavedCampaignAsset> {
    const data = await requestJson<CampaignAssetResponse>(
      `/campaigns/${campaignId}/assets/${assetId}/undo`,
      { method: "POST" }
    );
    return mapCampaignAsset(data);
  },

  async transitionCampaign(
    campaignId: string,
    status: CampaignStatus,
    changeNote: string
  ): Promise<SavedCampaign> {
    const data = await requestJson<CampaignResponse>(`/campaigns/${campaignId}/status`, {
      method: "PATCH",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ status, change_note: changeNote }),
    });
    return mapCampaign(data);
  },

  async listCampaignVersions(campaignId: string): Promise<CampaignVersion[]> {
    const data = await requestJson<Array<{
      id: string;
      asset_id: string | null;
      version_number: number;
      snapshot: Record<string, unknown>;
      change_note: string;
      created_at: string;
    }>>(`/campaigns/${campaignId}/versions`);
    return data.map((version) => ({
      id: version.id,
      assetId: version.asset_id,
      versionNumber: version.version_number,
      snapshot: version.snapshot,
      changeNote: version.change_note,
      createdAt: version.created_at,
    }));
  },

  async downloadCampaignExport(campaignId: string, campaignName: string): Promise<void> {
    const content = await requestText(`/campaigns/${campaignId}/export`);
    const url = URL.createObjectURL(new Blob([content], { type: "text/markdown" }));
    const link = document.createElement("a");
    link.href = url;
    link.download = `${campaignName.toLowerCase().replace(/[^a-z0-9]+/g, "-") || "campaign"}.md`;
    link.click();
    URL.revokeObjectURL(url);
  },
};
