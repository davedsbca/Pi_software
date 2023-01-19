# Pi_software
Software for RPi boards

# Deploy

To deploy:
* On Pi controller
  * Install Raspberry Pi OS Lite to Pi controller
    * Enable ssh 
    * Add eng account
    * Set local timezone to UTC and keyboard to US
    * Find IP address assigned to Pi, e.g. 172.16.4.22
* On build server
  * Install puppet-bolt
  * ssh-copy-id eng@172.16.4.22
  * cd deploy
  * bolt command run @pisetup.bolt --targets eng@172.16.4.22
