# Disposable public package probe; NOT the GeophysicsOS worker or a release image.
ARG PROBE_BASE=cgr.dev/chainguard/wolfi-base:latest
FROM ${PROBE_BASE}
ARG PROBE_BASE
ARG SOURCE_REVISION
# Use the official signed repository and its configured keys. The three
# libraries are installed deliberately in this disposable probe, not in the
# canonical worker; the package transaction must preserve the base inventory.
RUN apk upgrade --no-cache && apk add --no-cache sqlite-libs libacl1 libmount python-3.12-base ca-certificates
LABEL org.opencontainers.image.revision=${SOURCE_REVISION} \
      org.opencontainers.image.base.name=${PROBE_BASE} \
      org.geophos.runtime.profile=wolfi-vendor-probe
