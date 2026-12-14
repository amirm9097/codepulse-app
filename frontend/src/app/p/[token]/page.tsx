"use client";

import { useEffect, useState } from "react";
import { useParams } from "next/navigation";
import { Activity, Flame, Star, TrendingUp, Trophy } from "lucide-react";
import { api } from "@/lib/api";
import { useI18n } from "@/lib/i18n";
import { formatDate, formatNumber } from "@/lib/format";
import { initials, platformLabel } from "@/lib/utils";
import type { PublicProfile } from "@/lib/types";

export default function PublicProfilePage() {
  const params = useParams<{ token: string }>();
  const token = typeof params?.token === "string" ? params.token : "";
  const { t, language } = useI18n();
  const [data, setData] = useState<PublicProfile | null>(null);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    let alive = true;
    if (!token) {
      setError(t("public.notFoundTitle"));
      setLoading(false);
      return;
    }
    api<PublicProfile>(`/public/profile/${token}/`)
      .then((profile) => {
        if (alive) setData(profile);
      })
      .catch(() => {
        if (alive) setError(t("public.notFoundTitle"));
      })
      .finally(() => {
        if (alive) setLoading(false);
      });
    return () => {
      alive = false;
    };
  }, [token, t]);

  if (loading) {
    return (
      <div className="app-bg grid min-h-screen place-items-center">
        <p className="muted text-xs">{t("common.loading")}</p>
      </div>
    );
  }

  if (error || !data) {
    return (
      <div className="app-bg grid min-h-screen place-items-center p-6">
        <div className="card mx-auto max-w-md p-8 text-center">
          <p className="text-sm font-semibold">{t("public.notFoundTitle")}</p>
          <p className="muted mt-2 text-xs leading-5">{t("public.notFoundBody")}</p>
        </div>
      </div>
    );
  }

  const stats = data.stats;
  const cards = stats
    ? [
        { label: t("public.solved"), value: formatNumber(stats.solved, language), icon: Trophy, tone: "var(--cyan)" },
        { label: t("public.rating"), value: stats.current_rating ? formatNumber(stats.current_rating, language) : "—", hint: stats.rating_platform ? platformLabel(stats.rating_platform) : "", icon: TrendingUp, tone: "var(--accent)" },
        { label: t("public.maxRating"), value: stats.max_rating ? formatNumber(stats.max_rating, language) : "—", icon: Star, tone: "var(--violet)" },
        { label: t("public.streak"), value: formatNumber(stats.streak, language), icon: Flame, tone: "var(--amber)" },
        { label: t("public.week"), value: formatNumber(stats.solved_this_week, language), icon: Activity, tone: "var(--blue)" },
      ]
    : [];

  return (
    <div className="app-bg min-h-screen p-5 sm:p-10">
      <div className="mx-auto max-w-3xl">
        <div className="flex items-center gap-2 text-[11px] font-medium uppercase tracking-[0.06em] text-[var(--muted)]">
          <span className="grid h-6 w-6 place-items-center rounded-md" style={{ background: "var(--green-soft)", color: "var(--accent)" }}>
            <Activity size={13} />
          </span>
          {t("public.shared")}
        </div>

        <section className="card mt-4 p-6">
          <div className="flex flex-wrap items-center gap-4">
            {data.avatar_url ? (
              // eslint-disable-next-line @next/next/no-img-element
              <img src={data.avatar_url} alt="" className="h-16 w-16 rounded-2xl object-cover" />
            ) : (
              <span className="grid h-16 w-16 place-items-center rounded-2xl text-lg font-bold text-white" style={{ background: "linear-gradient(140deg, var(--accent), var(--green))" }}>
                {initials(data.display_name)}
              </span>
            )}
            <div className="min-w-0">
              <h1 className="page-title">{data.display_name}</h1>
              <p className="muted mt-1 text-[11.5px]">
                {data.country ? `${data.country} · ` : ""}
                {data.joined ? t("public.joined", { date: formatDate(data.joined, language) }) : ""}
              </p>
            </div>
          </div>
          {data.bio && <p className="text2 mt-4 text-xs leading-6">{data.bio}</p>}
        </section>

        {stats ? (
          <>
            <section className="mt-4 grid grid-cols-2 gap-3 sm:grid-cols-3">
              {cards.map((card) => (
                <article key={card.label} className="card p-4">
                  <div className="flex items-center gap-2 text-[var(--muted)]">
                    <span className="grid h-6 w-6 place-items-center rounded-md" style={{ background: `color-mix(in srgb, ${card.tone} 18%, transparent)`, color: card.tone }}>
                      <card.icon size={12} />
                    </span>
                    <p className="truncate text-[11px] font-medium">{card.label}</p>
                  </div>
                  <p className="mt-2 text-2xl font-semibold tracking-[-0.02em]">{card.value}</p>
                  {card.hint && <p className="muted mt-1 text-[10.5px]">{card.hint}</p>}
                </article>
              ))}
            </section>

            {stats.topics.length > 0 && (
              <section className="card mt-4 p-5">
                <h2 className="section-title">{t("public.topics")}</h2>
                <ul className="mt-3 space-y-2.5">
                  {stats.topics.map((topic) => (
                    <li key={topic.topic}>
                      <div className="flex items-center justify-between gap-3 text-[11px]">
                        <span className="font-medium">{topic.topic}</span>
                        <span className="muted">{formatNumber(topic.rate, language)}%</span>
                      </div>
                      <div className="mt-1 h-1.5 overflow-hidden rounded-full" style={{ background: "var(--elev)" }}>
                        <div className="h-full rounded-full" style={{ width: `${Math.min(topic.rate, 100)}%`, background: "var(--accent)" }} />
                      </div>
                    </li>
                  ))}
                </ul>
              </section>
            )}
          </>
        ) : (
          <section className="card mt-4 p-5">
            <p className="muted text-xs">{t("public.hidden")}</p>
          </section>
        )}

        <p className="muted mt-6 text-center text-[10.5px]">{t("app.name")} · {t("app.tagline")}</p>
      </div>
    </div>
  );
}
