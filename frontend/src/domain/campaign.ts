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
