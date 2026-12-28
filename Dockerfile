# Deliberately not python:slim/full or a docling-serve-style image: this
# service exists to isolate exactly one lightweight OCR engine, kept small
# and separate from the WordPress runtime on purpose (see ocr_server.py) --
# tesseract-ocr + Dutch language data is ~27MB installed, vs. multiple GB
# for a PyTorch/EasyOCR-based alternative.
#
# Every upstream input is pinned below. bin/check-upstream (run daily by
# .github/workflows/upstream.yml) moves the pins and opens a pull request
# when upstream changes; merging it rebuilds the image
# (.github/workflows/build.yml). Don't edit the three pins by hand unless
# you mean to: the next check puts them back to upstream's newest.
FROM python:3-alpine@sha256:13776e2caf0d34b5e76aedb7cec8682d4912b694e2cfda15ec7391124c1d211b

# Alpine's tesseract-ocr package, from the base image's Alpine branch.
# Alpine keeps only the newest build of a package, so an old pin stops
# building once a new one is out; the check moves it the same day.
ARG TESSERACT_VERSION=5.5.5-r0
# Commit of github.com/tesseract-ocr/tessdata_best that nld.traineddata
# comes from.
ARG TESSDATA_BEST_COMMIT=9ddc24e750eec0994223a9edc3fcb434a2244f3b

# The Alpine package bundles the "fast" (LSTM-lite, lower-accuracy) nld
# model. Swap in the official "best" model instead (~8.5MB, still tiny) --
# on a real scanned page the fast model produced garbage where Document AI
# got clean text; best is the difference between usable and not.
# GNU wget (from apk, ahead of busybox's on PATH) retries: GitHub's raw
# downloads now and then answer with a 5xx or 429.
RUN apk add --no-cache "tesseract-ocr=${TESSERACT_VERSION}" \
      "tesseract-ocr-data-nld=${TESSERACT_VERSION}" wget && \
    wget -q --tries=5 --waitretry=10 --retry-connrefused \
      --retry-on-http-error=429,500,502,503,504 \
      -O /usr/share/tessdata/nld.traineddata \
      "https://github.com/tesseract-ocr/tessdata_best/raw/${TESSDATA_BEST_COMMIT}/nld.traineddata"

COPY ocr_server.py /app/ocr_server.py
WORKDIR /app

EXPOSE 8080
CMD ["python3", "ocr_server.py"]
