# We use Debian unstable because we need a glib version which has this commit:
#
#    commit 32b226d1b1e23e7f45d874c0147b9d3ab89e2747
#    Author: Simon McVittie <smcv@collabora.com>
#    Date:   Sun Jul 24 13:36:50 2022 +0100
#
#    gdbus: Allow cross-namespace connections to Linux session and system buses
#    [...]
#
# ... to be able to connect to the bus without having the same UID as GDM
# inside the VM.
# That commit is not in Debian Bullseye or Ubuntu 24.10, but it will be in 25.04.
FROM debian:unstable

# Run the prepare-container.sh script which speeds up apt and makes
# sure unnecessary files are not installed.
COPY prepare-container.sh /prepare-container.sh
RUN touch /.use-eatmydata
RUN /prepare-container.sh

# Install dependencies
RUN apt-get install -y python3 python3-gi gir1.2-atspi-2.0
