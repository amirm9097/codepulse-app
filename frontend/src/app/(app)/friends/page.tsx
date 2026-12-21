"use client";

import { useState } from "react";
import { Check, Search, UserMinus, UserPlus, Users } from "lucide-react";
import { Badge } from "@/components/ui/Badge";
import { EmptyState } from "@/components/ui/EmptyState";
import { PageSkeleton } from "@/components/ui/Skeleton";
import { api } from "@/lib/api";
import { useApiResource } from "@/lib/useApi";
import { useI18n } from "@/lib/i18n";
import { useToast } from "@/lib/toast";
import { formatNumber, formatRelative } from "@/lib/format";
import { initials } from "@/lib/utils";

type FriendUser = {
  user_id: number;
  username: string;
  display_name: string;
  avatar_url: string;
  competitive_rating: number;
  solved: number;
  is_friend: boolean;
  request_pending: boolean;
};

type FriendData = {
  friends: FriendUser[];
  incoming: { id: number; user_id: number; display_name: string; created_at: string }[];
  outgoing: { id: number; user_id: number; display_name: string }[];
};

export default function FriendsPage() {
  const { t, language } = useI18n();
  const { toast } = useToast();
  const resource = useApiResource<FriendData>("/friends/");
  const [query, setQuery] = useState("");
  const [results, setResults] = useState<FriendUser[] | null>(null);
  const [searching, setSearching] = useState(false);
  const [busy, setBusy] = useState(false);

  async function run(action: () => Promise<unknown>, message: string) {
    setBusy(true);
    try {
      await action();
      toast(message);
      void resource.reload(true);
      if (query.trim().length >= 2) void search();
    } catch (err) {
      toast(err instanceof Error ? err.message : t("errors.generic"), "error");
    } finally {
      setBusy(false);
    }
  }

  async function search(event?: React.FormEvent) {
    event?.preventDefault();
    const text = query.trim();
    if (text.length < 2) {
      setResults(null);
      return;
    }
    setSearching(true);
    try {
      const response = await api<{ results: FriendUser[] }>(`/friends/search/?q=${encodeURIComponent(text)}`);
      setResults(response.results);
    } catch (err) {
      toast(err instanceof Error ? err.message : t("errors.generic"), "error");
    } finally {
      setSearching(false);
    }
  }

  if (resource.loading && !resource.data) return <div className="page-container"><PageSkeleton /></div>;
  if (resource.error) {
    return (
      <div className="page-container">
        <div className="card mx-auto max-w-xl p-8 text-center">
          <p className="text-sm font-semibold">{t("errors.loadFailed")}</p>
          <p className="muted mt-2 text-xs">{resource.error}</p>
          <button className="btn btn-primary mt-4" onClick={() => void resource.reload()}>{t("common.retry")}</button>
        </div>
      </div>
    );
  }

  const data = resource.data;
  if (!data) return null;

  function avatar(user: { avatar_url: string; display_name: string }) {
    return user.avatar_url ? (
      // eslint-disable-next-line @next/next/no-img-element
      <img src={user.avatar_url} alt="" className="h-8 w-8 shrink-0 rounded-full object-cover" />
    ) : (
      <span className="grid h-8 w-8 shrink-0 place-items-center rounded-full text-[10px] font-semibold" style={{ background: "var(--elev)", color: "var(--text2)" }}>
        {initials(user.display_name)}
      </span>
    );
  }

  return (
    <div className="page-container">
      <div>
        <p className="eyebrow">{t("nav.insights")}</p>
        <h1 className="page-title mt-2">{t("friends.title")}</h1>
        <p className="text2 mt-1.5 max-w-2xl text-sm">{t("friends.subtitle")}</p>
      </div>

      <form onSubmit={(event) => void search(event)} className="card mt-6 flex flex-wrap items-center gap-2 p-3">
        <div className="relative min-w-0 flex-1">
          <Search size={15} className="pointer-events-none absolute start-3 top-1/2 -translate-y-1/2 text-[var(--muted)]" />
          <input
            className="input ps-9"
            type="search"
            enterKeyHint="search"
            placeholder={t("friends.searchPlaceholder")}
            value={query}
            onChange={(event) => { setQuery(event.target.value); if (event.target.value.trim().length < 2) setResults(null); }}
          />
        </div>
        <button className="btn btn-primary" type="submit" disabled={searching || query.trim().length < 2} aria-label={t("friends.search")}>
          {searching ? <Search size={14} className="spin" /> : <Search size={14} />} {t("friends.search")}
        </button>
      </form>

      {results !== null && (
        <section className="card mt-4 p-4">
          <h2 className="section-title">{t("friends.results")}</h2>
          {results.length === 0 && <p className="muted mt-2 text-xs">{t("friends.noResults")}</p>}
          <ul className="mt-3 divide-y" style={{ borderColor: "var(--line)" }}>
            {results.map((user) => (
              <li key={user.user_id} className="flex flex-wrap items-center gap-3 py-2.5">
                {avatar(user)}
                <span className="min-w-0 flex-1">
                  <span className="block truncate text-xs font-medium">{user.display_name}</span>
                  <span className="muted block text-[10px]">@{user.username} · {formatNumber(user.solved, language)} {t("leaderboard.solved")}</span>
                </span>
                {user.is_friend ? (
                  <Badge tone="green">{t("friends.alreadyFriends")}</Badge>
                ) : user.request_pending ? (
                  <Badge tone="amber">{t("friends.pending")}</Badge>
                ) : (
                  <button className="btn btn-secondary btn-sm" disabled={busy} onClick={() => void run(() => api("/friends/request/", { method: "POST", body: JSON.stringify({ user_id: user.user_id }) }), t("friends.requestSent"))}>
                    <UserPlus size={12} /> {t("friends.add")}
                  </button>
                )}
              </li>
            ))}
          </ul>
        </section>
      )}

      {data.incoming.length > 0 && (
        <section className="card mt-4 p-4">
          <h2 className="section-title">{t("friends.requests")}</h2>
          <ul className="mt-3 space-y-2">
            {data.incoming.map((row) => (
              <li key={row.id} className="surface-inset flex flex-wrap items-center gap-2 p-2.5 text-[11px]">
                <span className="min-w-0 flex-1 truncate">{row.display_name} <span className="muted">· {formatRelative(row.created_at, language)}</span></span>
                <button className="btn btn-primary btn-sm" disabled={busy} onClick={() => void run(() => api(`/friends/requests/${row.id}/accept/`, { method: "POST" }), t("friends.nowFriends"))}>
                  <Check size={12} /> {t("teams.accept")}
                </button>
                <button className="btn btn-ghost btn-sm" disabled={busy} onClick={() => void run(() => api(`/friends/requests/${row.id}/decline/`, { method: "POST" }), t("friends.requestDeclined"))}>
                  {t("teams.decline")}
                </button>
              </li>
            ))}
          </ul>
        </section>
      )}

      {data.outgoing.length > 0 && (
        <p className="muted mt-4 text-[11px]">
          {t("friends.outgoing", { names: data.outgoing.map((row) => row.display_name).join(", ") })}
        </p>
      )}

      <section className="card mt-5 p-5">
        <div className="flex items-center justify-between gap-2">
          <h2 className="section-title flex items-center gap-1.5"><Users size={14} /> {t("friends.list")}</h2>
          <span className="muted text-[10px]">{data.friends.length}</span>
        </div>
        {data.friends.length === 0 ? (
          <div className="mt-4"><EmptyState title={t("friends.empty")} body={t("friends.emptyBody")} icon={<UserPlus size={18} />} /></div>
        ) : (
          <ul className="mt-4 grid gap-2 sm:grid-cols-2">
            {data.friends.map((friend) => (
              <li key={friend.user_id} className="surface-inset flex items-center gap-3 p-3">
                {avatar(friend)}
                <span className="min-w-0 flex-1">
                  <span className="block truncate text-xs font-medium">{friend.display_name}</span>
                  <span className="muted block text-[10px]">
                    {t("leaderboard.rating")} {formatNumber(friend.competitive_rating, language)} · {formatNumber(friend.solved, language)} {t("leaderboard.solved")}
                  </span>
                </span>
                <button
                  className="btn btn-ghost btn-sm"
                  title={t("friends.remove")}
                  disabled={busy}
                  onClick={() => void run(() => api(`/friends/${friend.user_id}/`, { method: "DELETE" }), t("friends.removed"))}
                >
                  <UserMinus size={13} />
                </button>
              </li>
            ))}
          </ul>
        )}
      </section>
    </div>
  );
}
