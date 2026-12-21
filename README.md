# Unlisted Shares website

A static website (plain HTML + JSON) that lists unlisted shares and updates itself daily.

## How it works
- `scripts/scrape.py` reads every page of https://unlistedzone.com/shares and writes `data/shares.json`.
- `.github/workflows/update.yml` runs that script every day at 09:00 IST and commits the new data.
- `index.html` loads `data/shares.json` and shows a searchable, filterable, sortable list.

## Setup (about 5 minutes)
1. Create a new GitHub repository and upload all files in this folder, keeping the folder structure.
2. Repo **Settings > Pages**: Source = "Deploy from a branch", Branch = `main`, folder `/ (root)`. Save.
3. Repo **Actions** tab > "Update unlisted shares" > **Run workflow** once, to pull the full list now.
   (If it asks, go to Settings > Actions > General > Workflow permissions and choose "Read and write".)
4. Your site opens at `https://<your-username>.github.io/<repo-name>/`.

## Note
The included `data/shares.json` is only a 6-share sample. The first workflow run replaces it with the full list.
