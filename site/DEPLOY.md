# Deploying the Foreguild site

The site is fully static — `index.html`, `plan.html`, `plan.pdf`, no build
step, no external assets. Any static host works. Both routes below are free
and need **no custom domain**: you get a host subdomain
(`xerses-sesrex.github.io` or `*.pages.dev`).

> **One caveat for route A:** `plan.pdf` is *not* in the GitHub repo — it is
> binary and cannot pass through the connector push used to publish this
> pack. In the local folder (and in route B) the PDF link works. For a
> GitHub-Pages deployment, add `plan.pdf` to the repo's `site/` folder once
> via the GitHub web UI (**Add file → Upload files**) or a normal
> `git push`; until then the "Download the PDF" button 404s on Pages only.

## A. GitHub Pages (from the evidence-pack repo, once it is public)

The site lives in the repo at `site/`. GitHub's classic "deploy from a
branch" publishing only serves the repo root or `/docs`, so for the `site/`
folder use the Actions route:

1. Make the repo public (Settings → General → Danger Zone → Change
   visibility) — Pages on a free account requires a public repo.
2. Repo → **Settings → Pages** → under "Build and deployment", set
   **Source: GitHub Actions**.
3. Repo → **Actions** tab → "New workflow" → choose the **Static HTML**
   starter workflow → in the generated YAML, set the upload path to the
   site folder: `path: 'site'` (the starter default is `'.'`) → commit to
   `main`. The workflow runs on every push to `main` after that.
4. Wait for the "pages build and deployment" run to finish (~1 minute),
   then open:
   **https://xerses-sesrex.github.io/foreguild-evidence-pack/**

Alternative without Actions: copy the contents of `site/` into a `docs/`
folder in the repo, then Settings → Pages → Source: "Deploy from a branch",
Branch: `main`, folder: `/docs`. Same URL.

## B. Cloudflare Pages (direct upload — fastest, PDF included)

1. Go to <https://dash.cloudflare.com> → **Workers & Pages** → **Create**
   → **Pages** → **Upload assets**.
2. Name the project, e.g. `foreguild` → drag in the **contents of this
   `site/` folder** (`index.html`, `plan.html`, `plan.pdf`) or a zip of
   them → **Deploy site**.
3. The site is live at **https://foreguild.pages.dev** (Cloudflare shows
   the exact subdomain; every redeploy also gets a unique preview URL).

CLI equivalent, from this directory:

```bash
npx wrangler pages deploy . --project-name foreguild
```

No custom domain is required on either route; one can be attached later in
the host's settings without changing any file here.
