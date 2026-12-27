FROM golang@sha256:3b4a11519ad929d1e1d261a12cff056f0c85b735253d7d861346b9c6f8b36437 AS build

ENV CGO_ENABLED=0 \
    GOBIN=/out \
    GOTOOLCHAIN=local \
    GOMAXPROCS=4

# Compilation depuis les sources officielles de MinIO.
RUN go install -p 4 \
    github.com/minio/minio@RELEASE.2025-10-15T17-29-55Z

# Client d'administration du stockage objet.
RUN go install -p 4 \
    github.com/minio/mc@RELEASE.2025-08-13T08-35-41Z

FROM python:3.12-slim-bookworm@sha256:44cf1793efa7c7a476bb0f2cff81443f4a072c90c1cb127e2924933daa3e8c64

COPY --from=build /out/minio /usr/local/bin/minio
COPY --from=build /out/mc /usr/local/bin/mc

RUN groupadd -g 10001 smartlife \
    && useradd -u 10001 -g smartlife -m smartlife \
    && mkdir -p /data \
    && chown smartlife:smartlife /data

ENV HOME=/home/smartlife

USER smartlife

EXPOSE 9000 9001

ENTRYPOINT ["/usr/local/bin/minio"]
CMD ["server", "/data", "--console-address", ":9001"]
