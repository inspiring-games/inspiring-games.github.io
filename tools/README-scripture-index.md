# Scripture index database

`scrape_scripture_index.py` reads the scripture indexes of both volumes of the Watch Tower Publications Index on WOL and writes one merged, de-duplicated file per Bible book to `data/scripture-index/01.json` ... `66.json`. The "Scripture index" page loads the file of the selected book.

| Volume | WOL documents (Genesis ... Revelation) |
|---|---|
| 1 = Index 1986-2026 | 1200270001 ... 1200270066 |
| 2 = Index 1930-1985 | 1200020001 ... 1200020066 |

## Running it
The script finds the project folder by itself.

    python3 tools/scrape_scripture_index.py selftest             # checks the parser, no internet needed
    python3 tools/scrape_scripture_index.py probe --vol 1 --book 1
    python3 tools/scrape_scripture_index.py scrape --books 1     # Genesis, both volumes
    python3 tools/scrape_scripture_index.py scrape               # everything: 132 pages, about 5 minutes

**Run `probe` first.** It prints the first paragraphs of the page as the script sees them and what it parsed. If it says NOTHING FOUND, the page markup differs from what the script expects; send me the output.

- Downloaded pages are kept in `.wol-cache/scripture-index/`, so a run that stops continues where it left off, and `build` re-merges without any internet access.
- One request every 2 seconds (`--delay`). Please read WOL's terms of use before running it.
- `--vol 1` or `--vol 2` fetches only one volume. The merge uses whatever is in the cache.

## File format
One verse per line; key `"chapter:verse"`:

    "1:1": [["ijwbq articles", [["82","1.0.0"],["125","1.0.2"],["173","1.0.4"]]],
            ["it-1", [["526-527","1.0.15"],["667","1.0.19"]]],
            ["gu", [["8-9", null]]]]

- A group is a publication symbol with its pages or articles, in the order of the index. Volume 1 groups come first, then volume 2.
- The same publication in both volumes becomes one group; the same page or article appears once (a link is kept when one of the copies has it).
- `"volume.paragraph.item"` is the article link: `https://wol.jw.org/en/wol/pc/r1/lp-e/<1200270000 or 1200020000 + book>/<paragraph>/<item>`. WOL redirects it to the article.
- `null` means the index gives the reference without a link (the publication is not in WOL).
- Verse ranges in the index (`1:1-5`) are stored on every verse of the range. Labels the script cannot read are listed as notes at the end of each book.

The sample `01.json` that comes with the page holds six verses of Genesis (1:1, 1:2, 1:3, 1:20, 2:17, 7:11) from both volumes. Running `scrape` replaces it.

## One-time patch
`python3 tools/add_scriptureindex_page.py` adds the "Scripture index" button to the other pages, the page name to `data/bible.json` and, if you installed it, to the last-page memory. Running it again does nothing.
