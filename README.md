# CA Desk Daily, GitHub and Google Sites edition

GitHub fetches the news every morning at about 6:15 am India time, saves the edition and updates the website by itself. Your laptop does not need to be on. Google Sites shows the website.

Everything here is public news. Never put client data in this repository.

## What you get

1. The same app as the laptop version: calendar, editions, due-date article, categories, colours, saved items and search.
2. A Get news and export tab: Excel, CSV and JSON for each edition, and a link to fetch any past date.
3. Every edition is kept as a small file in data/editions. The last 30 days open instantly. Older days load when picked on the calendar.
4. Saved and read marks are kept in each person's own browser.

## One-time setup, about 20 minutes

### Step 1. Create a GitHub account
Go to github.com and sign up with your email. A free account is enough.

### Step 2. Create the repository
1. Click the plus sign at the top right, then New repository.
2. Repository name: ca-desk.
3. Choose Public. Free GitHub Pages needs a public repository.
4. Do not tick Add a README.
5. Click Create repository.

### Step 3. Upload the files
1. On the new repository page, click the link uploading an existing file.
2. Unzip CA-Desk-GitHub.zip on your laptop. Open the ca-desk folder.
3. Select everything inside the ca-desk folder, including the .github folder, and drag it into the browser.
   If you cannot see the .github folder, in File Explorer click View, Show, Hidden items.
4. Wait until all files are listed, then click Commit changes.
5. Check that the repository shows a folder named .github. If it does not, see Troubleshooting, point 1.

### Step 4. Allow the workflow to save editions
1. In the repository, click Settings, then Actions, then General.
2. Under Workflow permissions, choose Read and write permissions. Click Save.

### Step 5. Switch on GitHub Pages
1. Click Settings, then Pages.
2. Under Build and deployment, Source, choose GitHub Actions.

### Step 6. Run it the first time
1. Click the Actions tab. If GitHub asks, click I understand my workflows, go ahead and enable them.
2. Click CA Desk daily on the left.
3. Click Run workflow on the right. Leave the date blank. Click the green Run workflow button.
4. Wait for the green tick, about 3 to 5 minutes.
5. Click Settings, then Pages. Your site address is shown at the top, for example https://yourname.github.io/ca-desk/. Open it.

From now on it runs by itself every morning.

### Step 7. Show it on Google Sites
1. Go to sites.google.com and create a blank site, or open your existing site.
2. On the right, click Pages. Hover over the plus sign and choose Full page embed.
3. Name the page, for example CA Desk.
4. Click Add embed, choose By URL, paste the address from step 6 and click Insert.
5. Click Publish at the top right.

To put it on an existing page instead, click Insert, then Embed, paste the same address, then drag the box corners to full width and a tall height.

## Daily use

1. Open the Google Site, or the GitHub Pages address directly. The latest edition shows first.
2. Tap any date on the calendar to switch edition.
3. Downloads are on the Get news and export tab.

## Fetch a past date or a range

1. On GitHub, open Actions, CA Desk daily, Run workflow.
2. Date: the day as YYYY-MM-DD, for example 2026-11-25.
3. For a range, also fill the end date. Keep a range to about 31 days per run.
4. Tick Rebuild only if the day already has an edition and you want it fetched again.
5. Click Run workflow. Allow about 3 minutes a day.

Very old dates come mainly from Google News. Official listing pages only show recent items.

## Bring your laptop editions across

On the laptop, in this unzipped folder, run once:

```
python site_build.py import-laptop
```

It copies editions from Documents, CA Desk, cadesk.db into data/editions. Then on GitHub open the data/editions folder, click Add file, Upload files, and drag in the new files. Commit. The site rebuilds the next morning, or straight away if you run the workflow.

## Optional settings

1. **AI rewrite.** Settings, Secrets and variables, Actions, New repository secret. Name ANTHROPIC_API_KEY, value your key. The key stays hidden. Delete the secret to switch it off. API usage is billed by Anthropic.
2. **Notified due-date extensions.** Copy due_overrides.example.json to a new file named due_overrides.json at the top of the repository and edit it. On GitHub, use Add file, Create new file.
3. **Sources.** Edit config.json on GitHub. Google News searches, RSS feeds and official pages are listed there. Saving the file rebuilds the site.
4. **Time of the daily run.** Edit .github/workflows/daily.yml, line cron. The time is in UTC. 45 0 means 00:45 UTC, which is 6:15 am India time.

## Troubleshooting

1. **No .github folder after upload.** Click Add file, Create new file. In the name box type .github/workflows/daily.yml. Open daily.yml from the zip in Notepad, copy everything, paste it in, and click Commit changes.
2. **Red cross on a run.** Click the run, then the red step, to read the error. A failed news source is skipped and does not fail the run. A failed Save editions step usually means step 4 was missed.
3. **Site shows old news.** GitHub Pages can take up to 10 minutes to refresh. Press Ctrl and F5.
4. **Scheduled runs stopped.** GitHub pauses schedules on repositories with no activity for 60 days and sends you an email. Open Actions, CA Desk daily, and click Enable workflow.
5. **Google Sites shows a blank box.** Check that the address opens on its own first, then embed it again.

## Folder map

```
.github/workflows/daily.yml   the daily run
site_build.py                 fetch, build the site, import laptop editions
cadesk/                       news fetching and classifying, same as the laptop app
web/index.html                the app page
config.json                   sources and limits
data/editions/                one JSON file per edition, saved by the daily run
tests/                        checks, run with python -m pytest tests
```
