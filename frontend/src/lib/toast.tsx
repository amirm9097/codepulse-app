"use client";

import { createContext, useCallback, useContext, useState, type ReactNode } from "react";
import { CheckCircle2, Info, X, XCircle } from "lucide-react";
import { useI18n } from "@/lib/i18n";

type ToastKind = "success" | "error" | "info";
type ToastItem = { id: number; kind: ToastKind; message: string };

type ToastContextValue = {
  toast: (message: string, kind?: ToastKind) => void;
};

const ToastContext = createContext<ToastContextValue | null>(null);

let counter = 0;

export function ToastProvider({ children }: { children: ReactNode }) {
  const { t } = useI18n();
  const [items, setItems] = useState<ToastItem[]>([]);

  const remove = useCallback((id: number) => {
    setItems((current) => current.filter((item) => item.id !== id));
  }, []);

  const toast = useCallback((message: string, kind: ToastKind = "success") => {
    const id = ++counter;
    setItems((current) => [...current.slice(-3), { id, kind, message }]);
    window.setTimeout(() => remove(id), 4200);
  }, [remove]);

  return (
    <ToastContext.Provider value={{ toast }}>
      {children}
      <div className="pointer-events-none fixed bottom-5 z-[80] flex w-full flex-col items-center gap-2 px-4 sm:items-end sm:pe-6">
        {items.map((item) => (
          <div
            key={item.id}
            role="status"
            className="menu pointer-events-auto flex w-full max-w-sm items-start gap-2.5 px-3.5 py-3 text-sm"
            style={{ borderColor: item.kind === "error" ? "rgba(241,108,114,.4)" : undefined }}
          >
            {item.kind === "success" && <CheckCircle2 size={17} className="mt-0.5 shrink-0" style={{ color: "var(--success)" }} />}
            {item.kind === "error" && <XCircle size={17} className="mt-0.5 shrink-0" style={{ color: "var(--error)" }} />}
            {item.kind === "info" && <Info size={17} className="mt-0.5 shrink-0" style={{ color: "var(--accent)" }} />}
            <p className="flex-1 leading-5">{item.message}</p>
            <button className="muted hover:text-[var(--text)]" onClick={() => remove(item.id)} aria-label={t("common.close")}>
              <X size={15} />
            </button>
          </div>
        ))}
      </div>
    </ToastContext.Provider>
  );
}

export function useToast(): ToastContextValue {
  const context = useContext(ToastContext);
  if (!context) throw new Error("useToast must be used inside ToastProvider");
  return context;
}
