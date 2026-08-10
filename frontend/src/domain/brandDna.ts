export interface BrandDna {
  businessName: string;
  tone: string;
  audience: string;
  sourceSummary: string;
  colors: string[];
  fonts: string[];
  logoUrl: string;
  visualStyle: string;
  brandValues: string[];
}

function storageKey(websiteUrl: string) {
  return `ima.brandDna.${websiteUrl.trim().toLowerCase()}`;
}

function reviewStorageKey(websiteUrl: string) {
  return `ima.brandDnaReviewed.${websiteUrl.trim().toLowerCase()}`;
}

export function loadBrandDna(websiteUrl: string): BrandDna | null {
  try {
    const value = window.localStorage.getItem(storageKey(websiteUrl));
    if (!value) return null;
    const parsed = JSON.parse(value) as Partial<BrandDna>;
    if (!parsed.businessName || !parsed.tone || !parsed.audience || !parsed.fonts || !parsed.visualStyle) {
      return null;
    }
    return {
      businessName: parsed.businessName,
      tone: parsed.tone,
      audience: parsed.audience,
      sourceSummary: parsed.sourceSummary || "",
      colors: parsed.colors || [],
      fonts: parsed.fonts || [],
      logoUrl: parsed.logoUrl || "",
      visualStyle: parsed.visualStyle || "Clean and professional",
      brandValues: parsed.brandValues || [],
    };
  } catch {
    return null;
  }
}

export function saveBrandDna(websiteUrl: string, profile: BrandDna) {
  window.localStorage.setItem(storageKey(websiteUrl), JSON.stringify(profile));
}

export function isBrandDnaReviewed(websiteUrl: string) {
  return window.localStorage.getItem(reviewStorageKey(websiteUrl)) === "true";
}

export function markBrandDnaReviewed(websiteUrl: string) {
  window.localStorage.setItem(reviewStorageKey(websiteUrl), "true");
}
