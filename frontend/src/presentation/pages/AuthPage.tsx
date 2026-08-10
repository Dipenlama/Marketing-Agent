import type { FormEvent } from "react";
import { useEffect, useState } from "react";

import type { AuthUser } from "../../domain/auth";
import { marketingAgentApi } from "../../infrastructure/api/marketingAgentApi";

interface AuthPageProps {
  mode: "login" | "signup";
  onAuthenticated: (token: string, user: AuthUser) => void;
  onChangeMode: (mode: "login" | "signup") => void;
}

export function AuthPage({ mode, onAuthenticated, onChangeMode }: AuthPageProps) {
  const [displayName, setDisplayName] = useState("");
  const [organization, setOrganization] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [showPassword, setShowPassword] = useState(false);
  const [error, setError] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const isSignup = mode === "signup";

  useEffect(() => {
    window.scrollTo({ top: 0, left: 0, behavior: "auto" });
  }, [mode]);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError("");
    setSubmitting(true);
    try {
      const result = isSignup
        ? await marketingAgentApi.signup({ displayName, organization, email, password })
        : await marketingAgentApi.login({ email, password });
      onAuthenticated(result.token, result.user);
    } catch (requestError) {
      setError(requestError instanceof Error ? requestError.message : "Could not sign in.");
    } finally {
      setSubmitting(false);
    }
  }

  function switchMode() {
    setError("");
    setPassword("");
    onChangeMode(isSignup ? "login" : "signup");
  }

  return (
    <main className="auth-screen">
      <section className="auth-introduction" aria-labelledby="auth-product-title">
        <a className="auth-brand" href="/login" aria-label="IMA home">
          <span aria-hidden="true">AI</span>
          <strong>IMA</strong>
        </a>
        <div>
          <span className="auth-kicker">Intelligent marketing workspace</span>
          <h1 id="auth-product-title">Build campaigns that still feel like your brand.</h1>
          <p>Bring your website, identity, and campaign goals into one focused AI workspace.</p>
        </div>
        <ol className="auth-benefits" aria-label="Product workflow">
          <li><span>01</span><div><strong>Understand</strong><small>Extract and review Business DNA.</small></div></li>
          <li><span>02</span><div><strong>Create</strong><small>Generate brand-aware campaign packages.</small></div></li>
          <li><span>03</span><div><strong>Improve</strong><small>Customize, approve, and retain versions.</small></div></li>
        </ol>
      </section>

      <section className="auth-form-panel" aria-labelledby="auth-title">
        <div className="auth-form-heading">
          <span>{isSignup ? "Create your workspace" : "Welcome back"}</span>
          <h2 id="auth-title">{isSignup ? "Start with your account" : "Sign in to IMA"}</h2>
          <p>{isSignup ? "Your first brand workspace is created after signup." : "Continue building and reviewing your campaigns."}</p>
        </div>

        <form className="auth-form" onSubmit={submit}>
          {isSignup && (
            <div className="auth-form-row">
              <label>
                Full name
                <input value={displayName} onChange={(event) => setDisplayName(event.target.value)} autoComplete="name" placeholder="Your name" required minLength={2} />
              </label>
              <label>
                Organization <small>Optional</small>
                <input value={organization} onChange={(event) => setOrganization(event.target.value)} autoComplete="organization" placeholder="Company or team" />
              </label>
            </div>
          )}
          <label>
            Email address
            <input value={email} onChange={(event) => setEmail(event.target.value)} type="email" autoComplete="email" placeholder="name@example.com" required />
          </label>
          <label>
            Password
            <div className="auth-password-field">
              <input value={password} onChange={(event) => setPassword(event.target.value)} type={showPassword ? "text" : "password"} autoComplete={isSignup ? "new-password" : "current-password"} placeholder={isSignup ? "8+ characters, letter and number" : "Enter your password"} required minLength={isSignup ? 8 : 1} />
              <button type="button" onClick={() => setShowPassword((visible) => !visible)} aria-label={showPassword ? "Hide password" : "Show password"}>{showPassword ? "Hide" : "Show"}</button>
            </div>
          </label>

          {error && <div className="auth-error" role="alert">{cleanApiError(error)}</div>}
          <button className="auth-submit" type="submit" disabled={submitting}>
            {submitting ? "Please wait..." : isSignup ? "Create account" : "Sign in"}
          </button>
        </form>

        <p className="auth-switch">
          {isSignup ? "Already have an account?" : "New to IMA?"}
          <button type="button" onClick={switchMode}>{isSignup ? "Sign in" : "Create an account"}</button>
        </p>
      </section>
    </main>
  );
}

function cleanApiError(message: string) {
  const detail = message.match(/Backend request failed \(\d+\):\s*(.+)$/)?.[1];
  return detail || message.replace(/^Backend API is not reachable\. Tried\s*/, "");
}
