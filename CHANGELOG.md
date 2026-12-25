# Changelog

The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and the
versions follow [Semantic Versioning](https://semver.org/).

## [Unreleased]

## [0.6.0] - 2026-12-25

### Removed

- The memory tools (`write_memory`, `read_memory`, `list_memories`, `edit_memory`,
  `delete_memory`). AI agents can keep notes in files themselves.
- The project tools (`create_project`, `activate_project`, `list_projects`,
  `get_current_config`). Their only effect was to choose where the memories are kept.
- The copy of each converted paper in `.semantic_scholar_mcp/memories`, `memory_path` in
  the answer of `get_paper_fulltext`, and the settings
  `PDF_PROCESSING__ENABLE_MEMORY_CAPTURE` and `PDF_PROCESSING__MEMORY_DIR`. Files that
  exist already are left as they are.

## [0.5.0] - 2026-12-23

### Security

- The memory tools accepted a name such as `../../notes`, so they could read, change and
  delete Markdown files outside the directory of the memories. They refuse such a name.
- The dashboard, which has no password, listened on every network interface when it was
  turned on. It listens on `127.0.0.1`, and `DASHBOARD__HOST` changes that.

### Changed

- Tools refuse the arguments they do not know. They used to ignore them.
- `publication_types` and `fields_of_study` accept only the values that the Semantic
  Scholar API documents. For others the API returns no papers and no error.
- `total` is `null` when the API does not count the results.
- `bulk_search_papers` says how many papers match in `total`.

### Removed

- `sort` of `search_papers`, `offset` of `search_snippets` and `limit` of
  `autocomplete_query`. The API has never had them.

### Fixed

- `search_papers` ignored `fields_of_study` and `fields`, and returned the previous
  answer when only `year` changed.
- `bulk_search_papers` with `open_access_pdf=false` returned open access papers only.
- `search_papers_with_embeddings` failed with every filter.
- Answers contained values that the API did not return, such as `citation_count: 0` for
  every author and `is_influential: false` for every citation.
- `has_more` was false for citations, references, authors and author papers even when
  more followed.
- `fields=["citationCount"]` returned an empty answer.
- A wrong argument took seconds and hid the reason.
- `get_paper_fulltext` failed for a paper whose TL;DR has no text.
- `read_memory` answered `success: true` for a memory that does not exist.
- The dashboard never showed its statistics and its log, and did not count the calls of
  an agent.
- The server did not start on Python 3.10 with the newest pymupdf4llm
  ([#44](https://github.com/hy20191108/semantic-scholar-mcp/pull/44), by @haruyuki-oda).

## [0.4.1] - 2026-11-21

### Fixed

- The server did not start with mcp 2.0.

[Unreleased]: https://github.com/hy20191108/semantic-scholar-mcp/compare/v0.6.0...HEAD
[0.6.0]: https://github.com/hy20191108/semantic-scholar-mcp/compare/v0.5.0...v0.6.0
[0.5.0]: https://github.com/hy20191108/semantic-scholar-mcp/compare/v0.4.1...v0.5.0
[0.4.1]: https://github.com/hy20191108/semantic-scholar-mcp/releases/tag/v0.4.1
