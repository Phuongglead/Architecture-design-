"use client";

import { useEffect } from "react";
import { useRouter } from "next/navigation";
import { useAuth, homeFor } from "@/components/Auth";
import { Lumen } from "@/components/Lumen";

export default function Home() {
  const { user, loading } = useAuth();
  const router = useRouter();

  useEffect(() => {
    if (loading) return;
    router.replace(user ? homeFor(user.role) : "/login");
  }, [user, loading, router]);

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
        <span className="kicker">Lumen</span>
      </div>
    </div>
  );
}
