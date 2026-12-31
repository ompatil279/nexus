FROM python:3.14-slim AS unpack
ADD --checksum=sha256:4de06c59e37080837f9c6c3b40f1eac87c4b8dbf2f693b453de721bbe3354b72 https://conda.anaconda.org/conda-forge/linux-64/minio-server-2025.10.15.17.29.55-ha770c72_1.conda /tmp/minio.conda
COPY unpack.py /tmp/
RUN python /tmp/unpack.py

FROM debian:bookworm-slim
COPY --from=unpack /tmp/minio /usr/local/bin/minio
RUN test -x /lib64/ld-linux-x86-64.so.2 && mkdir -p /data && chown 10001:10001 /data
USER 10001:10001
ENV HOME=/tmp
ENTRYPOINT ["/usr/local/bin/minio"]
