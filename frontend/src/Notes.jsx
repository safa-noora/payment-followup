import { useEffect, useState } from "react";
import { api } from "./auth";

const API = import.meta.env.VITE_API_URL || "http://127.0.0.1:8000";
const today = () => new Date().toLocaleDateString("en-CA");

export default function Notes({ row, onSaved, onClose }) {
  const [notes, setNotes] = useState([]);
  const [message, setMessage] = useState("");
  const [saving, setSaving] = useState(false);
  const url = `${API}/invoices/${row.id}/notes`;

  function loadNotes() {
    api(url)
      .then((res) => res.json())
      .then(setNotes)
      .catch(() => setMessage("Could not load earlier notes."));
  }
  useEffect(loadNotes, [url]);

  async function handleSubmit(e) {
    e.preventDefault();
    const form = e.target;
    // Empty promise boxes are left out of the request
    const body = Object.fromEntries(
      [...new FormData(form)].filter(([, value]) => value !== "")
    );
    setSaving(true);
    setMessage("");
    try {
      const res = await api(url, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(body),
      });
      if (!res.ok) {
        setMessage("Not saved. For a promise, fill both the date and the amount.");
        return;
      }
      form.reset();
      setMessage("Saved.");
      loadNotes();
      onSaved();
    } catch {
      setMessage("Could not reach the backend.");
    } finally {
      setSaving(false);
    }
  }

  return (
    <section>
      <form onSubmit={handleSubmit}>
        <h2>Call notes for {row.invoice}, {row.customer}</h2>
        <label>What did they say?<input name="text" required maxLength="500" size="40" /></label>
        <label>Call date<input name="contacted_on" type="date" required defaultValue={today()} max={today()} /></label>
        <label>Promised date (optional)<input name="promised_date" type="date" /></label>
        <label>Promised amount (optional)<input name="promised_amount" type="number" min="0.01" step="0.01" /></label>
        <button disabled={saving}>{saving ? "Saving…" : "Save note"}</button>
        <button type="button" onClick={onClose}>Close</button>
        {message && <p role="status">{message}</p>}
      </form>
      <ul>
        {notes.map((n) => (
          <li key={n.id}>
            {n.contacted_on}: {n.text}
            {n.promised_date && ` (promised ${n.promised_amount} by ${n.promised_date})`}
          </li>
        ))}
      </ul>
    </section>
  );
}