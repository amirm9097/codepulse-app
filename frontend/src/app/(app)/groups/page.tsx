"use client";

import { useEffect, useMemo, useState } from "react";
import { Copy, ImagePlus, Loader2, LogOut, Plus, Trash2, UserPlus, Users } from "lucide-react";
import { Badge } from "@/components/ui/Badge";
import { ConfirmDialog } from "@/components/ui/ConfirmDialog";
import { EmptyState } from "@/components/ui/EmptyState";
import { Field } from "@/components/ui/Field";
import { Modal } from "@/components/ui/Modal";
import { PageSkeleton } from "@/components/ui/Skeleton";
import { ApiError, api } from "@/lib/api";
import { useApiResource } from "@/lib/useApi";
import { useI18n } from "@/lib/i18n";
import { useToast } from "@/lib/toast";
import { formatNumber } from "@/lib/format";
import { initials } from "@/lib/utils";
import type { Group, GroupLeaderboard, Page } from "@/lib/types";

export default function GroupsPage() {
  const { t, language } = useI18n();
  const { toast } = useToast();
  const groups = useApiResource<Page<Group>>("/groups/?page_size=50");
  const [selectedId, setSelectedId] = useState<number | null>(null);
  const board = useApiResource<GroupLeaderboard>(selectedId ? `/groups/${selectedId}/leaderboard/` : null);
  const [createOpen, setCreateOpen] = useState(false);
  const [joinOpen, setJoinOpen] = useState(false);
  const [name, setName] = useState("");
  const [code, setCode] = useState("");
  const [formError, setFormError] = useState("");
  const [busy, setBusy] = useState(false);
  const [avatarBusy, setAvatarBusy] = useState(false);
  const [removeTarget, setRemoveTarget] = useState<Group | null>(null);

  const list = useMemo(() => groups.data?.results ?? [], [groups.data]);
  const selected = list.find((group) => group.id === selectedId) ?? list[0] ?? null;
  const members = (count: number) =>
    count === 1 ? t("groups.memberOne", { count }) : t("groups.memberCount", { count });

  useEffect(() => {
    if (!selectedId && list.length > 0) setSelectedId(list[0].id);
  }, [list, selectedId]);

  async function reloadAll(nextId?: number | null) {
    await groups.reload(true);
    if (nextId !== undefined) setSelectedId(nextId);
  }

  async function createGroup(event: React.FormEvent) {
    event.preventDefault();
    if (!name.trim()) { setFormError(t("groups.nameRequired")); return; }
    setBusy(true);
    setFormError("");
    try {
      const created = await api<Group>("/groups/", {
        method: "POST",
        body: JSON.stringify({ name: name.trim() }),
      });
      toast(t("groups.created"));
      setCreateOpen(false);
      setName("");
      await reloadAll(created.id);
    } catch (err) {
      setFormError(err instanceof ApiError ? err.message : t("errors.generic"));
    } finally {
      setBusy(false);
    }
  }

  async function joinGroup(event: React.FormEvent) {
    event.preventDefault();
    if (!code.trim()) { setFormError(t("groups.codeRequired")); return; }
    setBusy(true);
    setFormError("");
    try {
      const joined = await api<Group>("/groups/join/", {
        method: "POST",
        body: JSON.stringify({ code: code.trim() }),
      });
      toast(t("groups.joined"));
      setJoinOpen(false);
      setCode("");
      await reloadAll(joined.id);
    } catch (err) {
      setFormError(err instanceof ApiError ? err.message : t("errors.generic"));
    } finally {
      setBusy(false);
    }
  }

  async function copyCode(group: Group) {
    try {
      await navigator.clipboard.writeText(group.code);
      toast(t("groups.codeCopied"));
    } catch {
      toast(t("errors.generic"), "error");
    }
  }

  async function leaveGroup(group: Group) {
    try {
      await api(`/groups/${group.id}/leave/`, { method: "POST" });
      toast(t("groups.left"));
      await reloadAll(null);
    } catch (err) {
      toast(err instanceof Error ? err.message : t("groups.ownerCannotLeave"), "error");
    }
  }

  async function uploadAvatar(event: React.ChangeEvent<HTMLInputElement>) {
    const file = event.target.files?.[0];
    event.target.value = "";
    if (!file || !selected) return;
    setAvatarBusy(true);
    try {
      const body = new FormData();
      body.append("avatar", file);
      await api<Group>(`/groups/${selected.id}/avatar/`, { method: "POST", body });
      toast(t("groups.avatarUpdated"));
      await groups.reload(true);
    } catch (err) {
      toast(err instanceof Error ? err.message : t("groups.avatarFailed"), "error");
    } finally {
      setAvatarBusy(false);
    }
  }

  async function removeAvatar() {
    if (!selected) return;
    setAvatarBusy(true);
    try {
      await api(`/groups/${selected.id}/avatar/`, { method: "DELETE" });
      toast(t("groups.avatarRemoved"));
      await groups.reload(true);
    } catch (err) {
      toast(err instanceof Error ? err.message : t("groups.avatarFailed"), "error");
    } finally {
      setAvatarBusy(false);
    }
  }

  async function deleteGroup() {
    if (!removeTarget) return;
    setBusy(true);
    try {
      await api(`/groups/${removeTarget.id}/`, { method: "DELETE" });
      toast(t("groups.deleted"));
      setRemoveTarget(null);
      await reloadAll(null);
    } catch (err) {
      toast(err instanceof Error ? err.message : t("errors.generic"), "error");
    } finally {
      setBusy(false);
    }
  }

  if (groups.loading && !groups.data) return <div className="page-container"><PageSkeleton /></div>;

  return (
    <div className="page-container">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <p className="eyebrow">{t("nav.insights")}</p>
          <h1 className="page-title mt-2">{t("groups.title")}</h1>
          <p className="text2 mt-1.5 max-w-2xl text-sm">{t("groups.subtitle")}</p>
        </div>
        <div className="flex flex-wrap gap-2">
          <button className="btn btn-outline" onClick={() => { setCode(""); setFormError(""); setJoinOpen(true); }}>
            <UserPlus size={14} /> {t("groups.join")}
          </button>
          <button className="btn btn-primary" onClick={() => { setName(""); setFormError(""); setCreateOpen(true); }}>
            <Plus size={15} /> {t("groups.create")}
          </button>
        </div>
      </div>

      {list.length === 0 ? (
        <div className="card mt-6">
          <EmptyState title={t("groups.emptyTitle")} body={t("groups.emptyBody")} icon={<Users size={20} />} />
        </div>
      ) : (
        <div className="mt-6 grid gap-4 lg:grid-cols-[260px_1fr]">
          <div className="space-y-2">
            {list.map((group) => (
              <button
                key={group.id}
                onClick={() => setSelectedId(group.id)}
                className="card w-full p-3 text-start transition-colors"
                style={{ borderColor: selected?.id === group.id ? "var(--accent)" : "var(--line)" }}
              >
                <span className="flex items-center gap-2.5">
                  {group.avatar_url ? (
                    // eslint-disable-next-line @next/next/no-img-element
                    <img src={group.avatar_url} alt="" className="h-8 w-8 shrink-0 rounded-lg object-cover" />
                  ) : (
                    <span className="grid h-8 w-8 shrink-0 place-items-center rounded-lg" style={{ background: "var(--elev)", color: "var(--text2)" }}>
                      <Users size={14} />
                    </span>
                  )}
                  <span className="min-w-0 text-start">
                    <p className="truncate text-xs font-semibold">{group.name}</p>
                    <p className="muted mt-1 text-[10.5px]">
                      {members(group.member_count)}
                      {group.is_owner ? ` · ${t("groups.owner")}` : ""}
                    </p>
                  </span>
                </span>
              </button>
            ))}
          </div>

          {selected && (
            <section className="card p-5">
              <div className="flex flex-wrap items-start justify-between gap-3">
                <div className="flex min-w-0 items-center gap-3">
                  {selected.avatar_url ? (
                    // eslint-disable-next-line @next/next/no-img-element
                    <img src={selected.avatar_url} alt="" className="h-12 w-12 shrink-0 rounded-xl object-cover" />
                  ) : (
                    <span className="grid h-12 w-12 shrink-0 place-items-center rounded-xl" style={{ background: "var(--elev)", color: "var(--text2)" }}>
                      <Users size={18} />
                    </span>
                  )}
                  <div className="min-w-0">
                    <h2 className="section-title truncate">{selected.name}</h2>
                    <p className="muted mt-0.5 text-[11px]">
                      {members(selected.member_count)}
                    </p>
                  </div>
                </div>
                <div className="flex flex-wrap gap-1.5">
                  {selected.is_owner && (
                    <label className="btn btn-outline btn-sm cursor-pointer">
                      {avatarBusy ? <Loader2 size={12} className="spin" /> : <ImagePlus size={12} />}
                      {t("groups.uploadAvatar")}
                      <input
                        type="file"
                        accept="image/png,image/jpeg,image/webp"
                        className="hidden"
                        disabled={avatarBusy}
                        onChange={(event) => void uploadAvatar(event)}
                      />
                    </label>
                  )}
                  {selected.is_owner && selected.avatar_url && (
                    <button className="btn btn-ghost btn-sm" disabled={avatarBusy} onClick={() => void removeAvatar()}>
                      <Trash2 size={12} /> {t("groups.removeAvatar")}
                    </button>
                  )}
                  <button className="btn btn-outline btn-sm" onClick={() => void copyCode(selected)}>
                    <Copy size={12} /> {t("groups.copyCode")}
                  </button>
                  {selected.is_owner ? (
                    <button className="btn btn-ghost btn-sm" onClick={() => setRemoveTarget(selected)}>
                      <Trash2 size={12} /> {t("groups.delete")}
                    </button>
                  ) : (
                    <button className="btn btn-ghost btn-sm" onClick={() => void leaveGroup(selected)}>
                      <LogOut size={12} /> {t("groups.leave")}
                    </button>
                  )}
                </div>
              </div>

              <div className="surface-inset mt-3 flex flex-wrap items-center gap-2 p-2.5 text-[11px]">
                <span className="muted">{t("groups.code")}:</span>
                <code className="font-mono font-semibold" style={{ color: "var(--accent)" }}>{selected.code}</code>
                <span className="muted">· {t("groups.codeHint")}</span>
              </div>

              <h3 className="section-title mt-5">{t("groups.leaderboard")}</h3>
              {board.loading && !board.data ? (
                <p className="muted mt-3 text-xs">{t("common.loading")}</p>
              ) : (
                <div className="table-wrap mt-3">
                  <table className="cp-table">
                    <thead>
                      <tr>
                        <th>#</th>
                        <th>{t("settings.username")}</th>
                        <th>{t("groups.solved")}</th>
                        <th className="hidden sm:table-cell">{t("groups.week")}</th>
                        <th>{t("groups.streak")}</th>
                        <th className="hidden sm:table-cell">{t("groups.rating")}</th>
                      </tr>
                    </thead>
                    <tbody>
                      {(board.data?.rows ?? []).map((row, index) => (
                        <tr key={row.user_id}>
                          <td className="muted">{index + 1}</td>
                          <td>
                            <div className="flex items-center gap-2">
                              {row.avatar_url ? (
                                // eslint-disable-next-line @next/next/no-img-element
                                <img src={row.avatar_url} alt="" className="h-6 w-6 rounded-full object-cover" />
                              ) : (
                                <span className="grid h-6 w-6 place-items-center rounded-full text-[9px] font-semibold" style={{ background: "var(--elev)", color: "var(--text2)" }}>
                                  {initials(row.display_name)}
                                </span>
                              )}
                              <span className="font-medium">{row.display_name}</span>
                              {row.is_me && <Badge tone="green">{t("groups.you")}</Badge>}
                            </div>
                          </td>
                          <td className="font-semibold">{formatNumber(row.solved, language)}</td>
                          <td className="muted hidden sm:table-cell">{formatNumber(row.solved_this_week, language)}</td>
                          <td>{formatNumber(row.streak, language)}</td>
                          <td className="hidden sm:table-cell">
                            {row.current_rating ? formatNumber(row.current_rating, language) : "—"}
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </section>
          )}
        </div>
      )}

      <Modal
        open={createOpen}
        onClose={() => setCreateOpen(false)}
        title={t("groups.createTitle")}
        size="sm"
        footer={
          <>
            <button className="btn btn-outline" onClick={() => setCreateOpen(false)} type="button">{t("common.cancel")}</button>
            <button className="btn btn-primary" form="group-create-form" disabled={busy}>
              {busy ? <Loader2 size={14} className="spin" /> : null} {t("groups.create")}
            </button>
          </>
        }
      >
        <form id="group-create-form" onSubmit={(event) => void createGroup(event)} className="space-y-3">
          <Field label={t("groups.name")} error={formError} htmlFor="group-name">
            <input
              id="group-name"
              className="input"
              value={name}
              onChange={(event) => setName(event.target.value)}
              placeholder={t("groups.namePlaceholder")}
              maxLength={60}
              required
            />
          </Field>
        </form>
      </Modal>

      <Modal
        open={joinOpen}
        onClose={() => setJoinOpen(false)}
        title={t("groups.joinTitle")}
        size="sm"
        footer={
          <>
            <button className="btn btn-outline" onClick={() => setJoinOpen(false)} type="button">{t("common.cancel")}</button>
            <button className="btn btn-primary" form="group-join-form" disabled={busy}>
              {busy ? <Loader2 size={14} className="spin" /> : null} {t("groups.join")}
            </button>
          </>
        }
      >
        <form id="group-join-form" onSubmit={(event) => void joinGroup(event)} className="space-y-3">
          <Field label={t("groups.code")} hint={t("groups.codeHint")} error={formError} htmlFor="group-code">
            <input
              id="group-code"
              className="input font-mono uppercase"
              value={code}
              onChange={(event) => setCode(event.target.value.toUpperCase())}
              maxLength={12}
              required
            />
          </Field>
        </form>
      </Modal>

      <ConfirmDialog
        open={Boolean(removeTarget)}
        title={t("groups.delete")}
        message={t("groups.deleteConfirm")}
        onCancel={() => setRemoveTarget(null)}
        onConfirm={() => void deleteGroup()}
        busy={busy}
      />
    </div>
  );
}
