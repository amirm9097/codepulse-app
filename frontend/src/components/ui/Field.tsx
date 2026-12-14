import type { ReactNode } from "react";

export function Field({
  label,
  error,
  hint,
  children,
  htmlFor,
  className = "",
}: {
  label: string;
  error?: string;
  hint?: string;
  children: ReactNode;
  htmlFor?: string;
  className?: string;
}) {
  return (
    <div className={className}>
      <label className="label" htmlFor={htmlFor}>{label}</label>
      {children}
      {hint && !error && <p className="muted mt-1.5 text-[0.7rem] leading-4">{hint}</p>}
      {error && <p className="field-error">{error}</p>}
    </div>
  );
}
