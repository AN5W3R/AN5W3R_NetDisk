set -eu
target=/opt/an5w3r-share
if ! test -d "$target"; then
 mkdir "$target"
 install -m644 shares.json "$target/"
 cp -a /etc/apache2 "$target/apache-backup"
 chmod 700 "$target/apache-backup"
fi
install -m755 dufs "$target/"
install -m644 manage.py uninstall.sh vue.js "$target/"
python3 -m venv "$target/.venv"
"$target/.venv/bin/python" -m pip install -r requirements.txt
install -m644 gallery.py rawview.py index.html "$target/"
install -m644 an5-share.service /etc/systemd/system/
install -m644 an5-share.conf /etc/apache2/conf-available/
a2enmod proxy_http headers
a2enconf an5-share
apache2ctl configtest
systemctl daemon-reload
systemctl enable an5-share
systemctl restart an5-share
systemctl reload apache2
sleep 2
systemctl is-active an5-share
curl --noproxy '*' -fsS http://127.0.0.1/share/api/list
journalctl -u an5-share -n 8 --no-pager
