"use client";

import { type ReactNode } from "react";
import { Guard } from "@/components/Guard";
import { AppShell } from "@/components/AppShell";

export default function StudentLayout({ children }: { children: ReactNode }) {
  return (
    <Guard role="student">
      <AppShell>{children}</AppShell>
    </Guard>
  );
}
