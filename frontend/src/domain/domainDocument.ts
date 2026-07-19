export interface DomainDocument {
  id: string;
  clientId: string;
  title: string;
  sourceType: "brand_guideline" | "product_sheet" | "faq" | "policy" | string;
  metadata: Record<string, string>;
}

