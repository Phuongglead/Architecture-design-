"use client";

import { usePathname, useRouter } from "next/navigation";
import { type ReactNode } from "react";
import { Icon } from "@/components/Icon";
import { Lumen } from "@/components/Lumen";
import { useAuth } from "@/components/Auth";
import { NotificationBell } from "@/components/NotificationBell";

interface NavItem {
  label: string;
  icon: string;
  href: string;
}

const TEACHER_NAV: NavItem[] = [
  { label: "Courses", icon: "book", href: "/teacher" },
  { label: "Grading", icon: "check", href: "/teacher/grading" },
  { label: "Analytics", icon: "chart", href: "/teacher/analytics" },
];

const STUDENT_NAV: NavItem[] = [
  { label: "Dashboard", icon: "home", href: "/student" },
  { label: "My Courses", icon: "layers", href: "/student/courses" },
];

export function AppShell({ children }: { children: ReactNode }) {
  const { user, logout } = useAuth();
  const pathname = usePathname();
  const router = useRouter();

  const nav = user?.role === "teacher" ? TEACHER_NAV : STUDENT_NAV;
  const sectionLabel = user?.role === "teacher" ? "Teaching" : "Learning";

  const isActive = (href: string) =>
    href === pathname ||
    (href !== "/teacher" && href !== "/student" && pathname.startsWith(href));

  return (
    <div className="app">
      <aside className="sidebar">
        <div className="sb-brand">
          <Lumen size={30} state="idle" />
          <b>Lumen</b>
        </div>

        <div className="sb-section">{sectionLabel}</div>
        {nav.map((item) => (
          <button
            key={item.href}
            className={`sb-link ${isActive(item.href) ? "active" : ""}`}
            onClick={() => router.push(item.href)}
          >
            <Icon name={item.icon} size={18} />
            {item.label}
          </button>
        ))}

        <div className="sb-section">Account</div>
        <NotificationBell />
        <button
          className={`sb-link ${pathname === "/profile" ? "active" : ""}`}
          onClick={() => router.push("/profile")}
        >
          <Icon name="user" size={18} />
          Profile
        </button>

        <div className="sb-spacer" />

        <div className="sb-user">
          <span className="av">{user?.initials ?? "··"}</span>
          <div className="col" style={{ minWidth: 0 }}>
            <span className="nm">{user?.name ?? "—"}</span>
            <span className="rl">{user?.role}</span>
          </div>
          <button onClick={logout} aria-label="Log out" title="Log out">
            <Icon name="logout" size={18} />
          </button>
        </div>
      </aside>

      <main className="main">{children}</main>
    </div>
  );
}
