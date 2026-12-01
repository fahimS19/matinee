# frontend

Customer UI: browse movies, pick seats, pay, see bookings. React + Vite + TypeScript. In containers it will be served as static files by `nginx-unprivileged` on port 8080, and nginx will answer `/healthz`. That's why there is no health or metrics code here.

**Status:** skeleton. One placeholder page titled "Matinee".

## Environment variables

None yet. (The API base path is `/api/...` on the same host, through the gateway.)

## Layout

```
index.html        page shell, <title>Matinee</title>
src/main.tsx      mounts <App /> into #root
src/App.tsx       placeholder page
src/App.test.tsx  Vitest: renders App to HTML and checks the title
vite.config.ts    Vite (and Vitest) config with the React plugin
```

## Run, test, lint, build (PowerShell, from `services/frontend`)

```powershell
npm ci
```
```powershell
npm run dev
```
Open the URL Vite prints (http://localhost:5173). Stop with **Ctrl+C**.

```powershell
npm test
```
```powershell
npm run lint
```
```powershell
npm run build
```
`build` type-checks, then writes the static site to `dist/`.
