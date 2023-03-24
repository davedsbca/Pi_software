# Custom overlay

A custom overlay spi0-3cs.dtbo needs to be installed to /boot/overlays.
Compile on a Pi from ./overlay/spi0-3cs.dts source file using the command

dtc -@ -I dts -O dtb -o spi0-3cs.dtbo spi0-3cs.dts

The resultant dts file should be copied to the project-level deploy directory for Bolt configuration.

# Manual Installation Instructions

## As ```root```,

1\. Create the following directory structure, owner ```eng```, group ```eng```:

```
 /lco/
 |---bin/
 |---etc/
 |---log/
 |---state/
 |---www/
```

## As user ```eng```,

2\. Copy ```.../Pi_software/services/backplane/*.py``` to ```/lco/bin```

3\. ```cd``` to ```/lco/bin```, create a Python 3 virtual environment ```venv```, activate it and then ```pip install``` the file ```requirements.txt``` from the ```.../Pi_software/services/backplane/``` directory

```
 eng@raspberrypi:/lco/bin $ python -m venv venv
 eng@raspberrypi:/lco/bin $ . venv/bin/activate
 (venv) eng@raspberrypi:/lco/bin $ pip install -r .../Pi_software/services/backplane/requirements.txt
```

4\. Copy ```.../Pi_software/services/backplane/www/*``` to ```/lco/www```

5\. Create a text file ```/lco/etc/uwsgi.ini``` with the following contents:

```
 [uwsgi]
 shared-socket = :80
 http = =0
 uid = eng
 gid = eng
 wsgi-file = webapi.py
 callable = app
 enable-threads
 lazy
 disable-logging
 check-static = /lco/www
 static-index = index.html
 offload-threads = 3
```

## As ```root```,

6\. Create a text file ```/etc/systemd/system/lco-webapi.service``` with the following contents:

```
 [Unit]
 Description=LCO RPi WebAPI Service
 After=network.target
 
 [Service]
 WorkingDirectory=/lco/bin
 Environment=LOGLEVEL=INFO
 ExecStart=/lco/bin/venv/bin/uwsgi --ini /lco/etc/uwsgi.ini
 Restart=always
 
 [Install]
 WantedBy=multi-user.target
```

7\. Create a text file ```/etc/rsyslog.d/10-uwsgi.conf``` with the following contents:

```
 $template Undecorated,"%msg:2:$%\n"
 if $programname == 'uwsgi' then {
         /lco/log/uwsgi.log;Undecorated
         stop
 }
```

8\. Edit the file ```/etc/logrotate.d/rsyslog``` and add the line
```
 /lco/log/uwsgi.log
```
beneath the line
```
 /var/log/syslog
```

9\. Run the command ```systemctl enable lco-webapi``` to start the service on boot

10\. Reboot
