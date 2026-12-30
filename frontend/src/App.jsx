import { useEffect, useState } from "react";

const API = "http://127.0.0.1:8000";
const money = (n) => Number(n).toLocaleString("en-IN");

export default function App() {
  const [rows, setRows] = useState(null);
  const [error, setError] = useState("");

  // Runs once when the page opens
  useEffect(() => {
    fetch(`${API}/follow-ups`)
      .then((res) => {
        if (!res.ok) throw new Error();
        return res.json();
      })
      .then(setRows)
      .catch(() =>
        setError("Could not load the list. Check that the backend is running, then refresh.")
      );
  }, []);

  const total = (rows || []).reduce((sum, r) => sum + Number(r.balance), 0);

  return (
    <main>
      <h1>Who to follow up</h1>
      {error && <p role="alert">{error}</p>}
      {!error && !rows && <p>Loading…</p>}
      {rows && rows.length === 0 && <p>No overdue invoices.</p>}
      {rows && rows.length > 0 && (
        <>
          <p>
            <strong>{money(total)}</strong> overdue
          </p>
          <div className="scroll">
            <table>
              <thead>
                <tr>
                  <th>Customer</th>
                  <th>Invoice</th>
                  <th className="num">Balance</th>
                  <th className="num">Days late</th>
                  <th>Promise</th>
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
                    <td>{r.promise}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </>
      )}
    </main>
  );
}
