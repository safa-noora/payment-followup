import { useEffect, useState } from "react";
import { api, Login } from "./auth";
import AddForms from "./AddForms";
import Notes from "./Notes";

const API = import.meta.env.VITE_API_URL || "http://127.0.0.1:8000";
const money = (n) => Number(n).toLocaleString("en-IN");
// Today's date on this computer, as YYYY-MM-DD
const today = () => new Date().toLocaleDateString("en-CA");

function PaymentForm({ row, onSaved, onCancel }) {
  const [amount, setAmount] = useState("");
  const [paidOn, setPaidOn] = useState(today());
  const [message, setMessage] = useState("");
  const [saving, setSaving] = useState(false);

  async function send(saveExtra) {
    const res = await api(`${API}/invoices/${row.id}/payments`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ amount, paid_on: paidOn, save_extra_as_advance: saveExtra }),
    });
    return { res, data: await res.json() };
  }

  async function handleSubmit(e) {
    e.preventDefault();
    setSaving(true); // disables the button, so a double click cannot save twice
    setMessage("");
    try {
      let { res, data } = await send(false);
      // 409 means the amount is more than the balance
      if (res.status === 409) {
        const extra = money(Number(amount) - Number(row.balance));
        if (!window.confirm(`This is ${extra} more than the balance. Keep it as an advance?`)) return;
        ({ res, data } = await send(true));
      }
      if (!res.ok) return setMessage("Not saved. Check the amount and date.");
      onSaved();
    } catch {
      setMessage("Could not reach the backend. Check the list before trying again.");
    } finally {
      setSaving(false);
    }
  }

  return (
    <form onSubmit={handleSubmit}>
      <h2>Payment for {row.invoice}</h2>
      <label>
        Amount
        <input type="number" min="0.01" step="0.01" required autoFocus
          value={amount} onChange={(e) => setAmount(e.target.value)} />
      </label>
      <label>
        Date
        <input type="date" required max={today()}
          value={paidOn} onChange={(e) => setPaidOn(e.target.value)} />
      </label>
      <button disabled={saving}>{saving ? "Saving…" : "Save payment"}</button>
      <button type="button" onClick={onCancel}>Cancel</button>
      {message && <p role="alert">{message}</p>}
    </form>
  );
}

export default function App() {
  const [loggedIn, setLoggedIn] = useState(() => !!sessionStorage.getItem("token"));
  return loggedIn ? <Dashboard /> : <Login onLogin={() => setLoggedIn(true)} />;
}

function Dashboard() {
  const [rows, setRows] = useState(null);
  const [error, setError] = useState("");
  const [selected, setSelected] = useState(null); // invoice being paid
  const [noteRow, setNoteRow] = useState(null); // invoice whose notes are open

  const [tab, setTab] = useState("list");
  const [totals, setTotals] = useState(null);

  function loadRows() {
    api(`${API}/dashboard`)
      .then((res) => (res.ok ? res.json() : null))
      .then(setTotals)
      .catch(() => setTotals(null));
    api(`${API}/follow-ups`)
      .then((res) => {
        if (!res.ok) throw new Error();
        return res.json();
      })
      .then(setRows)
      .catch(() =>
        setError("Could not load the list. Check that the backend is running, then refresh.")
      );
  }

  // Runs once when the page opens
  useEffect(loadRows, []);

  return (
    <>
      <header>
        <strong>Payment Follow-up</strong>
        <nav>
          <button aria-pressed={tab === "list"} onClick={() => setTab("list")}>Follow-ups</button>
          <button aria-pressed={tab === "add"} onClick={() => setTab("add")}>Add new</button>
          <button
            onClick={() => {
              sessionStorage.removeItem("token");
              window.location.reload();
            }}
          >
            Log out
          </button>
        </nav>
      </header>
      <main>
      {tab === "add" && (
        <>
          <h1>Add new</h1>
          <AddForms onSaved={loadRows} />
        </>
      )}
      {tab === "list" && (
        <>
      <h1>Who to follow up</h1>
      {totals && (
        <dl>
          <div><dt>Total pending</dt><dd>{money(totals.pending)}</dd></div>
          <div><dt>Overdue</dt><dd>{money(totals.overdue)}</dd></div>
          <div className={totals.broken ? "alert" : ""}><dt>Broken promises</dt><dd>{totals.broken}</dd></div>
        </dl>
      )}
      {error && <p role="alert">{error}</p>}
      {!error && !rows && <p>Loading…</p>}
      {rows && rows.length === 0 && <p>No overdue invoices.</p>}
      {rows && rows.length > 0 && (
        <>
          <div className="scroll">
            <table>
              <thead>
                <tr>
                  <th>Customer</th>
                  <th>Invoice</th>
                  <th className="num">Balance</th>
                  <th className="num">Days late</th>
                  <th>Promise</th>
                  <th>Action</th>
                </tr>
              </thead>
              <tbody>
                {rows.map((r) => (
                  <tr key={r.invoice} className={r.promise === "Broken" ? "broken" : ""}>
                    <td>
                      {r.customer}
                      <small>{r.phone}</small>
                    </td>
                    <td>{r.invoice}</td>
                    <td className="num">{money(r.balance)}</td>
                    <td className="num">{r.days_overdue}</td>
                    <td className="promise">{r.promise}</td>
                    <td>
                      <button onClick={() => setSelected(r)}>Record payment</button>{" "}
                      <button onClick={() => setNoteRow(r)}>Notes</button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </>
      )}
      {selected && (
        <PaymentForm
          key={selected.id}
          row={selected}
          onCancel={() => setSelected(null)}
          onSaved={() => {
            setSelected(null);
            loadRows();
          }}
        />
      )}
      {noteRow && (
        <Notes
          key={noteRow.id}
          row={noteRow}
          onSaved={loadRows}
          onClose={() => setNoteRow(null)}
        />
      )}
        </>
      )}
      </main>
    </>
  );
}