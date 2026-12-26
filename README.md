# iCloud Shared Albums widget for Tesserae

Photo carousel from a public [iCloud Shared Album](https://support.apple.com/guide/photos/share-photos-mac-pht43e0d6c7f/mac) link, rendered full-bleed onto an e-ink panel. For [Tesserae](https://github.com/dmellok/tesserae), the e-ink dashboard companion.

## How it works

1. Open the album in Photos (Mac, iPad, iPhone, or icloud.com).
2. Turn on the album's public link (**Public Website** on older shared albums).
3. Copy the share link, or just its token, and paste it into the widget's cell options. Accepted:
   - `https://photos.icloud.com/shared/album/<token>/` (current shared albums)
   - `https://share.icloud.com/photos/<token>` and `https://www.icloud.com/photos/#<token>`
   - `https://www.icloud.com/sharedalbum/#<token>` (older shared albums)
   - a bare token; the widget works out which kind of album it is.

No API key or Apple ID needed. Each photo uses the smallest of Apple's JPEG sizes (with the owner's edits) that covers the cell it is drawn in, so an e-paper tag gets the 2048 px JPEG and a 4K screen a bigger one; videos are skipped.

The widget uses Apple's undocumented endpoints, the same ones icloud.com uses for people without an Apple ID:

- Current shared albums are CloudKit shares. The widget resolves the token (`records/resolve`), which returns a short-lived anonymous access token, lists the album's photos (`records/query`, paged), and refreshes Apple's 15-minute download links with `records/lookup` when they run out.
- Older shared albums use the "sharedstreams" API (`webstream`, `webasseturls`), stable for ~10 years.

The photo list is cached for 6 hours, so new photos show up within that time.

The orientation filter defaults to **Any**. With **Auto**, when the dashboard is on both portrait and landscape frames, each frame gets photos the shape of the cell on that frame (plus square ones), and otherwise any photo shows. **Match the frame** always does this. If the album has no photo of that shape, the whole album is used. On the Lineups page each frame lists only the photos it is shown. Auto needs a Tesserae server newer than 0.514.0; on 0.514.0 and older it behaves as Any.

**Split view** under **Orientation filter** keeps the random draw from the
whole album. In a wide cell a portrait can be paired with a different
portrait side by side; in a tall cell two landscapes stack. A square or
matching photo, a square cell or a draw with no suitable partner shows
one photo. Sequential mode and photos pinned in Lineups always stay single.

Under **More options**, **Gap between pair** sets the space in pixels
(0 to 100, default 2; at most half the cell along the split). Set it to 0
for no gap. **Divider colour** can be Background, White or Black.
Each pane uses the chosen scale, including **Fit with blurred background**.
The caption describes the first photo. If one photo fails to load, the
other takes the whole cell.

On the Lineups page the widget lists the album's photos (from the cached list, with small previews), so the arrows step through them and *Show chosen* pins one through the **Pinned photo** option; a pinned photo never moves the sequential position. The widget declares `"lineups": {"pin_option": "pinned_asset", "noun": "photos", "draw": true}`. For CloudKit albums a preview is left out once Apple's 15-minute link has run out.

## Install

Settings → Widgets → Browse community widgets → Install.

## Folders shipped

- `picture_apple_album`

## Tests

The tests run against a checkout of Tesserae `main`: copy `picture_apple_album` into its `plugins/` folder (a copy, not a symlink: the widget takes its id from its folder name) and run `python -m pytest plugins/picture_apple_album/tests` from the checkout root. They never touch the network; the CloudKit tests use recorded, sanitised responses in `tests/fixtures`. To also run against a real public album:

```sh
APPLE_ALBUM_LIVE_TOKEN='https://photos.icloud.com/shared/album/<token>/' python -m pytest plugins/picture_apple_album/tests -k live
```

To check Split view in the dashboard editor, set **Selection** to **Random**
and try a portrait-only album with two different photos in an 800 × 480
cell, then a landscape-only album in a 480 × 800 cell. Try a zero gap,
then a white or black divider and the blurred scale. Pin one photo in
Lineups and check it fills the cell on its own.

## License


AGPL-3.0-or-later. See [LICENSE](LICENSE).

