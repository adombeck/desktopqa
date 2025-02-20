## Prepare test VM

* Install Ubuntu via Multipass
* Customize to include the distro-test service

## Outdated

1. Disable authentication on the a11y bus, to allow us to connect from the host machine.

```bash
sudo set -i 's/  <auth>EXTERNAL</auth>/  <!--auth>EXTERNAL</auth-->/g' /usr/share/defaults/at-spi2/accessibility.conf
``` 

2. Reboot the VM.

