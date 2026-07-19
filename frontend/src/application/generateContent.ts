import type { GeneratedContent, OutputChannel } from "../domain/content";
import { marketingAgentApi } from "../infrastructure/api/marketingAgentApi";

export interface GenerateContentInput {
  clientId: string;
  campaignGoal: string;
  channel: OutputChannel;
  audiencePersona: string;
  callToAction: string;
  maxWords: number;
  requiredKeywords: string[];
}

export async function generateContent(input: GenerateContentInput): Promise<GeneratedContent> {
  return marketingAgentApi.generateContent(input);
}

