## 1. Implementation

- [x] 1.1 Open the log file with restrictive mode and `O_NOFOLLOW`, and create the directory with mode `0o700`.
- [x] 1.2 Write and size the file content with `backslashreplace`.
- [x] 1.3 Escape unencodable characters in the console writer.
- [x] 1.4 Guard the directory listing at start-up (close the stream) and during rotation.

## 2. Tests and documentation

- [x] 2.1 Add unit tests for each scenario.
- [x] 2.2 Update `docs/project.en.md` and `docs/project.es.md`.
