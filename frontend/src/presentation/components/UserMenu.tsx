import { loadAuthUser, userInitials } from "../../domain/auth";

interface UserMenuProps {
  onOpenProfile: () => void;
  compact?: boolean;
}

export function UserMenu({ onOpenProfile, compact = false }: UserMenuProps) {
  const user = loadAuthUser();
  return (
    <button className={`workspace-user-menu ${compact ? "compact" : ""}`} type="button" onClick={onOpenProfile} aria-label="Open account profile">
      {!compact && <span><strong>{user?.displayName || "Your profile"}</strong><small>{user?.organization || user?.email || "Account"}</small></span>}
      <i style={{ background: user?.avatarColor || "#56CBB3" }}>{userInitials(user)}</i>
    </button>
  );
}
