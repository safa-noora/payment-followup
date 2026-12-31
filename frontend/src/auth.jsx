import { useState } from "react";

const API = import.meta.env.VITE_API_URL || "http://127.0.0.1:8000";

// Like fetch, but sends the login token with every request
export async function api(url, options = {}) {
  const res = await fetch(url, {
    ...options,
    headers: { ...options.headers, Authorization: `Bearer ${sessionStorage.getItem("token")}` },
  });
  if (res.status === 401) {
    sessionStorage.removeItem("token");
    window.location.reload(); // back to the login screen
  }
  return res;
}

export function Login({ onLogin }) {
  const [message, setMessage] = useState("");

  async function handleSubmit(e) {
    e.preventDefault();
    const body = Object.fromEntries(new FormData(e.target));
    setMessage("");
    try {
      const res = await fetch(`${API}/login`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(body),
      });
      if (!res.ok) return setMessage("Wrong username or password.");
      sessionStorage.setItem("token", (await res.json()).token);
      onLogin();
    } catch {
      setMessage("Could not reach the backend.");
    }
  }

  return (
    <main>
      <h1>Payment Follow-up</h1>
      <form onSubmit={handleSubmit}>
        <label>Username<input name="username" required autoFocus /></label>
        <label>Password<input name="password" type="password" required /></label>
        <button>Log in</button>
        {message && <p role="alert">{message}</p>}
      </form>
    </main>
  );
}