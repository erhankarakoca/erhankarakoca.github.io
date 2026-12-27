# erhankarakoca.github.io

The source of <https://erhankarakoca.github.io>. You write posts and lists as plain text files,
[Jekyll](https://jekyllrb.com) turns them into web pages, and GitHub publishes the pages when you push to `main`.

Run every command below from this folder.

## Set up a computer (once)

On a Mac with [Homebrew](https://brew.sh):

```sh
brew install ruby@3.3 python@3.12
export PATH=/opt/homebrew/opt/ruby@3.3/bin:$PATH
```

The `export PATH=...` line lasts until you close the terminal. Type it again in a new one, or add it to `~/.zshrc`.

Jekyll, kept inside this folder:

```sh
bundle config set --local path vendor/bundle
bundle install
```

Python, for the photo tool and the tests:

```sh
/opt/homebrew/opt/python@3.12/bin/python3.12 -m venv .venv
.venv/bin/pip install -r requirements-dev.txt
.venv/bin/playwright install chromium
```

The check that refuses a commit with a photo whose data says where it was taken. Every copy of this folder needs this
once; without it, nothing looks at your photos before a commit:

```sh
git config core.hooksPath tools/hooks
```

**If `bundle install` fails while compiling `eventmachine`**, the Command Line Tools' C++ headers are
incomplete. Point the compiler at the SDK's copy and try again:

```sh
CPLUS_INCLUDE_PATH=/Library/Developer/CommandLineTools/SDKs/MacOSX.sdk/usr/include/c++/v1 bundle install
```

## Preview on your computer

```sh
bundle exec jekyll serve
```

Open <http://127.0.0.1:4000>. Save a file, wait a second and reload the page. Changes to `_config.yml` need a
restart. Press Ctrl-C to stop.

## Add a post

Create `_posts/2026-12-20-my-first-post.md`. The name is the date, then a short name in lower case with hyphens,
which becomes the address: `/blog/2026/my-first-post/`.

The file starts with its "front matter", between two `---` lines, followed by the text in
[Markdown](https://kramdown.gettalong.org/quickref.html):

```markdown
---
title: "Channel estimation: a first note"
description: "One line on what the post is about."
topics: [Wireless, Machine learning]
math: true
---
The first paragraph.

## A section

`##` headings make the "On this page" list.
```

Only `title` is required. Put it in quotes: a colon would otherwise break the front matter, and the build would stop
and name the file and the line.

`description` is one line of plain text, without equations. It is shown in the list and under the title, and it is
what link previews and the RSS feed show. Without it, those two take the first paragraph as you typed it.

**Use a short name only once a year.** With two posts called `notes` in 2026, one replaces the other without a word.

**A post dated in the future stays hidden** until the site is built on or after that day. GitHub does not rebuild
by itself: on the day, push something or run the workflow again (see [Publish](#publish)). To preview it before
then, use `bundle exec jekyll serve --future`.

**Hidden on the site is not private.** The repository is public, so once you push a future-dated post, anyone can
read its source on GitHub. Keep unfinished posts in `_drafts/` instead (make the folder, and leave the date out of
the file name, for example `_drafts/my-first-post.md`). Git ignores that folder, so it stays on this computer and
your pushes do not back it up. Preview drafts with `bundle exec jekyll serve --drafts`. When one is ready, move it
into `_posts/` and put the date in its name. This covers the text only: a draft's pictures in `assets/img/` are
published with your next push, so keep them elsewhere until the post is ready.

### Equations

Add `math: true` to the front matter and write LaTeX between **two** dollar signs, both inside a sentence and on
a line of its own. A single `$` is not maths.

```markdown
The channel matrix $$\mathbf{H}$$ sits in the sentence.

$$y = Hx + n$$
```

Leave an empty line above and below an equation that has its own line. Two things go wrong silently:

- A `|` inside a sentence can turn the whole line into a table. Write `$$\lvert h \rvert^2$$`, not `$$|h|^2$$`.
- `{{` and `{%` mean something to Jekyll, which removes them. Put a space between: `{ {` instead of `{{`.

### Code

Fence it with three backticks and name the language, which gives colours and a label:

````markdown
```python
import numpy as np
```
````

### A figure with a caption

Put the picture in `assets/img/` and write this HTML in the post, with empty lines around it. (The folder `earth` in there
belongs to the globes on Home and Research; leave it as it is. Its pictures are made from NASA's; `SOURCES.txt` in it
says which.)

```html
<figure>
  <div class="fig"><img src="/assets/img/my-plot.png" alt=""></div>
  <figcaption><b>Figure 1.</b> What the figure shows.</figcaption>
</figure>
```

Use JPEG, PNG, WebP or SVG. A photo from a phone or camera must first go through the steps in
[Add one picture](#add-one-picture).

## Add one picture

For a photo in a post, or the one on About. A phone JPEG can be refused even after you remove its location
yourself, so let the photo tool make a clean, web-sized copy. Replace `~/Pictures/IMG_1234.jpg` with your photo
(JPEG, PNG or WebP) and `me` with the name you want:

```sh
tmp=$(mktemp -d) && mkdir "$tmp/in" &&
cp ~/Pictures/IMG_1234.jpg "$tmp/in/me.jpg" &&
.venv/bin/python tools/prepare_photos.py "$tmp/in" --site-root "$tmp" \
    --album one --title one --place one --date 2026-01 &&
mkdir -p assets/img && cp "$tmp/assets/photos/one/me.jpg" assets/img/
```

The result is `assets/img/me.jpg`. The album options only satisfy the tool: nothing is added to your Photos page.
The working copies stay in a temporary folder outside this one, which macOS clears by itself.

## Add a book

Edit `_data/books.yml`. For your first book, delete the `[]` at the bottom, then add one block per book:

```yaml
- year: 2026
  title: "A Book Title"
  author: "Author Name"
  status: read
  month: Jun
  note: "One short line of your own."
```

`year`, `title` and `author` are required. `status` is `reading` or `read`. `month` (`Jan` to `Dec`) and `note`
are optional. A book without a year, or with another status, is not shown.

## Add a photo album

**Never put original photos anywhere in this folder, and never commit them.** They record where they were taken,
the repository is public, and git keeps old versions even after you delete a file.

Keep the originals elsewhere, for example in `~/Pictures/istanbul`, and run:

```sh
.venv/bin/python tools/prepare_photos.py ~/Pictures/istanbul --album istanbul \
    --title "Istanbul" --place "Istanbul, Türkiye" --date 2026-11
```

The photo tool needs `.venv/bin/python`, because it uses libraries installed in `.venv`. The two check scripts
below run with any `python3` (3.9 or newer).

This writes web-sized copies without location data to `assets/photos/istanbul/` and lists them in
`_data/albums.yml`. It takes JPEG, PNG and WebP files; iPhone HEIC files are skipped, so export them as JPEG
first. Folders inside the folder are skipped too. Run it again with the same `--album` to add more photos (title,
place and date are then not needed). A photo with the name of one already in the album is skipped, because cameras
reuse names: rename it first if it is a different photo.

In `_data/albums.yml` you may add a `caption:` to a photo, reorder photos or remove them. A photo removed from
the list stays in `assets/photos/` (and on the site) until you delete both copies there, the one in `thumb/` too.
Deleting them takes it off the site, but it stays in the repository's public git history.

## Check for locations

**Whatever you push is public at once**, before GitHub checks anything. If a check then fails, the site does not
change, but the file is already readable in the repository, and deleting it in a later commit is not enough: it
stays in the history. So the check that protects you is the one before the commit. The commit hook only works
where you switched it on, and it does not cover automatic merge commits or files uploaded through github.com.

The hook checks what you commit. To run the checks by hand:

```sh
python3 tools/check_photos.py assets
```

No output means everything passed. Otherwise each refused file is listed with the reason: a GPS position, the name of
a city or street in its data, or something the check does not know.

`check_photos.py` checks pictures (JPEG, PNG and WebP). **It accepts PDFs without scanning them**, so look
inside a PDF's pictures yourself before adding it. It also does not look inside SVG or other text files that it
recognises by their ending, and it cannot tell what a photo *shows*.

## Run the tests

```sh
.venv/bin/pytest
```

They build the site and open it in a headless browser, which takes about five minutes. They work on temporary
copies, so your posts and photos are not touched. With `SITE_BROWSER=chrome` in front they use the Google Chrome of
your computer instead of the browser that Playwright downloads. For a quick run without the browser tests:

```sh
.venv/bin/pytest --ignore=tests/browser
```

## Publish

**Whatever you push is public at once**, even if a check then fails, and deleting it in a later commit does not
remove it from the history. GitHub may also publish a `.github.io` repository by itself on the first push, without
the checks here. So finish About and pass the checks before the repository gets anything.

Keep notes and other private files out of this folder. If one has to stay here, list it in `.gitignore`, because
`git add -A` takes everything else, and under `exclude:` in `_config.yml`, so that it is not built into the site.

### The first time

1. Switch on the check before commits. It is off until you do this, once in each copy of this folder. The second command
   shows the setting: it should answer `tools/hooks`.

```sh
git config core.hooksPath tools/hooks
git config core.hooksPath
```

2. Fill in `about.html`. Every line that waits for your words is a whole element, so you can fill it in or delete the
   line. Write your text in place of `<span class="ph">…</span>`, and give each contact link its real address in place of
   `href="#"`; an email address is written `href="mailto:…"`. To add or remove a degree, copy or delete everything from
   `<div class="row">` to the `</div>` exactly below it. The photo beside your text is
   `assets/img/me.jpg`, shown whole. For another one, make a new `me.jpg` with [Add one picture](#add-one-picture); to
   have none, delete the line that starts with `<div class="photo"`.

3. Check. The last three commands print nothing when all is well. `check_publish.py` names every page that still has a
   placeholder, and files and folders next to the site's own that would become public with it, such as notes: at the top,
   and in `about/`, `photos/`, `reading/` and `research/`. It does not look inside `assets/`, and in `blog/` only for
   placeholders: everything you put there is public.

```sh
bundle exec jekyll build
python3 tools/check_publish.py _site
python3 tools/check_photos.py assets
python3 tools/check_photos.py _site
```

4. Commit. Read the list that `git status` prints before you go on: everything on it will be public.

```sh
git add -A
git status
```

```sh
git commit -m "Fill in About"
```

5. On GitHub, create the public repository `erhankarakoca.github.io`, empty (no README, licence or `.gitignore`),
   or the first push is rejected. Under **Settings → Pages**, set **Source** to **GitHub Actions**. If GitHub does
   not offer that while the repository is empty, do it right after the next step.

6. Connect this folder to the repository and push:

```sh
git remote add origin https://github.com/erhankarakoca/erhankarakoca.github.io.git
git push -u origin main
```

7. Look at **Settings → Pages** again and confirm that **Source** still says **GitHub Actions**. If you set it only
   now, or the first run failed because of it, open the **Actions** tab, choose the workflow and press
   **Run workflow**.

### After that

Commit your changes on `main` and push. Read the list that `git status` prints before you go on: everything on it will
be public.

```sh
git add -A
git status
```

```sh
git commit -m "Add a post"
git push
```

The workflow in `.github/workflows/pages.yml` checks the pictures, builds the site, checks the pictures again and looks
for placeholders and for files next to the site's own, then publishes. Follow it on the repository's **Actions**
tab. If a check fails, the public site stays as it was, and the log of the failed step says why.
