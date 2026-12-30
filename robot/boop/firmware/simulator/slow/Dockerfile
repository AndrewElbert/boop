# The simulator of Boop's chip, with a door for plugins
#
# Through it slow.c looks at every step and at the memory. Espressif builds theirs without that door, so this one is made from their source, the same version as in ../../tools/Dockerfile. It takes about ten minutes, once.
# qemu.patch: with two repairs their own library for sound runs on it, too, so ../ear.py can try his real ear. It stopped at the first function with eight numbers, and two steps on the way to 1/x and
# 1/sqrt(x) were missing. They are exact here, on the chip they are a first guess that the next steps make better.
FROM debian:stable-slim AS build
RUN apt-get update && apt-get install -y --no-install-recommends ca-certificates git gcc g++ make ninja-build pkg-config python3 python3-venv python3-setuptools flex bison bzip2 xz-utils \
    libglib2.0-dev libpixman-1-dev libgcrypt20-dev libslirp-dev libfdt-dev zlib1g-dev
RUN git clone -q --depth 1 -b esp-develop-9.2.2-20260417 https://github.com/espressif/qemu.git /qemu
WORKDIR /qemu
COPY qemu.patch /
RUN git apply /qemu.patch
RUN ./configure --target-list=xtensa-softmmu --prefix=/opt/qemu --enable-plugins --enable-gcrypt --enable-slirp --enable-pixman --disable-werror --disable-docs --disable-tools \
    --disable-guest-agent --disable-sdl --disable-gtk --disable-vnc --disable-opengl --disable-curses --disable-capstone --disable-user --without-default-features --enable-tcg --enable-system --enable-fdt=system > /configure.log 2>&1 || { tail -40 /configure.log; exit 1; }
RUN ninja -C build -j ${JOBS:-4} > /build.log 2>&1 || { tail -60 /build.log; exit 1; }
RUN ninja -C build install > /dev/null
COPY slow.c /slow.c
RUN gcc -shared -fPIC -O3 -Wall -I/qemu/include/qemu $(pkg-config --cflags glib-2.0) /slow.c -o /opt/slow.so

FROM debian:stable-slim
RUN apt-get update && apt-get install -y --no-install-recommends libgcrypt20 libglib2.0-0t64 libpixman-1-0 libslirp0 libfdt1 zlib1g && rm -rf /var/lib/apt/lists/*
COPY --from=build /opt /opt
ENV PATH=/opt/qemu/bin:$PATH
