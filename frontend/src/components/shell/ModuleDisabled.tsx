"use client";

import Link from "next/link";
import { PowerOff } from "lucide-react";
import { useI18n } from "@/lib/i18n";
import { useModules } from "@/lib/modules";

export function ModuleDisabled({ moduleKey }: { moduleKey: string }) {
  const { t } = useI18n();
  const { getModule, defaultRoute } = useModules();
  const section = getModule(moduleKey);
  const message = section?.disabled_message?.trim() || t("modules.disabledBody");

  return (
    <div className="page-container">
      <div className="card mx-auto max-w-lg p-8 text-center">
        <span
          className="mx-auto grid h-12 w-12 place-items-center rounded-2xl"
          style={{ background: "var(--green-soft)", color: "var(--accent)" }}
        >
          <PowerOff size={22} />
        </span>
        {section?.name && <p className="eyebrow mt-4">{section.name}</p>}
        <h1 className="page-title mt-2">{t("modules.disabledTitle")}</h1>
        <p className="text2 mx-auto mt-3 max-w-md text-sm leading-6">{message}</p>
        <Link href={defaultRoute} className="btn btn-primary mt-6">
          {t("modules.goHome")}
        </Link>
      </div>
    </div>
  );
}
