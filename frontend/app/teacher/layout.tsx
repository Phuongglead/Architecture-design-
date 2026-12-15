"use client";

import { type ReactNode } from "react";
import { Guard } from "@/components/Guard";
import { AppShell } from "@/components/AppShell";

export default function TeacherLayout({ children }: { children: ReactNode }) {
  return (
    <Guard role="teacher">
      <AppShell>{children}</AppShell>
    </Guard>
  );
}
