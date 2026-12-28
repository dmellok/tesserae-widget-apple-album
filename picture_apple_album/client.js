// picture_apple_album, one signed photo or a pair from an Apple Shared Album.
//
// The Scale option maps onto object-fit, like the other picture widgets.
// The shared .is-bleed rule defaults the <img> to cover, so every mode
// (including the "fill" default) is set inline here so the dropdown
// actually does something. "Fit with blurred background" paints a
// blurred, cover-scaled copy of the same image behind the contained one.

function escapeHtml(s) {
  return String(s ?? "").replace(/[&<>"']/g, (c) => ({
    "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;",
  }[c]));
}

const OBJECT_FIT = {
  fit: "contain",
  fill: "cover",
  stretch: "fill",
  blurred: "contain",
};

const DIVIDER_COLOURS = new Map([
  ["background", "var(--surface-sunken)"],
  ["white", "#fff"],
  ["black", "#000"],
]);

function fmtDate(iso) {
  if (typeof iso !== "string" || !iso) return "";
  // Apple gives ISO "2024-05-12T13:45:00.123Z", slice to date only.
  return iso.slice(0, 10);
}

export default function render(shadow, ctx) {
  const data = ctx?.data ?? {};
  const opts = ctx?.cell?.options || {};
  const showCaption = opts.show_caption === true; // default false, pictures are the point
  const scale = OBJECT_FIT[String(opts.scale || "fill")] ? String(opts.scale || "fill") : "fill";
  const objectFit = OBJECT_FIT[scale];
  const css = `<link rel="stylesheet" href="/static/style/spectra-widgets.css">`;

  if (data.error) {
    shadow.innerHTML = `
      ${css}
      <div class="w" data-widget="picture_apple_album">
        <div class="w-title"><i class="ph-bold ph-warning-circle"></i><h3>Album</h3></div>
        <div class="w-body"><p class="u-muted">${escapeHtml(data.error)}</p></div>
      </div>`;
    return;
  }

  if (!data.url) {
    shadow.innerHTML = `
      ${css}
      <div class="w is-bleed" data-widget="picture_apple_album">
        <div class="bleed-empty">No photos.</div>
      </div>`;
    return;
  }

  const captionBits = [];
  if (showCaption) {
    if (data.date) captionBits.push(fmtDate(data.date));
    if (data.owner) captionBits.push(data.owner);
    if (data.count) captionBits.push(`${data.count} photos`);
  }

  const paired = ["row", "column"].includes(data.pair_layout) && data.pair_mate_url;
  const row = data.pair_layout !== "column";
  const gap = Math.min(100, Math.max(0, Number(data.pair_gap ?? opts.pair_gap ?? 2) || 0));
  const divider = DIVIDER_COLOURS.get(opts.pair_divider) ?? DIVIDER_COLOURS.get("background");
  const tile = (url) => {
    const src = escapeHtml(url);
    return `<div class="aa-tile">
      ${scale === "blurred" ? `<img class="aa-backdrop" src="${src}" alt="" aria-hidden="true" style="object-fit:cover;filter:blur(18px);transform:scale(1.1);">` : ""}
      <img class="aa-photo" src="${src}" alt="" style="object-fit:${objectFit};">
    </div>`;
  };

  shadow.innerHTML = `
    ${css}
    <style>
      .aa-tiles { position: absolute; inset: 0; display: flex; flex-direction: ${row ? "row" : "column"}; }
      .aa-tiles:has(.aa-tile + .aa-tile) {
        --pair-gap: min(calc(${gap}px / var(--c-zoom, 1)), 50%);
        gap: var(--pair-gap);
      }
      .aa-tiles:has(.aa-tile + .aa-tile)::after {
        content: "";
        position: absolute;
        inset: 0;
        margin: auto;
        width: ${row ? "var(--pair-gap)" : "100%"};
        height: ${row ? "100%" : "var(--pair-gap)"};
        background: ${divider};
        pointer-events: none;
      }
      .aa-tile { position: relative; flex: 1; min-width: 0; min-height: 0; overflow: hidden; }
      .aa-photo { position: relative; width: 100%; height: 100%; display: block; }
      .aa-backdrop {
        position: absolute; inset: 0; width: 100%; height: 100%;
      }
    </style>
    <div class="w is-bleed" data-widget="picture_apple_album" data-scale="${scale}" style="overflow:hidden;">
      <div class="aa-tiles">
        ${tile(data.url)}
        ${paired ? tile(data.pair_mate_url) : ""}
      </div>
      ${captionBits.length
        ? `<div class="img-overlay"><span class="sub">${escapeHtml(captionBits.join(" · "))}</span></div>`
        : ""}
    </div>`;

  if (paired) {
    const tiles = shadow.querySelector(".aa-tiles");
    const primary = tiles.firstElementChild;
    const caption = shadow.querySelector(".img-overlay");
    for (const failed of [...tiles.children]) {
      const photo = failed.querySelector(".aa-photo");
      const removeFailed = () => {
        if (!shadow.contains(failed)) return;
        failed.remove();
        if (failed === primary) caption?.remove();
        if (!tiles.childElementCount) {
          tiles.outerHTML = '<div class="bleed-empty">No photos.</div>';
        }
      };
      photo.addEventListener("error", removeFailed, { once: true });
      if (photo.complete && !photo.naturalWidth) removeFailed();
    }
  }
}
