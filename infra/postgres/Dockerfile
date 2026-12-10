FROM postgres:17-alpine
# Source the init script rather than executing a host-mounted file. This also
# avoids executable-permission differences on Docker Desktop shared folders.
COPY --chmod=0644 init.sh /docker-entrypoint-initdb.d/01-services.sh
