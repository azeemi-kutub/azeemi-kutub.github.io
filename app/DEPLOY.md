# عظیمی کتب: building and publishing the app

The app is a website (React + Vite PWA) that installs on phones. Everything it
serves, including the app, the chapter text and the chapter MP3s, is hosted free on **Cloudflare**
as static files ("Workers static assets", which replaced Cloudflare Pages). A tiny
worker (`worker/index.ts`) runs only for `/audio/*`. It adds the byte-range support that
audio seeking and iPhone playback need, which Cloudflare's static hosting lacks.
The Android APK is made from the live website with **PWABuilder**.

**Live site:** https://app.azeemikutub.workers.dev
**Install page:** https://app.azeemikutub.workers.dev/install

## Daily commands (run inside `app/`)

| Command | What it does |
|---|---|
| `npm run dev` | Collects finished books and runs the app at http://localhost:5173. Phones on the same Wi-Fi can open the "Network" address it prints. |
| `npm run build` | Builds the full site into `dist/`, with every finished book, its text and its audio. |
| `npm run preview` | Serves `dist/` locally to test the real build (offline mode included). |
| `npm run deploy` | Builds and uploads to Cloudflare (only new or changed files are sent). |

The app shows only books whose `audiobooks/<id>/DONE` file exists. As the queue
finishes books, run `npm run deploy` again, and only new or changed files are uploaded.

## One-time setup (already done)

1. Free Cloudflare account, then `npx wrangler login` in `app/`.
2. `wrangler.jsonc` describes the site. `npm run deploy` publishes it.

Free-plan limits that matter: up to 20,000 files (the full library is roughly
6,500) and 25 MB per file. Static files are free with no bandwidth limit. The audio
worker allows 100,000 requests a day on the free plan, far more than this app needs.
A custom domain (about $10 a year) can be attached later in the Cloudflare dashboard.

## Android APK (free, made once)

1. After the site is live, open https://www.pwabuilder.com and enter the site URL.
2. Choose **Package for stores, then Android**. Keep the package ID it suggests
   (e.g. `dev.pages.azeemi_kutub.twa`), set the app name to `عظیمی کتب`, and download.
3. The zip contains:
   - `app-release-signed.apk`: rename it to `azeemi-kutub.apk` and put it in
     `app/public/`. The install page shows the download button automatically once
     this file exists.
   - `assetlinks.json`: put it at `app/public/.well-known/assetlinks.json`. Without it
     the app shows a browser address bar at the top.
   - `signing.keystore` and `signing-key-info.txt`: **keep both somewhere safe and
     private** (not in the website and not in git). An updated APK that installs over
     the old one needs the same key.
4. Run `npm run deploy` again.

The APK opens the live website, so new books and fixes reach installed apps
automatically. A new APK is needed only to change the app's name or icon.

## iPhone

iPhones can't install APKs. iPhone users open the install page in Safari and
follow the picture steps there (Share, then Add to Home Screen). The installed app works the same,
offline downloads included.

## Changing the app's name or colours

- Name: `src/config.ts` (also used by the install page and the app manifest), and
  the `<title>` / `apple-mobile-web-app-title` in `index.html` and `install.html`.
- Icons: `public/icons/` (made with Nastaliq "ع"; regenerate the PNGs at the same sizes).
- Colours: the variables at the top of `src/styles.css`.
