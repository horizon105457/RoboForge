# SPDX-License-Identifier: GPL-3.0-or-later
# Noble sessions use explicit seeds under --no-install-recommends.
RF_LOCAL_CONSOLE = "1"
RF_GUI = "${@'1' if d.getVar('RF_FEATURE_DESKTOP_MODE') in ('xfce4', 'gnome') else '0'}"
DISTRO_APT_SOURCES:arm64 = "conf/distro/noble-universe-arm64.list"
RF_SESSION_cli = "kbd console-setup-linux"
RF_XORG = "xserver-xorg xserver-xorg-input-libinput xauth dbus-user-session libpam-systemd \
    ${@bb.utils.contains('RF_FEATURES', 'gpu', '', 'libgl1-mesa-dri', d)} fonts-dejavu-core xdg-user-dirs polkitd"
RF_SESSION_xfce4 = "${RF_XORG} lightdm lightdm-gtk-greeter xfce4-session xfwm4 xfdesktop4 \
    xfce4-panel xfce4-appfinder xfce4-settings thunar xfce4-terminal mousepad \
    policykit-1-gnome xfce4-notifyd gvfs ${@'network-manager-gnome' if d.getVar('RF_NETWORK') == '1' else ''}"
RF_SESSION_gnome = "${RF_XORG} gdm3 gnome-session gnome-shell gnome-settings-daemon \
    accountsservice gnome-terminal gnome-control-center nautilus gnome-text-editor \
    gnome-keyring libpam-gnome-keyring gjs"
IMAGE_PREINSTALL:append = " ${@d.getVar('RF_SESSION_' + d.getVar('RF_FEATURE_DESKTOP_MODE'))}"
IMAGE_PREINSTALL:append = "${@' epiphany-browser' if d.getVar('RF_FEATURE_DESKTOP_BROWSER') == '1' else ''}"
IMAGE_PREINSTALL:append = "${@' pipewire-pulse wireplumber' if d.getVar('RF_FEATURE_DESKTOP_AUDIO') == '1' else ''}"
IMAGE_PREINSTALL:append = "${@' fonts-noto-cjk language-pack-gnome-zh-hans' if d.getVar('RF_GUI') == '1' and d.getVar('RF_LOCALE') == 'zh_CN.UTF-8' else ''}"
