import { useState } from "react";
import type { BrandDna } from "../../domain/brandDna";
import type { WorkspaceRoute } from "./WorkspaceSidebar";

interface BrandBookWorkspaceProps {
  dna: BrandDna | null;
  websiteUrl: string;
  onNavigate: (route: WorkspaceRoute) => void;
}

export function BrandBookWorkspace({ dna, websiteUrl, onNavigate }: BrandBookWorkspaceProps) {
  if (!dna) {
    return (
      <section className="brandbook-empty">
        <span>Business DNA required</span>
        <h2>Review your brand before publishing its guide.</h2>
        <p>The Brand Book uses the approved logo, colors, typography, voice, audience, and values.</p>
        <button type="button" onClick={() => onNavigate("/business-dna")}>Build Business DNA</button>
      </section>
    );
  }

  const markdown = brandBookMarkdown(dna, websiteUrl);
  const palette = dna.colors.length ? dna.colors : ["#154c43", "#56cbb3", "#f4f1e9", "#17201e"];
  const values = dna.brandValues.length ? dna.brandValues : ["Clarity", "Consistency", "Trust"];
  const sections = [
    ["overview", "Overview"],
    ["colors", "Color system"],
    ["type", "Typography"],
    ["language", "Brand language"],
    ["rules", "Values & rules"],
  ] as const;
  return (
    <div className="brandbook-workspace">
      <div className="brandbook-toolbar">
        <div><span>Approved source</span><strong>Business DNA</strong><small>Last synced from your reviewed brand profile.</small></div>
        <div>
          <button type="button" onClick={() => onNavigate("/business-dna")}>Edit DNA</button>
          <button type="button" onClick={() => window.print()}>Print / PDF</button>
          <button type="button" onClick={() => downloadText(`${slugify(dna.businessName)}-brand-book.md`, markdown, "text/markdown")}>Download guide</button>
        </div>
      </div>

      <nav className="brandbook-nav" aria-label="Brand Book sections">
        <span>On this page</span>
        {sections.map(([id, label]) => <a key={id} href={`#brandbook-${id}`}>{label}</a>)}
      </nav>

      <section className="brandbook-cover" id="brandbook-overview">
        <div className="brandbook-logo-stage">
          {dna.logoUrl ? <img src={dna.logoUrl} alt={`${dna.businessName} logo`} /> : <strong>{initials(dna.businessName)}</strong>}
        </div>
        <div>
          <span>Brand Book / {new Date().getFullYear()}</span>
          <h2>{dna.businessName}</h2>
          <p>{dna.sourceSummary || "A practical reference for creating consistent, recognizable brand experiences."}</p>
          {websiteUrl && <a href={websiteUrl} target="_blank" rel="noreferrer">{websiteUrl}</a>}
        </div>
      </section>

      <section className="brandbook-section" id="brandbook-colors" aria-labelledby="brand-colors-title">
        <header><span>01</span><div><h2 id="brand-colors-title">Color system</h2><p>Use these extracted colors consistently across campaign and website surfaces.</p></div></header>
        <div className="brandbook-palette">
          {palette.map((color, index) => <ColorToken key={`${color}-${index}`} color={color} label={index === 0 ? "Primary" : index === 1 ? "Secondary" : `Support ${index - 1}`} />)}
        </div>
      </section>

      <section className="brandbook-section" id="brandbook-type" aria-labelledby="brand-type-title">
        <header><span>02</span><div><h2 id="brand-type-title">Typography</h2><p>Keep hierarchy restrained and use the detected website families first.</p></div></header>
        <div className="brandbook-type-grid">
          {(dna.fonts.length ? dna.fonts : ["Arial"]).map((font, index) => (
            <article key={font} style={{ fontFamily: `'${font}', Arial, sans-serif` }}>
              <span>{index === 0 ? "Primary typeface" : "Supporting typeface"}</span>
              <strong>Aa</strong><h3>{font}</h3><p>Clear ideas, expressed consistently.</p>
            </article>
          ))}
        </div>
      </section>

      <section className="brandbook-section brandbook-language" id="brandbook-language" aria-labelledby="brand-language-title">
        <header><span>03</span><div><h2 id="brand-language-title">Brand language</h2><p>The messaging foundation for campaigns and landing pages.</p></div></header>
        <div>
          <article><span>Tone of voice</span><h3>{dna.tone}</h3><p>Write with clarity and maintain this character across every channel.</p></article>
          <article><span>Primary audience</span><h3>{dna.audience}</h3><p>Lead with needs, context, and a useful next step for this audience.</p></article>
          <article><span>Visual direction</span><h3>{dna.visualStyle}</h3><p>Use one focal idea, intentional spacing, and recognizable brand signals.</p></article>
        </div>
      </section>

      <section className="brandbook-section brandbook-values" id="brandbook-rules" aria-labelledby="brand-values-title">
        <header><span>04</span><div><h2 id="brand-values-title">Values and rules</h2><p>Simple guardrails for consistent creative decisions.</p></div></header>
        <div className="brandbook-value-list">{values.map((value) => <span key={value}>{value}</span>)}</div>
        <ul>
          <li>Use the original logo without redrawing, stretching, or recoloring it.</li>
          <li>Prioritize the approved palette; introduce new colors only for accessibility.</li>
          <li>Keep claims grounded in reviewed website evidence and supplied materials.</li>
          <li>Use real website photography before introducing generated imagery.</li>
        </ul>
      </section>
    </div>
  );
}

