# Changelog

new: new feature /  impr: improvement /  fix: bug fix

## Unreleased

- impr: package is now typed (`py.typed`), with more precise public api types

## v0.12.0 — 2026-11-19

- impr: drop support for python 3.9 (minimum is now python 3.10)
- impr: upgrade dependencies (uv.lock)

## v0.11.2 - 2026-11-10

- fix: retrieving loans, reservations or item info no longer fails completely
  when a single item has no cover image or an unexpected date; only that field
  is left empty
- impr: cli: more robust handling of missing parameters and error reporting
- impr: upgrade dependencies (uv.lock)

## v0.11.1 - 2026-09-14

- impr: handle login error where redirection doesn't happen
- impr: raise PrivacyStatementRequiresApprovalError instead of AuthenticationError
- impr: various refactors and documentation improvements
- impr: upgrade dependencies (uv.lock)

## v0.11.0 - 2026-04-25

- fix: IncompatibleSourceError: KeyError: 'region' for some libraries which
  return different memberships api response
- impr: small code tweaks related to regexes and exception handling

## v0.10.5 - 2026-02-18

- impr: drop support for python 3.8, to be able to use urllib3>=2.6.3

## v0.10.4 - 2026-02-13

- impr: add python 3.14 support to testing matrix
- impr: upgrade dependencies (uv.lock)

## v0.10.3 - 2026-01-05

- new: add get_item_info() to retrieve additional item information.

## v0.10.2 — 2025-12-25

- impr: upgrade dependencies and make minimum versions explicit
- impr: throw IncompatibleSourceError if memberships api returns unexpected json
- impr: populate response body when IncompatibleSourceError is raised

## v0.10.1 - 2025-12-19

- fix: adapt to breaking changes in memberships api, which resulted in
  get_accounts() being broken
- impr: various code refactors

## v0.10.0 - 2025-12-01

This release contains only technical changes. There is no new or changed
user-facing functionality.

- new: remove mechanize library dependency (use requests lib instead)
- fix: parser return type hint set to Any instead of None
- fix: invalid response signature when mocking extend_loans() call

## v0.9.0 - 2025-11-15

- fix: adapt to breaking changes in extend loans page, which resulted in
  extend_loans() and extend_loans_by_ids() being broken
- impr: [breaking] return all loans in extending loans response for
  extend_loans() and extend_loans_by_ids()
- impr: various documentation improvements (readme and code)

## v0.8.1 - 2025-07-16

- impr: handle accounts which report being in error

## v0.8.0 - 2025-07-12

- fix: adapt to breaking changes in accounts page

## v0.7.4 - 2025-04-27

- fix: reservations (holds) have a new html layout, title and url was broken

## v0.7.3 - 2025-02-06

- impr: register mijnbib as a cli script upon install
- impr: add --version keyword argument to mijnbib script
- impr: switch to uv as package manager

## v0.7.2 - 2025-01-31

- fix: remove pip dependency added to v0.7.1 package on pypi.org

## v0.7.1 - 2025-01-31

- fix: support both old and new extend loan UI, to return extend loan info

## v0.7.0 - 2025-01-25

- impr: [breaking] re-add support for optional city parameter;
        when used might return extra loan extension information
- fix: IncompatibleSourceError on changed user interface for extending loan

## v0.6.0 - 2024-07-05

- impr: [breaking] remove support for city parameter
- impr: various improvements (documentation, linting, black->ruff, refactoring)

## v0.5.6 - 2024-03-09

- fix: broken login (oauth)

## v0.5.5 - 2024-03-05

- fix: broken login (form) because of change at site.
  Note: alternative oauth login still broken.
- impr: raise TemporarySiteError at oauth login when 5xx (part 3)

## v0.5.4 - 2024-02-21

- impr: improve extensibility of oauth login handler

## v0.5.3 - 2024-02-13

- impr: error handling during login now can raise TemporarySiteError

## v0.5.2 - 2024-02-11

- impr: error handling for non-existing account id

## v0.5.1 - 2024-01-11

- impr: extra logging info for login validation warning

## v0.5.0 - 2024-01-07

- impr: speed up form and oauth login calls
- impr: add timeout for all URL calls
- impr: set user-agent for all URL calls
- impr: code cleanup & refactoring

## v0.4.0 - 2024-01-02

- new: experimental login via OAuth (optional)
- new: city parameter to create MijnBibliotheek object is now optional
- impr: set some log messages at INFO level, and improve log level printing

## v0.3.0 - 2023-12-27

- new: rename base exception to MijnbibError
- impr: general internal improvements

## v0.2.0 - 2023-12-20

- new: Add extend_by_ids method
- new: Add 'Makefile all' target
- impr: refactor file organization
- impr: error handling (including rename and cleanup of custom errors)

## v0.1.0 - 2023-12-17

- new: Add 'Makefile publish' target
- new: Use mijnbib.ini file for storing credentials
- impr: Add account id to loan class
- impr: Documentation improvements

## v0.0.1 - 2023-12-08

- Initial version
