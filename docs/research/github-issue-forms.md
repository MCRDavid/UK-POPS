# GitHub issue forms: opening a form from a link

Read on 13 December 2026 (WebFetch returned stored copies; docs.github.com cannot be
reached from the cloud session directly).

- "Creating an issue",
  https://docs.github.com/en/issues/tracking-your-work-with-issues/using-issues/creating-an-issue
  (stored copy dated 9 November 2026): issues can be opened with URL query parameters;
  `template` names a file in an `ISSUE_TEMPLATE` folder in the root, `docs/` or `.github/`;
  `title` and `labels` are supported; query parameters can also "fill custom text fields
  that you have defined in issue form templates". Wrong permissions or a bad URL give 404;
  a URL that is too long gives 414.
- "Syntax for GitHub's form schema",
  https://docs.github.com/en/communities/using-templates-to-encourage-useful-issues-and-pull-requests/syntax-for-githubs-form-schema
  (stored copy dated 28 October 2026): a field's `id` "is the canonical identifier for the
  field in URL query parameter prefills". No example URL is given.

What this project uses (pipeline/build_site.py):

    https://github.com/MCRDavid/UK-POPS/issues/new?template=correction.yml&space=<page URL>&title=Correction%3A%20<name>

`space` is the id of the Correction form's first field. Needs checking in a browser the
first time a space page links to it, as the docs give no example of a filled field.

Labels `correction`, `suggestion` and `privacy` were created through the GitHub API on
13 December 2026. Private vulnerability reporting answered `{"enabled":true}` from
`repos/MCRDavid/UK-POPS/private-vulnerability-reporting` the same day.
