"use client";

import type { ReactNode } from "react";
import { Inbox } from "lucide-react";

export function EmptyState({
  title,
  body,
  action,
  icon,
}: {
  title: string;
  body?: string;
  action?: ReactNode;
  icon?: ReactNode;
}) {
  return (
    <div className="flex flex-col items-center justify-center px-6 py-12 text-center">
      <div className="grid h-12 w-12 place-items-center rounded-2xl" style={{ background: "var(--green-soft)", color: "var(--accent)" }}>
        {icon ?? <Inbox size={22} />}
      </div>
      <p className="mt-4 text-sm font-semibold">{title}</p>
      {body && <p className="muted mt-1.5 max-w-sm text-xs leading-5">{body}</p>}
      {action && <div className="mt-5">{action}</div>}
    </div>
  );
}
