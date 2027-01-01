# Build from the repository root; CI resolves PYTHON_BASE to an immutable digest.
ARG PYTHON_BASE=ubuntu:24.04
FROM ${PYTHON_BASE}
ARG PYTHON_BASE
ARG SOURCE_REVISION
# Apply available upgrades from the signed, configured stable/security repos.
# No package stripping, distribution mixing, insecure source or scanner override.
RUN apt-get -o APT::Update::Error-Mode=any update \
    && DEBIAN_FRONTEND=noninteractive apt-get -y --no-install-recommends upgrade \
    && DEBIAN_FRONTEND=noninteractive apt-get -y --no-install-recommends install python3.12 python3.12-venv ca-certificates \
    && apt-get check \
    && rm -rf /var/lib/apt/lists/*
RUN python3.12 -m venv /opt/geophos-venv
ENV PATH=/opt/geophos-venv/bin:$PATH
WORKDIR /app
COPY workers/python/requirements-runtime-py312.lock /app/requirements-runtime.lock
COPY engine/kernel/python/requirements.txt /app/engine-requirements.txt
RUN python -c 'import re,sys; assert re.fullmatch("[0-9a-f]{40}",sys.argv[1]), "Supply the exact source commit"' "$SOURCE_REVISION" \
    && python -m pip install --no-cache-dir --only-binary=:all: pip==25.0.1 \
    && python -m pip install --no-cache-dir --only-binary=:all: -r requirements-runtime.lock -r engine-requirements.txt \
    && python -m pip check \
    && printf '%s\n' "$SOURCE_REVISION" > /app/release-revision.txt \
    && groupadd --system --gid 10001 geophos \
    && useradd --system --uid 10001 --gid 10001 --create-home geophos
COPY engine/kernel/python/geophos_engine ./geophos_engine
COPY workers/python/worker ./worker
COPY workers/python/runtime_qualification.py ./runtime_qualification.py
ENV PYTHONPATH=/app PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 \
    MPLBACKEND=Agg MPLCONFIGDIR=/tmp/geophos-mpl OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 \
    GEO_RELEASE_REVISION=${SOURCE_REVISION} HEALTH_PORT=8080
LABEL org.opencontainers.image.revision=${SOURCE_REVISION} \
      org.opencontainers.image.base.name=${PYTHON_BASE} \
      org.geophos.runtime.profile=ubuntu24-candidate
USER 10001:10001
EXPOSE 8080
CMD ["python", "-m", "worker.main"]
