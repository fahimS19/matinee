import { useState, type FormEvent } from "react";
import { login, register } from "../api";
import { ErrorBox } from "../components/ErrorBox";
import { hrefs } from "../route";
import type { Session } from "../session";

type Props = { next: string | null; onLogin: (session: Session, next: string | null) => void };

export function LoginPage({ next, onLogin }: Props) {
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<unknown>(null);
  const [busy, setBusy] = useState(false);

  async function onSubmit(event: FormEvent) {
    event.preventDefault();
    setBusy(true);
    setError(null);
    try {
      onLogin(await login(email, password), next);
    } catch (err) {
      setError(err);
      setBusy(false);
    }
  }

  return (
    <section className="narrow">
      <h1>Log in</h1>
      {error !== null && <ErrorBox error={error} />}
      <form onSubmit={onSubmit}>
        <label>
          Email
          <input type="email" required autoComplete="email" value={email} onChange={(e) => setEmail(e.target.value)} />
        </label>
        <label>
          Password
          <input type="password" required autoComplete="current-password" value={password} onChange={(e) => setPassword(e.target.value)} />
        </label>
        <button className="primary" type="submit" disabled={busy}>
          Log in
        </button>
      </form>
      <p>
        New here? <a href={hrefs.register(next)}>Create an account</a>
      </p>
    </section>
  );
}

export function RegisterPage({ next, onLogin }: Props) {
  const [name, setName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<unknown>(null);
  const [busy, setBusy] = useState(false);

  async function onSubmit(event: FormEvent) {
    event.preventDefault();
    setBusy(true);
    setError(null);
    try {
      await register(email, password, name);
      // Registering returns no token, so log in straight away.
      onLogin(await login(email, password), next);
    } catch (err) {
      setError(err);
      setBusy(false);
    }
  }

  return (
    <section className="narrow">
      <h1>Create an account</h1>
      {error !== null && <ErrorBox error={error} />}
      <form onSubmit={onSubmit}>
        <label>
          Name
          <input required maxLength={100} autoComplete="name" value={name} onChange={(e) => setName(e.target.value)} />
        </label>
        <label>
          Email
          <input type="email" required autoComplete="email" value={email} onChange={(e) => setEmail(e.target.value)} />
        </label>
        <label>
          Password (at least 8 characters)
          <input type="password" required minLength={8} autoComplete="new-password" value={password} onChange={(e) => setPassword(e.target.value)} />
        </label>
        <button className="primary" type="submit" disabled={busy}>
          Create account
        </button>
      </form>
      <p>
        Already registered? <a href={hrefs.login(next)}>Log in</a>
      </p>
    </section>
  );
}
