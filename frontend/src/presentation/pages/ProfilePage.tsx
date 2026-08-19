import type { FormEvent } from "react";
import { useState } from "react";

import type { AuthUser } from "../../domain/auth";
import { userInitials } from "../../domain/auth";
import { marketingAgentApi } from "../../infrastructure/api/marketingAgentApi";
import { UserMenu } from "../components/UserMenu";
import { WorkspaceBackButton } from "../components/WorkspaceBackButton";
import { WorkspaceSidebar, type WorkspaceRoute } from "../components/WorkspaceSidebar";

interface ProfilePageProps {
  user: AuthUser;
  onNavigate: (route: WorkspaceRoute) => void;
  onUpdated: (user: AuthUser) => void;
  onLogout: () => void;
}

const profileColors = ["#56CBB3", "#F07A63", "#D7C96F", "#63A8D4", "#B78AD6"];

export function ProfilePage({ user, onNavigate, onUpdated, onLogout }: ProfilePageProps) {
  const [displayName, setDisplayName] = useState(user.displayName);
  const [organization, setOrganization] = useState(user.organization);
  const [jobTitle, setJobTitle] = useState(user.jobTitle);
  const [bio, setBio] = useState(user.bio);
  const [avatarColor, setAvatarColor] = useState(user.avatarColor);
  const [status, setStatus] = useState("");
  const [saving, setSaving] = useState(false);

  async function save(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setSaving(true);
    setStatus("");
    try {
      const updated = await marketingAgentApi.updateProfile({ displayName, organization, jobTitle, bio, avatarColor });
      onUpdated(updated);
      setStatus("Profile changes saved.");
    } catch (error) {
      setStatus(error instanceof Error ? error.message : "Could not save your profile.");
    } finally {
      setSaving(false);
    }
  }

  return (
    <main className="campaign-dashboard">
      <WorkspaceSidebar activeRoute="/profile" onNavigate={onNavigate} />
      <section className="campaign-workspace workspace-section-page profile-workspace">
        <header className="campaign-userbar"><UserMenu compact onOpenProfile={() => undefined} /></header>
        <header className="workspace-page-heading">
          <WorkspaceBackButton onClick={() => onNavigate("/overview")} label="Back to overview" />
          <span>Account</span>
          <h1>Profile</h1>
          <p>Manage how you appear across brand workspaces and campaign reviews.</p>
        </header>

        <div className="profile-layout">
          <aside className="profile-identity">
            <span className="profile-avatar" style={{ background: avatarColor }}>{userInitials({ displayName })}</span>
            <h2>{displayName || "Your name"}</h2>
            <p>{jobTitle || "Marketing workspace member"}</p>
            <small>{user.email}</small>
            <dl>
              <div><dt>Member since</dt><dd>{new Date(user.createdAt).toLocaleDateString(undefined, { month: "short", year: "numeric" })}</dd></div>
              <div><dt>Session</dt><dd>Protected</dd></div>
            </dl>
          </aside>

          <form className="profile-form" onSubmit={save}>
            <header><h2>Personal details</h2><p>Used for approvals, ownership, and shared campaign activity.</p></header>
            <div className="profile-form-row">
              <label>Full name<input value={displayName} onChange={(event) => setDisplayName(event.target.value)} required minLength={2} /></label>
              <label>Email address<input value={user.email} disabled /></label>
            </div>
            <div className="profile-form-row">
              <label>Organization<input value={organization} onChange={(event) => setOrganization(event.target.value)} placeholder="Company or team" /></label>
              <label>Role<input value={jobTitle} onChange={(event) => setJobTitle(event.target.value)} placeholder="Marketing manager" /></label>
            </div>
            <label>About you<textarea value={bio} onChange={(event) => setBio(event.target.value)} maxLength={600} placeholder="A short note about your campaign responsibilities" /></label>
            <fieldset className="profile-color-picker"><legend>Profile color</legend><div>{profileColors.map((color) => <button type="button" key={color} className={avatarColor === color ? "active" : ""} style={{ background: color }} onClick={() => setAvatarColor(color)} aria-label={`Use profile color ${color}`} />)}</div></fieldset>
            <footer>
              <span role="status">{status}</span>
              <button type="submit" disabled={saving}>{saving ? "Saving..." : "Save profile"}</button>
            </footer>
          </form>

          <section className="profile-security">
            <div><span>Security</span><h2>Account session</h2><p>Your login is stored as a revocable server-side session on this device.</p></div>
            <button type="button" onClick={onLogout}>Sign out</button>
          </section>
        </div>
      </section>
    </main>
  );
}
