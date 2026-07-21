export type WorkspaceRoute =
  | "/overview"
  | "/business-dna"
  | "/catalog"
  | "/assets"
  | "/campaigns"
  | "/photoshoot"
  | "/brand-book"
  | "/websites";

interface WorkspaceSidebarProps {
  activeRoute: WorkspaceRoute;
  onNavigate: (route: WorkspaceRoute) => void;
}

const navigationItems: Array<{
  route: WorkspaceRoute;
  label: string;
  mark: string;
  isNew?: boolean;
}> = [
  { route: "/business-dna", label: "Business DNA", mark: "DNA" },
  { route: "/overview", label: "Overview", mark: "O" },
  { route: "/catalog", label: "Catalog", mark: "C" },
  { route: "/assets", label: "Assets", mark: "A" },
  { route: "/campaigns", label: "Campaigns", mark: "+" },
  { route: "/photoshoot", label: "Photoshoot", mark: "P" },
  { route: "/brand-book", label: "Brand Book", mark: "B", isNew: true },
  { route: "/websites", label: "Websites", mark: "W", isNew: true },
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
            {item.isNew && <i>New</i>}
          </a>
        ))}
      </nav>
    </aside>
  );
}
