# Manual Installation Instructions

## As ```root```,

1\. Create the following directory structure, owner ```eng```, group ```eng```:

```
 /lco/
 |---bin/
 |---etc/
 |---log/
 |---www/
```

## As user ```eng```,

2\. Copy ```.../Pi_software/services/fwptr/*.py``` to ```/lco/bin```

3\. ```cd``` to ```/lco/bin```, create a Python 3 virtual environment ```venv```, activate it and then ```pip install``` the file ```requirements.txt``` from the ```.../Pi_software/services/fwptr/``` directory

```
 eng@raspberrypi:/lco/bin $ virtualenv -p /usr/bin/python3 venv
 eng@raspberrypi:/lco/bin $ . venv/bin/activate
 (venv) eng@raspberrypi:/lco/bin $ pip install -r .../Pi_software/services/fwptr/requirements.txt
```

4\. Copy ```.../Pi_software/services/fwptr/www/*``` to ```/lco/www```

5\. Create a text file ```/lco/etc/uwsgi.ini``` with the following contents:

```
 [uwsgi]
 shared-socket = :80
 http = =0
 uid = eng
 gid = eng
 wsgi-file = fwptr.py
 callable = app
 enable-threads
 lazy
 disable-logging
 check-static = /lco/www
 static-index = index.html
 offload-threads = 3
```

6\. Make sure ```/lco/etc/``` contains the text file ```filterwheel.conf``` with the appropriate contents.  Example below:

filterwheel.conf
```
 {"filterwheels":[
   {"filterwheel":{
     "id": 0,
     "type":{
       "positions":14
   }}},
   {"filterwheel":{
     "id": 1,
     "type":{
       "positions":14
   }}}
 ]}
```

## As ```root```,

7\. Create a text file ```/etc/systemd/system/fwptr.service``` with the following contents:

```
 [Unit]
 Description=PTR Filterwheel Service
 After=network.target
 
 [Service]
 WorkingDirectory=/lco/bin
 Environment=LOGLEVEL=WARNING
 ExecStart=/lco/bin/venv/bin/uwsgi --ini /lco/etc/uwsgi.ini
 Restart=always
 
 [Install]
 WantedBy=multi-user.target
```

8\. Create a text file ```/etc/rsyslog.d/10-uwsgi.conf``` with the following contents:

```
 $template Undecorated,"%msg:2:$%\n"
 if $programname == 'uwsgi' then {
         /lco/log/uwsgi.log;Undecorated
         stop
 }
```

9\. Edit the file ```/etc/logrotate.d/rsyslog``` and add the line
```
 /lco/log/uwsgi.log
```
beneath the line
```
 /var/log/syslog
```

10\. Run the command ```systemctl enable fwptr``` to start the service on boot

11\. Reboot
