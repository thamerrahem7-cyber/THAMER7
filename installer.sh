#!/bin/sh
# THAMER 7 skin - one line installer
# wget -q --no-check-certificate https://raw.githubusercontent.com/thamerrahem7-cyber/THAMER7/main/installer.sh -O - | /bin/sh

VERSION="9.4"
IPK="enigma2-plugin-skins-thamer7_${VERSION}_all.ipk"
URL="https://github.com/thamerrahem7-cyber/THAMER7/releases/download/v${VERSION}/${IPK}"
TMP="/tmp/${IPK}"

echo "============================================"
echo "   THAMER 7 skin  v${VERSION}  -  installer"
echo "============================================"

# free space check (about 60 MB needed)
FREE=$(df -k /usr | awk 'NR==2 {print $4}')
if [ -n "$FREE" ] && [ "$FREE" -lt 61440 ]; then
	echo "Not enough free space in flash (need about 60 MB)."
	exit 1
fi

echo "> Downloading ..."
rm -f "$TMP"
wget -q --no-check-certificate "$URL" -O "$TMP" || curl -s -k -L "$URL" -o "$TMP"
if [ ! -s "$TMP" ]; then
	echo "Download failed. Check the internet connection."
	exit 1
fi

echo "> Installing ..."
opkg install --force-reinstall --force-overwrite "$TMP"
RES=$?
rm -f "$TMP"
if [ $RES -ne 0 ]; then
	echo "Installation failed."
	exit 1
fi

echo ""
echo "THAMER 7 installed successfully."
echo "Restarting the GUI in 3 seconds ..."
sleep 3
killall -9 enigma2 >/dev/null 2>&1
exit 0
