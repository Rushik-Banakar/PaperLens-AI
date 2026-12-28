# Putting the demo online for free

The online demo runs on two free plans, without payment details.

| Part | Where | Limits of the free plan |
|---|---|---|
| Website and backend | Vercel (Hobby, only for personal projects), as two projects | 2 GB memory, 1 processor, 4 hours of computing a month |
| Database | Neon | 1 GB, sleeps after 5 minutes without visitors |

Reading a new PDF needs up to 3 GB of memory, so the parser and the worker do not run online. The demo comes with three papers that were read before, and visitors cannot add others.

```text
visitor -> website at Vercel -> backend at Vercel -> database at Neon
                (adds PROXY_SECRET)     |
                                        -> Groq (AI)
```

## 1. Database

1. Create a project at [neon.com](https://neon.com): PostgreSQL **16**, region **AWS Asia Pacific 1 (Singapore)**.
2. Press **Connect** and copy the connection string.
3. Start Docker Desktop. In the project folder, run this and paste the string when it asks:

   ```powershell
   powershell -ExecutionPolicy Bypass -File scripts\prepare-online-database.ps1
   ```

   It creates the tables, the limited user of the app and the demo papers. Then it guides you through the next two steps and puts the settings for each of them in your clipboard. Leave the window open.

## 2. Backend

1. At [vercel.com](https://vercel.com), import the GitHub repository. Name the project, for example `paperlens-api`, and set **Root Directory** to `backend`.
2. Open **Environment Variables**, click the first **Key** field and press Ctrl+V. All settings appear. Press **Deploy**.
3. `https://<address of the backend>/api/v1/health` must show `"database": "up"`. Type the address into the window of step 1.

## 3. Website

1. Import the same repository a second time. Use the name you typed in step 1, and set **Root Directory** to `apps/web`.
2. Paste the settings the same way and press **Deploy**.
3. If Vercel gave the website another address, change `WEB_ORIGINS` in the backend project to it and redeploy the backend.

## Change the demo papers

They come from the file `storage\demo.zip`, which is not in Git. To make it from an account on your computer:

```powershell
docker compose run --rm -v "${PWD}\storage:/out" --user root migrator python -m app.demo.data export <email> /out/demo.zip
```

Then run the script of step 1 with `-OnlyPapers`. Only use papers whose license allows it, such as CC BY, and name them in `apps/web/lib/demo.ts`.

## How the demo is protected

- **Every visitor gets an own guest account** with a copy of the papers. After a day it is deleted, as soon as somebody starts a new demo. The database lets nobody read the rows of others.
- **Limits:** at most 100 guests at a time (the oldest one makes room for a new one, so nobody is refused), 30 demos per internet connection each day, 12 AI calls per guest, and the free daily limit of Groq for all together. Without payment details nothing can cost money: if a free limit is used up, the demo stops for a while.
- **`PROXY_SECRET`:** the backend only answers requests that came through the website. So the visitor's address, which the limits need, cannot be faked. The database only stores a keyed hash of it.
- Nobody can register, sign in with a password or add papers.
