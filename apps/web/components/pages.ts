import {
  Columns3,
  Compass,
  LayoutDashboard,
  Library,
  type LucideIcon,
  Network,
  NotebookPen,
  Settings,
} from "lucide-react";

/** The sections of the workspace. The guide explains each of them. */
export const PAGES: { href: string; label: string; icon: LucideIcon }[] = [
  { href: "/dashboard", label: "Dashboard", icon: LayoutDashboard },
  { href: "/library", label: "Research Library", icon: Library },
  { href: "/discover", label: "Discover Papers", icon: Compass },
  { href: "/compare", label: "Compare Papers", icon: Columns3 },
  { href: "/graph", label: "Knowledge Graph", icon: Network },
  { href: "/notes", label: "My Notes", icon: NotebookPen },
  { href: "/settings", label: "Settings", icon: Settings },
];
