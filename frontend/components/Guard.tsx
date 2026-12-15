"use client";

import { useEffect, type ReactNode } from "react";
import { useRouter } from "next/navigation";
import { useAuth, homeFor } from "@/components/Auth";
import { Lumen } from "@/components/Lumen";
import type { Role } from "@/lib/types";

/** Full-screen loading splash while auth resolves. */
function Splash() {
  return (
    <div
      style={{
        height: "100vh",
        display: "grid",
        placeItems: "center",
        background: "var(--paper)",
      }}
    >
      <div className="col" style={{ alignItems: "center", gap: 16 }}>
        <Lumen size={72} state="thinking" />
        <span className="kicker">Loading</span>
      </div>
    </div>
  );
}

/**
 * Guards a route: requires a logged-in user, and optionally a specific role.
 * Redirects to /login if unauthenticated, or to the user's home if the role
 * doesn't match.
 */
export function Guard({
  role,
  children,
}: {
  role?: Role;
  children: ReactNode;
}) {
  const { user, loading } = useAuth();
  const router = useRouter();

  useEffect(() => {
    if (loading) return;
    if (!user) {
      router.replace("/login");
    } else if (role && user.role !== role) {
      router.replace(homeFor(user.role));
    }
  }, [user, loading, role, router]);

  if (loading || !user || (role && user.role !== role)) {
    return <Splash />;
  }
  return <>{children}</>;
}
