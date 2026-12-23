# erhankarakoca.github.io

The source of <https://erhankarakoca.github.io>. You write posts and lists as plain text files,
[Jekyll](https://jekyllrb.com) turns them into web pages, and GitHub publishes the pages when you push to `main`.

Run every command below from this folder.

## Set up a computer (once)

On a Mac with [Homebrew](https://brew.sh):

```sh
brew install ruby@3.3 python@3.12
export PATH=/opt/homebrew/opt/ruby@3.3/bin:$PATH

# Jekyll, kept inside this folder
bundle config set --local path vendor/bundle
bundle install

# Python, for the photo tool and the tests
/opt/homebrew/opt/python@3.12/bin/python3.12 -m venv .venv
.venv/bin/pip install -r requirements-dev.txt
.venv/bin/playwright install chromium

# refuse commits that contain a photo with a location
git config core.hooksPath tools/hooks
```

The `export PATH=...` line lasts until you close the terminal. Type it again in a new one, or add it to `~/.zshrc`.
The last command matters on every fresh clone: without it nothing checks your photos before a commit.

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
summary: "One line on what the post is about."
topics: [Wireless, Machine learning]
math: true
---
The first paragraph.

## A section

`##` headings make the "On this page" list.
```

Only `title` is required. Put it in quotes, because a colon would otherwise break the front matter.

**A post dated in the future stays hidden** until the site is built on or after that day. GitHub does not rebuild
by itself: on the day, push something or run the workflow again (see [Publish](#publish)). To preview it before
then, use `bundle exec jekyll serve --future`.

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

Put the picture in `assets/img/` and write this HTML in the post, with empty lines around it:

```html
<figure>
  <div class="fig"><img src="/assets/img/my-plot.png" alt=""></div>
  <figcaption><b>Figure 1.</b> What the figure shows.</figcaption>
</figure>
```

Use JPEG, PNG, WebP or SVG. A photo straight from a phone carries its location and the commit will be refused:
put photos in an album instead, or remove the location first.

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
first. Run it again with the same `--album` to add more photos (title, place and date are then not needed).

In `_data/albums.yml` you may add a `caption:` to a photo, reorder photos or remove them. A photo removed from
the list stays in `assets/photos/` (and public) until you delete both copies there, the one in `thumb/` too.

## Check for locations

The commit hook runs this for you on what you commit. To run the checks by hand:

```sh
python3 tools/check_photos.py assets
```

No output means everything passed. Otherwise each refused file is listed with the reason.

`check_photos.py` checks pictures (JPEG, PNG and WebP). **It accepts PDFs without scanning them**, so look
inside a PDF's pictures yourself before adding it. It also does not look inside SVG or other text files that it
recognises by their ending, and it cannot tell what a photo *shows*.

## Run the tests

```sh
.venv/bin/pytest
```

They build the site and open it in a headless browser, which takes about three minutes. They work on temporary
copies, so your posts and photos are not touched. For a quick run without the browser tests:

```sh
.venv/bin/pytest --ignore=tests/browser
```

## Publish

Once, on GitHub: create the public repository `erhankarakoca.github.io`, then under **Settings → Pages** set
**Source** to **GitHub Actions**. Create the repository empty (no README, licence or `.gitignore`), or the first
push is rejected. Then connect this folder to it and push `main` for the first time:

```sh
git remote add origin https://github.com/erhankarakoca/erhankarakoca.github.io.git
git push -u origin main
```

After that, publishing is committing your changes on `main` and pushing:

```sh
git add -A
git status          # read the list before committing
git commit -m "Add a post"
git push
```

The workflow in `.github/workflows/pages.yml` checks the pictures, builds the site, checks it again and
publishes it. You can follow it, or run it again with **Run workflow**, on the repository's **Actions** tab. If
a check fails, the public site stays as it was, and the log of the failed step says why.

**The first deploy fails on purpose while the About page has placeholders.** Replace every
`<span class="ph">…</span>` in `about.html` with your own text (or remove the line) and give each contact link its
real address in place of `href="#"` (or remove the link). For the "EK" circle, either delete the whole
`<div class="photo" …>…</div>` line, or replace it with your picture, saved without location data in `assets/img/`:

```html
<div class="photo"><img src="/assets/img/me.jpg" alt="" style="width:100%;height:100%;border-radius:50%;object-fit:cover"></div>
```

The check looks for all three. Then check:

```sh
bundle exec jekyll build
python3 tools/check_publish.py _site
```
