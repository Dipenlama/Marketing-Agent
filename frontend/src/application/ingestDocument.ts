import type { DomainDocument } from "../domain/domainDocument";
import { marketingAgentApi } from "../infrastructure/api/marketingAgentApi";

export interface IngestDocumentInput {
  clientId: string;
  title: string;
  sourceType: string;
  text: string;
  metadata: Record<string, string>;
}

export async function ingestDocument(input: IngestDocumentInput): Promise<DomainDocument> {
  return marketingAgentApi.ingestDocument(input);
}

