# Security policy

UK-POPS is a personal, experimental, non-commercial project run by one hobbyist. Security
reports are welcome and are handled on a best-effort basis.

## Reporting a vulnerability

Please report security problems **privately**, not in a public issue:

1. Open the repository's **Security and quality** tab (called **Security** on older pages).
2. Choose **Report a vulnerability**.
3. Describe the problem, how to reproduce it and what it could affect.

This uses GitHub's private vulnerability reporting, so only you and the maintainer can see
the report. It needs a GitHub account.

If you cannot see **Report a vulnerability**, open a public issue with the "Something else"
form, titled "Private security contact needed", with no details of the problem, and the
maintainer will set up a private route.

Please use the same private route if you find a key, token, password or personal data
(for example, the name of a private individual) published in this repository or on the
site by mistake.

## What to expect

- An acknowledgement, usually within 14 days. This is a hobby project, so response times
  are not guaranteed.
- Updates while the problem is looked into, and credit in the fix if you would like it.
- There is no bug bounty.

## Supported versions

Only the latest version on the `main` branch, and the site built from it, is supported.

## Scope

In scope:

- this repository's code, GitHub Actions workflows and configuration;
- the published website and its data files;
- anything that exposes a secret or personal data.

Out of scope:

- councils' planning systems and other websites the project links to (please report those
  to their owners);
- GitHub, OpenFreeMap and other services the project uses (please report those to them);
- reports from automated scanners that do not show a real impact;
- denial of service, spam and social engineering.

## Good-faith research

Please act in good faith: avoid harming anyone's privacy, do not disrupt any service, only
look at the data you need to show the problem, and allow reasonable time for a fix before
telling anyone else. If you follow these guidelines, the maintainer will not complain about
your research to anyone.

## How the project protects itself

- No keys, tokens or passwords are needed or stored in the repository.
- GitHub Actions are pinned to full commit SHAs, and workflows ask for read-only access
  except the job that deploys the site.
- Dependabot opens update pull requests after a 7-day cooldown; security updates are not
  delayed. CI checks the locked dependencies against known vulnerabilities.
- A secret scanner runs in CI on every file, and before each commit for anyone who has
  installed the pre-commit hooks.
- The website has no accounts, no cookies, no tracking, no storage on your device and no
  scripts from other hosts. Text from data is always shown as text, never as markup.
