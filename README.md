# tesseract-ocr

Minimal HTTP wrapper around the `tesseract` CLI binary (`python:3-alpine` +
`tesseract-ocr` + official Dutch `tessdata_best` language model), isolated as
its own lightweight internal container service.

Pushed to GHCR as `ghcr.io/grmt/tesseract-ocr:latest`.

## Upstream versions

The `Dockerfile` pins every upstream input:

- the `python:3-alpine` digest;
- `TESSERACT_VERSION`, Alpine's `tesseract-ocr` package;
- `TESSDATA_BEST_COMMIT`, the `tessdata_best` commit of `nld.traineddata`.

[`upstream.yml`](.github/workflows/upstream.yml) runs
[`bin/check-upstream`](bin/check-upstream) daily. When upstream has moved, it
opens (or updates) one pull request, `chore/upstream-versions`, that moves the
pins, after a test build of them passed. Merging that pull request rebuilds and
pushes the image ([`build.yml`](.github/workflows/build.yml)). So every
upstream change is a commit, and nothing changes in the image without one.

Dependabot watches only the GitHub Actions the workflows use.

GitHub disables a scheduled workflow after 60 days without repo activity. The
notice then means nothing was merged for 60 days; re-enable with
`gh workflow enable "Upstream versions" -R grmt/tesseract-ocr`.
