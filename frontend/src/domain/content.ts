export type OutputChannel = "social_caption" | "marketing_email" | "landing_page";

export interface Citation {
  citation: string;
  text: string;
  score: number;
}

export interface ValidationFinding {
  rule: string;
  message: string;
  severity: "info" | "warning" | "error";
}

export interface GeneratedContent {
  title: string;
  body: string;
  citations: Citation[];
  validation?: {
    passed: boolean;
    findings: ValidationFinding[];
    summary: string;
  };
  auditLogId?: string;
}

