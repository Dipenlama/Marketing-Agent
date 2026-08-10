export type WorkspaceRoute =
  | "/overview"
  | "/business-dna"
  | "/campaigns"
  | "/brand-book"
  | "/profile";

interface WorkspaceSidebarProps {
  activeRoute: WorkspaceRoute;
  onNavigate: (route: WorkspaceRoute) => void;
}

const navigationItems: Array<{
  route: WorkspaceRoute;
  label: string;
  mark: string;
}> = [
  { route: "/business-dna", label: "Business DNA", mark: "DNA" },
  { route: "/overview", label: "Overview", mark: "O" },
  { route: "/campaigns", label: "Campaigns", mark: "+" },
  { route: "/brand-book", label: "Brand Book", mark: "B" },
];

export function WorkspaceSidebar({ activeRoute, onNavigate }: WorkspaceSidebarProps) {
  return (
    <aside className="campaign-sidebar" aria-label="Main navigation">
      <button className="campaign-brand" type="button" onClick={() => onNavigate("/overview")}>
        <span className="campaign-brand-mark">AI</span>
        <strong>IMA</strong>
        <small>MARKETING</small>
      </button>

      <nav className="campaign-navigation">
        {navigationItems.map((item) => (
          <a
            className={activeRoute === item.route ? "active" : ""}
            href={item.route}
            key={item.route}
            onClick={(event) => {
              event.preventDefault();
              onNavigate(item.route);
            }}
          >
            <span>{item.mark}</span>
            {item.label}
          </a>
        ))}
      </nav>
      <button className={`sidebar-profile-link ${activeRoute === "/profile" ? "active" : ""}`} type="button" onClick={() => onNavigate("/profile")}>
        <span aria-hidden="true">ME</span>
        <strong>Profile</strong>
      </button>
    </aside>
  );
}
