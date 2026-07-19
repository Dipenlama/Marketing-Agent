import type { GenerateContentInput } from "../../application/generateContent";
import type { IngestDocumentInput } from "../../application/ingestDocument";
import type { GeneratedContent } from "../../domain/content";
import type { DomainDocument } from "../../domain/domainDocument";

const configuredApiBaseUrl = import.meta.env.VITE_API_BASE_URL as string | undefined;
const API_BASE_URLS = [
  configuredApiBaseUrl,
  "http://127.0.0.1:8001/api",
  "http://localhost:8001/api",
  "http://127.0.0.1:8000/api",
  "http://localhost:8000/api",
].filter(Boolean) as string[];

const API_ROOT_URLS = API_BASE_URLS.map((baseUrl) => baseUrl.replace(/\/api$/, ""));

async function requestJson<T>(path: string, init?: RequestInit): Promise<T> {
  const errors: string[] = [];

  for (const baseUrl of API_BASE_URLS) {
    try {
      const response = await fetch(`${baseUrl}${path}`, init);

      if (!response.ok) {
        errors.push(`${baseUrl}: ${response.status}`);
        continue;
      }

      return (await response.json()) as T;
    } catch (error) {
      errors.push(`${baseUrl}: ${error instanceof Error ? error.message : "request failed"}`);
    }
  }

  throw new Error(`Backend API is not reachable. Tried ${errors.join("; ")}.`);
}

export const marketingAgentApi = {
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

  async generateBrandDna(input: {
    websiteUrl: string;
  }): Promise<{
    businessName: string;
    tone: string;
    audience: string;
    sourceSummary: string;
    colors: string[];
  }> {
    const data = await requestJson<{
      business_name: string;
      tone: string;
      audience: string;
      source_summary: string;
      colors: string[];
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
    };
  },

  async generatePoster(input: {
    clientDemand: string;
    brandContext: string;
    campaignGoal: string;
    callToAction: string;
    websiteUrl?: string;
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
};
