import { useState } from "react";
import { useMutation } from "@tanstack/react-query";
import { api } from "../../api/client";
import type { Customer } from "../../api/types";
import { Dialog } from "../../components/Dialog";
import { ErrorView } from "../../components/ui";

// Inline "+ Ny kunde" quick-add used inside the New Loan flow (MS11 §5).
export function CustomerQuickAdd({ onCreated }: { onCreated: (c: Customer) => void }) {
  const [open, setOpen] = useState(false);
  const [name, setName] = useState("");
  const [contact, setContact] = useState("");

  const create = useMutation({
    mutationFn: () => api<Customer>("/customers/", { method: "POST", body: { name, contact } }),
    onSuccess: (c) => {
      setOpen(false);
      setName("");
      setContact("");
      onCreated(c);
    },
  });

  return (
    <>
      <button type="button" className="secondary outline" onClick={() => setOpen(true)}>
        + Ny kunde
      </button>
      <Dialog open={open} onClose={() => setOpen(false)} title="Ny kunde">
        <label>
          Navn
          <input value={name} onChange={(e) => setName(e.target.value)} />
        </label>
        <label>
          Kontakt
          <input value={contact} onChange={(e) => setContact(e.target.value)} />
        </label>
        {create.error && <ErrorView error={create.error} />}
        <button onClick={() => create.mutate()} aria-busy={create.isPending} disabled={!name.trim()}>
          Opret kunde
        </button>
      </Dialog>
    </>
  );
}
