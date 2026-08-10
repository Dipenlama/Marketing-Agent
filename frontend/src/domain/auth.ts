export interface AuthUser {
  id: string;
  email: string;
  displayName: string;
  organization: string;
  jobTitle: string;
  bio: string;
  avatarColor: string;
  createdAt: string;
  updatedAt: string;
}

export const AUTH_TOKEN_KEY = "ima.authToken";
export const AUTH_USER_KEY = "ima.authUser";

export function storeAuth(token: string, user: AuthUser) {
  window.localStorage.setItem(AUTH_TOKEN_KEY, token);
  window.localStorage.setItem(AUTH_USER_KEY, JSON.stringify(user));
}

export function storeAuthUser(user: AuthUser) {
  window.localStorage.setItem(AUTH_USER_KEY, JSON.stringify(user));
}

export function loadAuthUser(): AuthUser | null {
  try {
    const value = window.localStorage.getItem(AUTH_USER_KEY);
    return value ? JSON.parse(value) as AuthUser : null;
  } catch {
    return null;
  }
}

export function clearAuth() {
  window.localStorage.removeItem(AUTH_TOKEN_KEY);
  window.localStorage.removeItem(AUTH_USER_KEY);
}

export function userInitials(user: Pick<AuthUser, "displayName"> | null) {
  if (!user) return "?";
  return user.displayName
    .trim()
    .split(/\s+/)
    .slice(0, 2)
    .map((part) => part[0]?.toUpperCase() || "")
    .join("") || "?";
}
