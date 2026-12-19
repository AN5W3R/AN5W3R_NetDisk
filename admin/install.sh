set -eu
dest=/opt/an5-admin
install -d -m755 "$dest"
id an5admin >/dev/null 2>&1 || useradd --system --no-create-home --shell /usr/sbin/nologin an5admin
install -m644 helper.py localadmin.py console.html "$dest/"
visudo -cf sudoers
install -m440 sudoers /etc/sudoers.d/an5-admin
install -m644 an5-admin.service /etc/systemd/system/
install -m644 an5-admin.conf /etc/apache2/conf-available/
systemctl daemon-reload
systemctl enable an5-admin
systemctl restart an5-admin
a2enconf an5-admin
apache2ctl configtest
systemctl reload apache2
sleep 2
systemctl is-active an5-admin
