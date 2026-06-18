"use client";

import Sidebar from "@/components/Sidebar";
import "../app/globals.css";

export default function LayoutWithSidebar({ children }: { children: React.ReactNode }) {
  return (
    <div className="app-container">
      <Sidebar />
      <main className="main-content">{children}</main>
    </div>
  );
}
