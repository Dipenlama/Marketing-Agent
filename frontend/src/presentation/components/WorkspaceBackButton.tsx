interface WorkspaceBackButtonProps {
  onClick: () => void;
  label?: string;
}

export function WorkspaceBackButton({ onClick, label = "Back" }: WorkspaceBackButtonProps) {
  return (
    <button className="workspace-back-button" type="button" onClick={onClick} aria-label={label}>
      <span aria-hidden="true">&larr;</span>{label}
    </button>
  );
}
