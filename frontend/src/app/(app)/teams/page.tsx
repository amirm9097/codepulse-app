"use client";

import { useState } from "react";
import Link from "next/link";
import { Copy, Crown, KeyRound, LogOut, Plus, Shield, Trash2, UserPlus, UsersRound } from "lucide-react";
import { Badge } from "@/components/ui/Badge";
import { EmptyState } from "@/components/ui/EmptyState";
import { Field } from "@/components/ui/Field";
import { Modal } from "@/components/ui/Modal";
import { PageSkeleton } from "@/components/ui/Skeleton";
import { api } from "@/lib/api";
import { useApiResource } from "@/lib/useApi";
import { useI18n } from "@/lib/i18n";
import { useToast } from "@/lib/toast";
import { formatDateTime, formatNumber } from "@/lib/format";
import type { Team, TeamCompetition, TeamInvitation } from "@/lib/types";

type TeamList = { teams: Team[]; my_team: string | null; invitations: TeamInvitation[] };
type Candidate = { id: number; display_name: string };
type Competitions = { competitions: TeamCompetition[] };

export default function TeamsPage() {
  const { t, language } = useI18n();
  const { toast } = useToast();
  const teams = useApiResource<TeamList>("/teams/");
  const competitions = useApiResource<Competitions>("/team-competitions/");
  const candidates = useApiResource<Candidate[]>("/teams/candidates/");

  const [createOpen, setCreateOpen] = useState(false);
  const [name, setName] = useState("");
  const [description, setDescription] = useState("");
  const [visibility, setVisibility] = useState<"public" | "invite" | "code">("public");
  const [joinCode, setJoinCode] = useState("");
  const [inviteTo, setInviteTo] = useState<Team | null>(null);
  const [inviteUser, setInviteUser] = useState("");
  const [busy, setBusy] = useState(false);

  const myTeam = teams.data?.teams.find((team) => team.slug === teams.data?.my_team) ?? null;

  async function run(action: () => Promise<unknown>, message: string) {
    setBusy(true);
    try {
      await action();
      toast(message);
      void teams.reload(true);
      void competitions.reload(true);
      void candidates.reload(true);
    } catch (err) {
      toast(err instanceof Error ? err.message : t("errors.generic"), "error");
    } finally {
      setBusy(false);
    }
  }

  async function createTeam(event: React.FormEvent) {
    event.preventDefault();
    await run(async () => {
      await api("/teams/", { method: "POST", body: JSON.stringify({ name, description, visibility }) });
      setCreateOpen(false);
      setName("");
      setDescription("");
    }, t("teams.created"));
  }

  async function changeVisibility(team: Team, value: string) {
    setBusy(true);
    try {
      await api(`/teams/${team.slug}/`, { method: "PATCH", body: JSON.stringify({ visibility: value }) });
      toast(t("teams.visibilityUpdated"));
      void teams.reload(true);
    } catch (err) {
      toast(err instanceof Error ? err.message : t("errors.generic"), "error");
    } finally {
      setBusy(false);
    }
  }

  async function joinByCode(event: React.FormEvent) {
    event.preventDefault();
    await run(() => api("/teams/join-code/", {
      method: "POST",
      body: JSON.stringify({ code: joinCode }),
    }), t("teams.joinedTeam"));
    setJoinCode("");
  }

  async function invite(event: React.FormEvent) {
    event.preventDefault();
    if (!inviteTo) return;
    await run(async () => {
      await api(`/teams/${inviteTo.slug}/invite/`, {
        method: "POST",
        body: JSON.stringify({ user_id: Number(inviteUser) }),
      });
      setInviteTo(null);
      setInviteUser("");
    }, t("teams.inviteSent"));
  }

  if (teams.loading && !teams.data) return <div className="page-container"><PageSkeleton /></div>;
  if (teams.error) {
    return (
      <div className="page-container">
        <div className="card mx-auto max-w-xl p-8 text-center">
          <p className="text-sm font-semibold">{t("errors.loadFailed")}</p>
          <p className="muted mt-2 text-xs">{teams.error}</p>
          <button className="btn btn-primary mt-4" onClick={() => void teams.reload()}>{t("common.retry")}</button>
        </div>
      </div>
    );
  }

  return (
    <div className="page-container">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <p className="eyebrow">{t("nav.compete")}</p>
          <h1 className="page-title mt-2">{t("teams.title")}</h1>
          <p className="text2 mt-1.5 max-w-2xl text-sm">{t("teams.subtitle")}</p>
        </div>
        {!myTeam && (
          <button className="btn btn-primary" onClick={() => setCreateOpen(true)}><Plus size={14} /> {t("teams.create")}</button>
        )}
      </div>

      {!myTeam && (
        <section className="card mt-4 flex flex-wrap items-center gap-3 p-4">
          <div className="min-w-0 flex-1">
            <h2 className="flex items-center gap-1.5 text-xs font-semibold"><KeyRound size={13} /> {t("teams.joinByCode")}</h2>
            <p className="muted mt-1 text-[10.5px]">{t("teams.codeHelp")}</p>
          </div>
          <form onSubmit={(event) => void joinByCode(event)} className="flex gap-1.5">
            <input
              className="input w-40"
              placeholder={t("teams.codePlaceholder")}
              value={joinCode}
              required
              onChange={(event) => setJoinCode(event.target.value.toUpperCase())}
            />
            <button className="btn btn-secondary btn-sm" disabled={busy || !joinCode.trim()}>{t("teams.join")}</button>
          </form>
        </section>
      )}

      {(teams.data?.invitations.length ?? 0) > 0 && (
        <section className="card mt-5 p-5">
          <h2 className="section-title">{t("teams.invitations")}</h2>
          <ul className="mt-3 space-y-2">
            {teams.data?.invitations.map((invitation) => (
              <li key={invitation.id} className="surface-inset flex flex-wrap items-center gap-2 p-3 text-xs">
                <span className="flex-1">{invitation.team_name} <span className="muted">· {invitation.from_name}</span></span>
                <button className="btn btn-primary btn-sm" disabled={busy} onClick={() => void run(() => api(`/team-invitations/${invitation.id}/accept/`, { method: "POST" }), t("teams.joined"))}>{t("teams.accept")}</button>
                <button className="btn btn-ghost btn-sm" disabled={busy} onClick={() => void run(() => api(`/team-invitations/${invitation.id}/decline/`, { method: "POST" }), t("teams.invitationDeclined"))}>{t("teams.decline")}</button>
              </li>
            ))}
          </ul>
        </section>
      )}

      {myTeam && (
        <section className="card mt-5 p-5">
          <div className="flex flex-wrap items-start justify-between gap-2">
            <div>
              <h2 className="flex items-center gap-2 text-sm font-semibold"><UsersRound size={15} style={{ color: "var(--accent)" }} /> {myTeam.name}</h2>
              <p className="muted mt-1 text-[11px]">{myTeam.description || t("teams.subtitle")}</p>
            </div>
            <div className="flex flex-wrap gap-1.5">
              <Badge tone="green">{t("teams.rating")} {formatNumber(myTeam.rating, language)}</Badge>
              <Badge tone="gray">{t("teams.wl", { wins: formatNumber(myTeam.wins, language), losses: formatNumber(myTeam.losses, language) })}</Badge>
            </div>
          </div>

          <ul className="mt-4 grid gap-2 sm:grid-cols-2">
            {myTeam.members.map((member) => (
              <li key={member.user_id} className="surface-inset flex items-center gap-2 p-2.5 text-[11px]">
                <span className="grid h-6 w-6 place-items-center rounded-full" style={{ background: "var(--elev)" }}>
                  {member.role === "owner" ? <Crown size={11} /> : member.role === "admin" ? <Shield size={11} /> : <UsersRound size={11} />}
                </span>
                <span className="min-w-0 flex-1 truncate">{member.display_name}</span>
                <Badge tone={member.role === "owner" ? "purple" : member.role === "admin" ? "amber" : "gray"}>{t(`teams.role.${member.role}`)}</Badge>
              </li>
            ))}
          </ul>

          {(myTeam.my_role === "owner" || myTeam.my_role === "admin") && (
            <div className="mt-4 flex flex-wrap items-center gap-2 border-t pt-3" style={{ borderColor: "var(--line)" }}>
              <label className="mini-label" htmlFor="team-visibility-edit">{t("teams.visibility")}</label>
              <select
                id="team-visibility-edit"
                className="input w-auto"
                value={myTeam.visibility}
                disabled={busy}
                onChange={(event) => void changeVisibility(myTeam, event.target.value)}
              >
                <option value="public">{t("teams.public")}</option>
                <option value="invite">{t("teams.inviteOnly")}</option>
                <option value="code">{t("teams.code")}</option>
              </select>
              {myTeam.visibility === "code" && (
                <span className="flex flex-wrap items-center gap-1.5">
                  <span className="surface-inset px-2 py-1 font-mono text-[11px] tracking-wider">{myTeam.join_code}</span>
                  <button className="btn btn-ghost btn-sm" onClick={() => void navigator.clipboard.writeText(myTeam.join_code).then(() => toast(t("teams.copied"))).catch(() => toast(t("errors.generic"), "error"))}>
                    <Copy size={11} /> {t("teams.copy")}
                  </button>
                  <button className="btn btn-ghost btn-sm" disabled={busy} onClick={() => void run(() => api(`/teams/${myTeam.slug}/regenerate_code/`, { method: "POST" }), t("teams.codeRegenerated"))}>
                    {t("teams.regenerate")}
                  </button>
                </span>
              )}
            </div>
          )}

          <div className="mt-4 flex flex-wrap gap-1.5">
            {(myTeam.my_role === "owner" || myTeam.my_role === "admin") && (
              <button className="btn btn-secondary btn-sm" onClick={() => setInviteTo(myTeam)}><UserPlus size={12} /> {t("teams.invite")}</button>
            )}
            {myTeam.my_role !== "owner" && (
              <button className="btn btn-outline btn-sm" disabled={busy} onClick={() => void run(() => api(`/teams/${myTeam.slug}/leave/`, { method: "POST" }), t("teams.left"))}>
                <LogOut size={12} /> {t("teams.leave")}
              </button>
            )}
            {myTeam.my_role === "owner" && (
              <button className="btn btn-ghost btn-sm" disabled={busy} onClick={() => void run(() => api(`/teams/${myTeam.slug}/`, { method: "DELETE" }), t("teams.deleted"))}>
                <Trash2 size={12} /> {t("teams.delete")}
              </button>
            )}
          </div>
        </section>
      )}

      <div className="mt-5 grid gap-5 lg:grid-cols-2">
        <section className="card p-5">
          <h2 className="section-title">{t("teams.competitions")}</h2>
          <ul className="mt-3 space-y-2">
            {(competitions.data?.competitions ?? []).length === 0 && <li className="muted text-xs">{t("teams.noCompetitions")}</li>}
            {(competitions.data?.competitions ?? []).map((competition) => (
              <li key={competition.slug} className="surface-inset p-3 text-[11px]">
                <div className="flex flex-wrap items-center gap-2">
                  <Link href={`/teams/competitions/${competition.slug}`} className="link-green min-w-0 flex-1 truncate font-medium">{competition.name}</Link>
                  <Badge tone={competition.status === "running" ? "green" : competition.status === "finished" ? "gray" : "amber"}>{t(`teams.status.${competition.status}`)}</Badge>
                  {competition.my_team_registered && <Badge tone="green">{t("tournaments.registered")}</Badge>}
                </div>
                <p className="muted mt-1">{formatDateTime(competition.starts_at, language)} · {competition.registered_teams}/{competition.max_teams} {t("leaderboard.teams")}</p>
                {myTeam && (
                  <div className="mt-2 flex gap-1.5">
                    {competition.status === "registration" && !competition.my_team_registered && competition.mode === "scheduled" && (myTeam.my_role === "owner" || myTeam.my_role === "admin") && (
                      <button className="btn btn-primary btn-sm" disabled={busy} onClick={() => void run(() => api(`/team-competitions/${competition.slug}/register/`, { method: "POST" }), t("teams.competitionRegistered"))}>{t("teams.register")}</button>
                    )}
                    {competition.status === "registration" && competition.mode === "private" && (
                      <button className="btn btn-secondary btn-sm" disabled={busy} onClick={() => void run(() => api(`/team-competitions/${competition.slug}/accept/`, { method: "POST" }), t("teams.competitionAccepted"))}>{t("teams.accept")}</button>
                    )}
                  </div>
                )}
              </li>
            ))}
          </ul>
        </section>

        <section className="card p-5">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <h2 className="section-title">{t("nav.teams")}</h2>
            {!myTeam && (
              <button className="btn btn-primary btn-sm" onClick={() => setCreateOpen(true)}><Plus size={12} /> {t("teams.create")}</button>
            )}
          </div>
          {teams.data?.teams.length === 0 && <EmptyState title={t("teams.noTeams")} icon={<UsersRound size={18} />} />}
          <ul className="mt-3 space-y-2">
            {teams.data?.teams.map((team) => (
              <li key={team.slug} className="surface-inset flex flex-wrap items-center gap-2 p-3 text-[11px]">
                <span className="min-w-0 flex-1 truncate font-medium">{team.name}</span>
                <span className="muted">{formatNumber(team.members.length, language)} {t("leaderboard.members")} · {formatNumber(team.rating, language)}</span>
                <Badge tone={team.visibility === "public" ? "gray" : "amber"}>
                  {team.visibility === "public" ? t("teams.public") : team.visibility === "code" ? t("teams.code") : t("teams.inviteOnly")}
                </Badge>
                {!team.is_member && !myTeam && team.visibility === "public" && (
                  <button className="btn btn-primary btn-sm" disabled={busy || Boolean(myTeam)} onClick={() => void run(() => api(`/teams/${team.slug}/join/`, { method: "POST" }), t("teams.joinedTeam"))}>
                    {t("teams.join")}
                  </button>
                )}
                {!team.is_member && myTeam && (
                  <button className="btn btn-ghost btn-sm" disabled={busy} onClick={() => void run(() => api(`/teams/${myTeam.slug}/challenge/`, {
                    method: "POST",
                    body: JSON.stringify({ opponent_slug: team.slug }),
                  }), t("teams.challengeSent"))}>
                    {t("teams.challenge")}
                  </button>
                )}
              </li>
            ))}
          </ul>
        </section>
      </div>

      <Modal open={createOpen} onClose={() => setCreateOpen(false)} title={t("teams.create")} size="sm"
        footer={<><button className="btn btn-outline" onClick={() => setCreateOpen(false)}>{t("common.cancel")}</button><button className="btn btn-primary" form="team-form" disabled={busy}>{t("common.save")}</button></>}>
        <form id="team-form" onSubmit={(event) => void createTeam(event)} className="space-y-3">
          <Field label={t("teams.name")} htmlFor="team-name">
            <input id="team-name" className="input" value={name} onChange={(event) => setName(event.target.value)} required minLength={3} />
          </Field>
          <Field label={t("common.description")} htmlFor="team-description">
            <textarea id="team-description" className="textarea" value={description} onChange={(event) => setDescription(event.target.value)} />
          </Field>
          <Field label={t("common.category")} htmlFor="team-visibility">
            <select id="team-visibility" className="select" value={visibility} onChange={(event) => setVisibility(event.target.value as "public" | "invite" | "code")}>
              <option value="public">{t("teams.public")}</option>
              <option value="invite">{t("teams.invite")}</option>
              <option value="code">{t("teams.code")}</option>
            </select>
          </Field>
        </form>
      </Modal>

      <Modal open={Boolean(inviteTo)} onClose={() => setInviteTo(null)} title={t("teams.invite")} size="sm"
        footer={<><button className="btn btn-outline" onClick={() => setInviteTo(null)}>{t("common.cancel")}</button><button className="btn btn-primary" form="invite-form" disabled={busy}>{t("common.save")}</button></>}>
        <form id="invite-form" onSubmit={(event) => void invite(event)} className="space-y-3">
          <Field label={t("teams.candidates")} htmlFor="invite-user">
            <select id="invite-user" className="input" value={inviteUser} onChange={(event) => setInviteUser(event.target.value)} required>
              <option value="">—</option>
              {(candidates.data ?? []).map((candidate) => (
                <option key={candidate.id} value={candidate.id}>{candidate.display_name}</option>
              ))}
            </select>
          </Field>
        </form>
      </Modal>
    </div>
  );
}
