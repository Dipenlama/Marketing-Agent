import type { FormEvent } from "react";
import { useState } from "react";

import heroImage from "../../assets/marketing-agent-hero.png";

interface LandingPageProps {
  onOpenDashboard: (websiteUrl?: string) => void;
}

export function LandingPage({ onOpenDashboard }: LandingPageProps) {
  const [websiteUrl, setWebsiteUrl] = useState("https://demo-retail.example");

  function handleStart(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    onOpenDashboard(websiteUrl);
  }

  return (
    <main className="landing-shell">
      <nav className="topbar landing-topbar" aria-label="Primary navigation">
        <a className="brand" href="#top" aria-label="Intelligent Marketing Agent home">
          <span className="brand-mark">IMA</span>
          <span>Marketing Agent</span>
        </a>
        <div className="topbar-actions">
          <a href="#problem">Why it matters</a>
          <a href="#platform">Platform</a>
          <a href="#proof">Proof</a>
          <button className="ghost-button nav-button" type="button" onClick={() => onOpenDashboard()}>
            Open app
          </button>
        </div>
      </nav>

      <section id="top" className="simple-hero">
        <div className="hero-grid">
          <div className="hero-copy-block">
            <p className="eyebrow">AI marketing agent</p>
            <h1>
              Better drafts.
              <span>Less checking.</span>
            </h1>
            <p className="hero-copy">
              IMA creates marketing copy from your approved brand documents, product facts,
              FAQs, and policies, then returns citations and validation notes for review.
            </p>
            <form className="website-start-form" onSubmit={handleStart}>
              <input
                value={websiteUrl}
                onChange={(event) => setWebsiteUrl(event.target.value)}
                aria-label="Business website URL"
                placeholder="Paste your business website"
              />
              <button className="primary-button" type="submit">
                Build brand DNA
              </button>
            </form>
            <a className="inline-link" href="#platform">
              See how the workflow creates grounded campaigns
            </a>
          </div>
          <div className="hero-product-shot" aria-label="Marketing agent product preview">
            <img src={heroImage} alt="" />
            <div className="floating-report">
              <span>Validation</span>
              <strong>Claims checked</strong>
              <small>3 citations found</small>
            </div>
          </div>
        </div>
        <div className="supported-strip" aria-label="Supported content types">
          <span>Social captions</span>
          <span>Marketing emails</span>
          <span>Landing copy</span>
          <span>Audit summaries</span>
        </div>
      </section>

      <section id="problem" className="story-section">
        <div className="story-kicker">Today in content teams</div>
        <div className="story-layout">
          <h2>AI writes fast. Review still slows everything down.</h2>
          <div>
            <p>
              Generic AI can sound confident while inventing prices, benefits, or claims.
              Your reviewers still need to check every line against brand rules and source material.
            </p>
            <p>
              This project keeps the speed, but adds the missing layer: domain retrieval,
              evidence, validation, and a clear audit trail.
            </p>
          </div>
        </div>
      </section>

      <section id="platform" className="platform-section">
        <div className="section-heading">
          <p className="eyebrow">Built for proposal workflow</p>
          <h2>From website to campaign assets in three guided steps</h2>
        </div>
        <div className="platform-grid">
          <article className="platform-panel large-panel">
            <span className="panel-number">01</span>
            <h3>Build your Brand DNA</h3>
            <p>
              Start with a website or trusted documents. The app captures tone, offer,
              audience, colors, and source evidence for grounded campaign creation.
            </p>
          </article>
          <article className="platform-panel">
            <span className="panel-number">02</span>
            <h3>Choose campaign ideas</h3>
            <p>Pick suggested angles or write your own prompt based on your marketing goal.</p>
          </article>
          <article className="platform-panel">
            <span className="panel-number">03</span>
            <h3>Create editable assets</h3>
            <p>Generate social captions, emails, and landing copy that you can edit and export.</p>
          </article>
          <article className="platform-panel wide-feature">
            <span className="panel-number">04</span>
            <h3>Keep the reviewer in control</h3>
            <p>
              Every draft includes the copy, supporting passages, validation summary, and audit
              log so reviewers know what changed and why.
            </p>
          </article>
        </div>
      </section>

      <section id="proof" className="proof-section">
        <div className="proof-heading">
          <p className="eyebrow">Evaluation focus</p>
          <h2>Designed to prove better grounding, not just prettier words</h2>
        </div>
        <div className="proof-metrics">
          <Metric label="Claim support target" value="90%+" />
          <Metric label="Supported formats" value="3" />
          <Metric label="Agent steps" value="6" />
          <Metric label="Reviewer trace" value="100%" />
        </div>
      </section>

      <section className="cta-section">
        <div>
          <p className="eyebrow">Next step</p>
          <h2>Start with a website, then shape the campaign.</h2>
        </div>
        <button className="primary-button" type="button" onClick={() => onOpenDashboard(websiteUrl)}>
          Launch dashboard
        </button>
      </section>

      <footer className="site-footer">
        <strong>Intelligent Marketing Agent</strong>
        <span>Grounded generation for safer marketing drafts.</span>
      </footer>
    </main>
  );
}

function Metric({ label, value }: { label: string; value: string }) {
  return (
    <article className="metric-card proof-card">
      <strong>{value}</strong>
      <span>{label}</span>
    </article>
  );
}