function ColorToken({ color, label }: { color: string; label: string }) {
  const [copied, setCopied] = useState(false);
  const copy = async () => {
    try {
      await navigator.clipboard.writeText(color.toUpperCase());
      setCopied(true);
      window.setTimeout(() => setCopied(false), 1400);
    } catch {
      setCopied(false);
    }
  };
  return (
    <article className="brandbook-color-token" style={{ background: color, color: readableColor(color) }}>
      <span>{label}</span>
      <button type="button" onClick={() => void copy()} aria-label={`Copy ${color} color token`}>
        <strong>{color.toUpperCase()}</strong><small>{copied ? "Copied" : "Copy hex"}</small>
      </button>
    </article>
  );
}

function brandBookMarkdown(dna: BrandDna, websiteUrl: string) {
  return `# ${dna.businessName} Brand Book\n\nSource: ${websiteUrl}\n\n## Brand overview\n${dna.sourceSummary}\n\n## Colors\n${dna.colors.map((color, index) => `- ${index === 0 ? "Primary" : "Support"}: ${color}`).join("\n")}\n\n## Typography\n${dna.fonts.map((font) => `- ${font}`).join("\n")}\n\n## Tone of voice\n${dna.tone}\n\n## Audience\n${dna.audience}\n\n## Visual direction\n${dna.visualStyle}\n\n## Brand values\n${dna.brandValues.map((value) => `- ${value}`).join("\n")}\n\n## Usage rules\n- Preserve the original logo.\n- Prioritize the approved palette.\n- Keep claims grounded in reviewed evidence.\n- Use real brand photography first.\n`;
}

export function downloadText(filename: string, content: string, type: string) {
  const url = URL.createObjectURL(new Blob([content], { type }));
  const link = document.createElement("a");
  link.href = url;
  link.download = filename;
  document.body.appendChild(link);
  link.click();
  link.remove();
  URL.revokeObjectURL(url);
}

function readableColor(hex: string) {
  const value = hex.replace("#", "");
  if (!/^[0-9a-f]{6}$/i.test(value)) return "#ffffff";
  const [r, g, b] = [0, 2, 4].map((index) => Number.parseInt(value.slice(index, index + 2), 16));
  return (r * 299 + g * 587 + b * 114) / 1000 > 150 ? "#111513" : "#ffffff";
}

function slugify(value: string) { return value.toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/^-|-$/g, "") || "brand"; }
function initials(value: string) { return value.split(/\s+/).slice(0, 2).map((word) => word[0] || "").join("").toUpperCase(); }
