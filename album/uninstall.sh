set -eu
a2disconf an5-share
apache2ctl configtest
systemctl reload apache2
systemctl disable --now an5-share
rm -f /etc/apache2/conf-available/an5-share.conf /etc/systemd/system/an5-share.service
systemctl daemon-reload
rm -rf /opt/an5w3r-share /var/lib/an5w3r-share /var/lib/private/an5w3r-share
