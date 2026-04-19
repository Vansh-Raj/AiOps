import { NavLink, useLocation } from "react-router-dom";
import { Activity, ChevronRight } from "lucide-react";

const LINKS = [
  { to: "/", label: "Home" },
  { to: "/agent/analyst", label: "Data Analyst" },
  { to: "/agent/devops", label: "DevOps Assistant" },
  { to: "/agent/code", label: "Code Reviewer" },
  { to: "/analytics", label: "Admin Analytics" },
];

export default function Navbar() {
  const location = useLocation();

  const current = LINKS.find((l) =>
    l.to === "/" ? location.pathname === "/" : location.pathname.startsWith(l.to)
  );

  return (
    <header className="sticky top-0 z-50 bg-card/80 backdrop-blur border-b border-border">
      <div className="max-w-[1600px] mx-auto px-6 h-14 flex items-center justify-between">
        {/* Logo */}
        <NavLink to="/" className="flex items-center gap-2 group">
          <div className="w-7 h-7 rounded-lg bg-accent/20 border border-accent/40 flex items-center justify-center">
            <Activity size={14} className="text-accent" />
          </div>
          <span className="font-bold text-slate-200 text-sm tracking-wide">AIOps</span>
        </NavLink>

        {/* Breadcrumb */}
        {current && current.to !== "/" && (
          <div className="flex items-center gap-1.5 text-xs text-muted">
            <span>Home</span>
            <ChevronRight size={12} />
            <span className="text-slate-300">{current.label}</span>
          </div>
        )}

        {/* Nav links */}
        <nav className="hidden md:flex items-center gap-1">
          {LINKS.filter((l) => l.to !== "/").map((l) => (
            <NavLink
              key={l.to}
              to={l.to}
              className={({ isActive }) =>
                `px-3 py-1.5 rounded-lg text-xs font-medium transition-colors ${
                  isActive
                    ? "bg-accent/20 text-accent border border-accent/30"
                    : "text-muted hover:text-slate-300 hover:bg-surface"
                }`
              }
            >
              {l.label}
            </NavLink>
          ))}
        </nav>
      </div>
    </header>
  );
}
