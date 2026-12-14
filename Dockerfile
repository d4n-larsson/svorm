# The tracker as a container image: the static svorm binary alone, run as nobody, serving port 18480.
# The release workflow builds it for each architecture from build/image/ARCH/svorm (ARCH as Docker
# names it: amd64, arm64, riscv64) and publishes it as ghcr.io/d4n-larsson/svorm.
FROM scratch
ARG TARGETARCH
COPY build/image/${TARGETARCH}/svorm /svorm
USER 65534:65534
EXPOSE 18480
ENTRYPOINT ["/svorm"]
CMD ["tracker"]
LABEL org.opencontainers.image.source="https://github.com/d4n-larsson/svorm" \
      org.opencontainers.image.description="svorm, peer-to-peer file sharing: the tracker"
