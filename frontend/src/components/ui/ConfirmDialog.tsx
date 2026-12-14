"use client";

import { Modal } from "./Modal";
import { useI18n } from "@/lib/i18n";

export function ConfirmDialog({
  open,
  title,
  message,
  confirmLabel,
  onConfirm,
  onCancel,
  busy = false,
  danger = true,
}: {
  open: boolean;
  title: string;
  message: string;
  confirmLabel?: string;
  onConfirm: () => void;
  onCancel: () => void;
  busy?: boolean;
  danger?: boolean;
}) {
  const { t } = useI18n();
  return (
    <Modal
      open={open}
      onClose={onCancel}
      title={title}
      size="sm"
      footer={
        <>
          <button className="btn btn-outline" onClick={onCancel} disabled={busy}>{t("common.cancel")}</button>
          <button className={`btn ${danger ? "btn-danger" : "btn-primary"}`} onClick={onConfirm} disabled={busy}>
            {busy ? t("common.loading") : confirmLabel ?? t("common.confirm")}
          </button>
        </>
      }
    >
      <p className="text-sm leading-6 text2">{message}</p>
    </Modal>
  );
}
