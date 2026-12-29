# The simulator of Boop's chip (Espressif's QEMU). Their build for Intel Macs is broken, so it runs in a small Linux box.
FROM debian:stable-slim
RUN apt-get update && apt-get install -y --no-install-recommends xz-utils libgcrypt20 libglib2.0-0t64 libpixman-1-0 libsdl2-2.0-0 libslirp0 zlib1g && rm -rf /var/lib/apt/lists/*
COPY qemu.tar.xz /tmp/
RUN tar -xf /tmp/qemu.tar.xz -C /opt && rm /tmp/qemu.tar.xz
ENV PATH=/opt/qemu/bin:$PATH
