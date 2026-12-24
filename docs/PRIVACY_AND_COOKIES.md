# Privacy and cookies

General information, not legal advice. Follows OEVM's docs/PRIVACY_AND_COOKIES.md (read
13 December 2026) and blueprint section 8.

## The law in short

See blueprint section 8.1: regulation 6 of PECR as replaced by the Data (Use and Access)
Act 2025, with Schedule A1 (https://www.legislation.gov.uk/uksi/2003/2426/schedule/A1).
The ICO's final guidance on storage and access technologies (29 April 2026, per the
blueprint) must be read before any storage is added. It was not re-read for this file.

## Rules for the site

1. No cookies, `localStorage`, `sessionStorage`, IndexedDB, Cache Storage or service
   workers. Nothing is stored, so no consent banner is needed.
2. No analytics, advertising, tracking pixels, social media embeds, fingerprinting, web
   fonts or scripts from other hosts.
3. OpenFreeMap (`tiles.openfreemap.org`) is the only outside host. Any new outside host
   needs the owner's decision, a check of its cookies and storage, and an update to the
   notice first.
4. Settings live in the page address only. That is the map position
   after the #, and the search, filters and open space after the ?. Searches run in the browser.
5. The person's position is used only after they press "Near me", and only in the page
   (ADR 0015). It is not stored, sent or written in the page address, and from then on the
   address leaves the map's position out.
6. Every page links to the privacy notice.

## How the rules are enforced

- The Content Security Policy in every page allows scripts, styles and fonts from the site
  only, and connections and images also from `https://tiles.openfreemap.org` (nothing
  else in the offline test build).
- `site/assets/js/map.js` sends any map request for another host to a missing address on
  the site (`transformRequest`), and the referrer policy is `strict-origin`.
- `tests/test_site_e2e.py` loads every page in Chromium with every outside host blocked
  and fails on any cookie, any stored item, any service worker or any request to another
  host.
- The same file checks that "Near me" makes no request to another host, stores nothing and
  leaves the address without a position.
- `tests/test_build_site.py` fails if the site's JavaScript or the copied MapLibre files
  mention a storage interface. With MapLibre GL JS 6.22.0 (13 December 2026) they do not.

## What has been checked

- **OpenFreeMap's privacy page**, read 12 December 2026 (stored copy, page dated 11
  December 2026): no cookies or tracking technologies; access logs hold no IP addresses;
  error logs may hold IP addresses and are deleted after 7 days; during a security
  incident IP addresses may be logged for up to 30 days. The notice says all of this.
  The last point is newer than the blueprint's draft notice (section 8.4), so it was added.
- **Cloudflare Network Error Logging**: OEVM's header checks in October 2026 found NEL
  headers on OpenFreeMap's responses. Not re-checked for UK-POPS; the notice and footer
  mention it.
- **GitHub Pages**: GitHub's "What is GitHub Pages?" page (stored copy read 13 December
  2026, retrieved 1 November 2026) says visitors' IP addresses are logged and stored for
  security purposes. **Not yet checked:** whether GitHub Pages sets any cookie on the live
  site. Check with one request after the first deploy and record the result here.

## Notice

The notice is the page `site/templates/pages/privacy.html.j2`. Check every sentence
against the deployed site when anything changes, and update `PRIVACY_UPDATED` in
`pipeline/build_site.py`.
