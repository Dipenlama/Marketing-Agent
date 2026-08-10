import type { FormEvent } from "react";
import { useEffect, useState } from "react";
import type { AuthUser } from "../../domain/auth";
import { userInitials } from "../../domain/auth";

interface LandingPageProps {
  onOpenDashboard: (websiteUrl?: string) => void;
  user: AuthUser;
  onOpenProfile: () => void;
}

export function LandingPage({ onOpenDashboard, user, onOpenProfile }: LandingPageProps) {
  const [websiteUrl, setWebsiteUrl] = useState("https://softwarica.edu.np/");

  useEffect(() => {
    window.scrollTo({ top: 0, left: 0, behavior: "auto" });
  }, []);

  function handleStart(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    onOpenDashboard(websiteUrl.trim() || "https://softwarica.edu.np/");
  }

  return (
    <main className="onboarding-screen">
      <button className="onboarding-user" type="button" onClick={onOpenProfile} aria-label="Open account profile">
        <span><strong>{user.displayName}</strong><small>{user.organization || user.email}</small></span>
        <i style={{ background: user.avatarColor }}>{userInitials(user)}</i>
      </button>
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
        <span className="onboarding-start-step">Step 1 of 2</span>
        <input
          value={websiteUrl}
          onChange={(event) => setWebsiteUrl(event.target.value)}
          aria-label="Business website URL"
          placeholder="Enter business website"
        />
        <button type="submit">Analyze my brand</button>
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
