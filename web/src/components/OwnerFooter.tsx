// The line at the foot of every page, naming Theo's owner. Public pages, which the server builds,
// have the same line (OWNER_LINE in src/theo/public.py): change both together.
export const OWNER_LINE = "Theo © 2026 Dryfe Sands, LLC";

export function OwnerFooter() {
  return <footer className="owner-foot">{OWNER_LINE}</footer>;
}
