export type CampaignStatus =
  | "draft"
  | "needs_review"
  | "approved"
  | "scheduled"
  | "published"
  | "archived";

export interface SavedCampaignAsset {
  id: string;
  campaignId: string;
  assetType: string;
  title: string;
  description: string;
  prompt: string;
  mimeType: string;
  contentUrl: string;
  createdAt: string;
  updatedAt: string;
}

export interface SavedCampaign {
  id: string;
  businessId: string;
  name: string;
  objective: string;
  audience: string;
  channel: string;
  status: CampaignStatus;
  brief: Record<string, unknown>;
  createdAt: string;
  updatedAt: string;
  assets: SavedCampaignAsset[];
}

export interface CampaignVersion {
  id: string;
  assetId: string | null;
  versionNumber: number;
  snapshot: Record<string, unknown>;
  changeNote: string;
  createdAt: string;
}

function pendingPromptKey(websiteUrl: string) {
  return `ima.pendingCampaignPrompt.${websiteUrl.trim().toLowerCase()}`;
}

export function savePendingCampaignPrompt(websiteUrl: string, prompt: string) {
  window.localStorage.setItem(pendingPromptKey(websiteUrl), prompt);
}

export function takePendingCampaignPrompt(websiteUrl: string): string {
  const key = pendingPromptKey(websiteUrl);
  const value = window.localStorage.getItem(key) || "";
  if (value) window.localStorage.removeItem(key);
  return value;
}
