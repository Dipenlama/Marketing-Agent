import type { FormEvent } from "react";
import { useState } from "react";

interface LandingPageProps {
  onOpenDashboard: (websiteUrl?: string) => void;
}

export function LandingPage({ onOpenDashboard }: LandingPageProps) {
  const [websiteUrl, setWebsiteUrl] = useState("https://softwarica.edu.np/");

  function handleStart(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    onOpenDashboard(websiteUrl.trim() || "https://softwarica.edu.np/");
  }

  return (
    <main className="onboarding-screen">
      <section className="onboarding-hero" aria-labelledby="onboarding-title">
        <div className="onboarding-logo" aria-hidden="true">
          <span />
        </div>
        <h1 id="onboarding-title">Welcome to IMA</h1>
        <p>Generate on-brand marketing content with AI, citations, and campaign-ready assets.</p>
      </section>

      <section className="onboarding-cards" aria-label="How the marketing agent works">
        {onboardingSteps.map((step) => (
          <article className="onboarding-card" key={step.number}>
            <span className="onboarding-number">{step.number}</span>
            <h2>{step.title}</h2>
            <p>{step.description}</p>
            <div className={`onboarding-preview ${step.previewClass}`} aria-hidden="true">
              {step.preview}
            </div>
          </article>
        ))}
      </section>

      <form className="onboarding-start" onSubmit={handleStart}>
        <input
          value={websiteUrl}
          onChange={(event) => setWebsiteUrl(event.target.value)}
          aria-label="Business website URL"
          placeholder="Enter business website"
        />
        <button type="submit">Create campaigns</button>
      </form>
    </main>
  );
}

const onboardingSteps = [
  {
    number: "1",
    title: "Build your Business DNA",
    description:
      "Enter your website and the agent creates a brand profile with tone, audience, colors, and trusted campaign context.",
    previewClass: "dna-preview",
    preview: (
      <>
        <div className="mini-brand-panel">
          <strong>Brand DNA</strong>
          <span>Voice</span>
          <span>Audience</span>
          <span>Colors</span>
        </div>
        <div className="mini-phone">
          <span />
          <span />
          <span />
        </div>
      </>
    ),
  },
  {
    number: "2",
    title: "Get campaign ideas and assets",
    description:
      "Choose campaign angles, generate captions, email copy, landing text, and editable social media poster suggestions.",
    previewClass: "campaign-preview",
    preview: (
      <div className="mini-campaign-board">
        <div>Post</div>
        <div>Email</div>
        <div>Poster</div>
        <div>Landing</div>
      </div>
    ),
  },
  {
    number: "3",
    title: "Create social poster suggestions",
    description:
      "Generate multiple square social posters based on Business DNA, client demand, and images found from the provided website.",
    previewClass: "poster-preview-art",
    preview: (
      <>
        <div className="mini-poster-main">
          <span>AI Poster</span>
          <strong>Launch your campaign</strong>
        </div>
        <div className="mini-poster-stack">
          <span />
          <span />
          <span />
          <span />
        </div>
      </>
    ),
  },
];
