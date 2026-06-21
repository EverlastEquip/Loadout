import type { ReactNode } from "react";

export function Dialog({
  open,
  onClose,
  title,
  children,
}: {
  open: boolean;
  onClose: () => void;
  title: string;
  children: ReactNode;
}) {
  if (!open) return null;
  return (
    <dialog open>
      <article>
        <header>
          <button aria-label="Luk" rel="prev" onClick={onClose}></button>
          <strong>{title}</strong>
        </header>
        {children}
      </article>
    </dialog>
  );
}
