# Pi_software
Software for RPi boards

# Deploy

This project supports multiple hardware platforms and software applications. The chosen configuration is specified as
parameters to the bolt command below. Some hardware options have a single application so the APPLICATION field should be left blank.
Supported options are:
* PTR Filterwheel (HARDWARE=fwptr APPLICATION=)
* 40cm Filterwheel (HARDWARE=R4XBB APPLICATION=fw0m4)
* 1-meter Filterwheel & Shutter (HARDWARE=R4XBB APPLICATION=fw1m0)
* Oxfocus (HARDWARE=R4XBB APPLICATION=oxfocus)
* NRES AGU (HARDWARE=R4XBB APPLICATION=nres-agu)
* Crate Backplane (HARDWARE=backplane APPLICATION=)
* M2 focus controller (HARDWARE=M2 APPLICATION=)
* In addition, the Pi_Software project tag must be specified using the environment variable TAG. 

To deploy:
* On Pi controller
  * Install Raspberry Pi OS Lite to Pi controller
    * Enable ssh 
    * Add eng account
    * Set local timezone to UTC and keyboard to US
    * Find IP address assigned to Pi, e.g. 172.16.4.22
    * Look up the latest tag value under 'Releases' (to the right of this README on GitHub), e.g., 0.11.0
* On build server
  * Install puppet-bolt
  * ssh-copy-id eng@172.16.4.22
  * cd deploy
  * bolt command run @pisetup.bolt --targets eng@172.16.4.22 --env-var TAG=0.12.0 --env-var HARDWARE=M2 --env-var APPLICATION=

# Upgrade

The same script and syntax may be used to repair an installation, upgrade to a new version or change the deployed application.
