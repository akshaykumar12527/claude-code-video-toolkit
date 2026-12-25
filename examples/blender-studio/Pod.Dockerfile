# syntax=docker/dockerfile:1
# Hash from https://download.blender.org/release/Blender5.3/blender-5.3.0.sha256
FROM scratch AS archive
ADD --checksum=sha256:dacb8264197a3f7fda6001285a5a506fc97ee943881261c2c3bd63c882f22e05 https://download.blender.org/release/Blender5.3/blender-5.3.0-linux-x64.tar.xz /blender.tar.xz


FROM ubuntu:24.04
RUN apt-get update && DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends \
    openssh-server xz-utils libgl1 libegl1 libx11-6 libxi6 libxrender1 libxfixes3 libxkbcommon0 \
    libxxf86vm1 libsm6 libxext6 libxrandr2 libxinerama1 libxcursor1 libglib2.0-0t64 libdbus-1-3 \
    && rm -f /etc/ssh/ssh_host_* && mkdir -p /run/sshd /opt/blender
RUN --mount=from=archive,target=/archive tar -xf /archive/blender.tar.xz -C /opt/blender --strip-components=1 \
    && ln -s /opt/blender/blender /usr/local/bin/blender && blender --version
ENV NVIDIA_DRIVER_CAPABILITIES=compute,utility,graphics
CMD ["sh","-ec","test -n \"$PUBLIC_KEY\"; umask 077; mkdir -p /root/.ssh; echo \"$PUBLIC_KEY\" > /root/.ssh/authorized_keys; ssh-keygen -A; exec /usr/sbin/sshd -D -e -o PasswordAuthentication=no -o KbdInteractiveAuthentication=no -o PermitRootLogin=prohibit-password"]
