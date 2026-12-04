#!/bin/sh
# THAMER 7 skin - one line installer
# wget -q --no-check-certificate https://raw.githubusercontent.com/thamerrahem7-cyber/THAMER7/main/installer.sh -O - | /bin/sh

VERSION="10.0"
IPK="enigma2-plugin-skins-thamer7_${VERSION}_all.ipk"
URL="https://raw.githubusercontent.com/thamerrahem7-cyber/THAMER7/main/packages/${IPK}"
URL2="https://github.com/thamerrahem7-cyber/THAMER7/releases/download/v${VERSION}/${IPK}"
TMP="/tmp/${IPK}"

echo "============================================"
echo "   THAMER 7 skin  v${VERSION}  -  installer"
echo "============================================"

# free space check (about 60 MB needed)
FREE=$(df -k /usr | awk 'NR==2 {print $4}')
if [ -n "$FREE" ] && [ "$FREE" -lt 112640 ]; then
	echo "Not enough free space in flash (need about 110 MB)."
	exit 1
fi

echo "> Downloading ..."
rm -f "$TMP"
wget -q --no-check-certificate "$URL" -O "$TMP" || curl -s -k -L "$URL" -o "$TMP"
if [ ! -s "$TMP" ]; then
	wget -q --no-check-certificate "$URL2" -O "$TMP" || curl -s -k -L "$URL2" -o "$TMP"
fi
if [ ! -s "$TMP" ]; then
	echo "Download failed. Check the internet connection."
	exit 1
fi

echo "> Installing ..."
opkg install --force-reinstall --force-overwrite "$TMP"
rm -f "$TMP"
# success = THAMER 7 of this version is installed (errors of other packages are ignored)
INST=$(opkg status enigma2-plugin-skins-thamer7 2>/dev/null | sed -n 's/^Version: //p')
if [ "$INST" != "$VERSION" ] && [ ! -f /usr/share/enigma2/THAMER7/skin.xml ]; then
	echo "Installation failed."
	exit 1
fi
if [ "$INST" != "$VERSION" ]; then
	echo "Note: installed version is $INST"
fi

echo ""
echo "THAMER 7 installed successfully."
echo "Restarting the GUI in 3 seconds ..."
sleep 3
killall -9 enigma2 >/dev/null 2>&1
exit 0
