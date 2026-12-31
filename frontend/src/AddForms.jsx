import { useEffect, useState } from "react";
import { api } from "./auth";

const API = import.meta.env.VITE_API_URL || "http://127.0.0.1:8000";

// One reusable form: it sends its fields to the given address
function SimpleForm({ title, path, button, onSaved, children }) {
  const [message, setMessage] = useState("");
  const [saving, setSaving] = useState(false);

  async function handleSubmit(e) {
    e.preventDefault();
    const form = e.target;
    const body = Object.fromEntries(new FormData(form));
    setSaving(true);
    setMessage("");
    try {
      const res = await api(`${API}${path}`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(body),
      });
      const data = await res.json();
      if (res.ok) {
        form.reset();
        setMessage("Saved.");
        onSaved();
      } else if (res.status === 409) {
        setMessage(data.detail);
      } else {
        setMessage("Not saved. Check the details and dates.");
      }
    } catch {
      setMessage("Could not reach the backend.");
    } finally {
      setSaving(false);
    }
  }

  return (
    <form onSubmit={handleSubmit}>
      <h2>{title}</h2>
      {children}
      <button disabled={saving}>{saving ? "Saving…" : button}</button>
      {message && <p role="status">{message}</p>}
    </form>
  );
}

export default function AddForms({ onSaved }) {
  const [customers, setCustomers] = useState([]);

  function loadCustomers() {
    api(`${API}/customers`)
      .then((res) => res.json())
      .then(setCustomers)
      .catch(() => {});
  }
  useEffect(loadCustomers, []);

  return (
    <>
      <SimpleForm title="New customer" path="/customers" button="Add customer" onSaved={loadCustomers}>
        <label>Name<input name="name" required maxLength="100" /></label>
        <label>Phone<input name="phone" required maxLength="20" /></label>
        <label>Email<input name="email" type="email" required maxLength="100" /></label>
      </SimpleForm>

      <SimpleForm title="New invoice" path="/invoices" button="Add invoice" onSaved={onSaved}>
        <label>
          Customer
          <select name="customer_id" required>
            <option value="">Choose</option>
            {customers.map((c) => (
              <option key={c.id} value={c.id}>{c.name}</option>
            ))}
          </select>
        </label>
        <label>Invoice number<input name="number" required maxLength="30" /></label>
        <label>Amount<input name="amount" type="number" min="0.01" step="0.01" required /></label>
        <label>Invoice date<input name="issue_date" type="date" required /></label>
        <label>Due date<input name="due_date" type="date" required /></label>
      </SimpleForm>
    </>
  );
}