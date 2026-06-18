"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { ThemeToggle } from "./ThemeToggle";

export default function Sidebar() {
  const pathname = usePathname();

  const navItems = [
    {
      name: "Chat",
      href: "/",
      icon: "💬",
      description: "Generate content",
    },
    {
      name: "Analytics",
      href: "/analytics",
      icon: "📊",
      description: "Executive dashboard",
    },
    {
      name: "Campaigns",
      href: "/campaigns",
      icon: "📋",
      description: "Track campaign content",
    },
    {
      name: "Opportunities",
      href: "/opportunities",
      icon: "🎯",
      description: "Email campaigns by opportunity",
    },
    {
      name: "Marketplace",
      href: "/marketplace",
      icon: "🏪",
      description: "Azure/AWS/GCP listings",
    },
    {
      name: "Cached Briefs",
      href: "/briefs",
      icon: "📝",
      description: "Reusable research briefs",
    },
    {
      name: "Ingest",
      href: "/ingest",
      icon: "📥",
      description: "Add documents to knowledge base",
    },
  ];

  return (
    <aside className="sidebar">
      <div className="sidebar-header">
        <div style={{ display: "flex", alignItems: "center", gap: 12, marginBottom: 8 }}>
          <div
            style={{
              width: 40,
              height: 40,
              background: "linear-gradient(135deg, #5b8cff 0%, #3fbf7f 100%)",
              borderRadius: 10,
              display: "flex",
              alignItems: "center",
              justifyContent: "center",
              fontSize: 20,
              fontWeight: 900,
              color: "white",
              boxShadow: "0 2px 8px rgba(91, 140, 255, 0.3)",
            }}
          >
            H
          </div>
          <div>
            <h1 className="sidebar-title" style={{ margin: 0, fontSize: 20, letterSpacing: "-0.02em" }}>
              Hustler
            </h1>
            <p className="sidebar-subtitle" style={{ margin: 0, fontSize: 11, fontStyle: "italic" }}>
              Ship Content. Skip the Grind.
            </p>
          </div>
        </div>
      </div>

      <nav className="sidebar-nav">
        {navItems.map((item) => {
          const isActive = pathname === item.href;
          return (
            <Link
              key={item.href}
              href={item.href}
              className={`nav-item ${isActive ? "active" : ""}`}
            >
              <span className="nav-icon">{item.icon}</span>
              <div className="nav-content">
                <div className="nav-name">{item.name}</div>
                <div className="nav-description">{item.description}</div>
              </div>
            </Link>
          );
        })}
      </nav>

      <div className="sidebar-footer">
        <ThemeToggle />
        <div className="status-indicator" style={{ marginTop: 8 }}>
          <span className="status-dot"></span>
          <span className="status-text">Connected</span>
        </div>
      </div>
    </aside>
  );
}
