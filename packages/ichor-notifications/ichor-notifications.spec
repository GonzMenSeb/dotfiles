Name:           ichor-notifications
Version:        6.8.4
Release:        1.ichor1%{?ichor_key:.%{ichor_key}}%{?dist}
Summary:        Plasma's notifications applet with the Ichor bell glyph and alarm dot

License:        GPL-2.0-only OR GPL-3.0-only OR LicenseRef-KDE-Accepted-GPL
URL:            https://invent.kde.org/plasma/plasma-workspace
Source0:        https://download.kde.org/stable/plasma/%{version}/plasma-workspace-%{version}.tar.xz
Source1:        IchorGlyph.qml
Source2:        ichor.js
Source3:        main.xml
Patch0:         ichor-standalone.patch
Patch1:         ichor-plugin-id.patch
Patch2:         ichor-compact.patch

%global _vpath_srcdir applets/notifications/ichor

BuildRequires:  cmake
BuildRequires:  cmake(KF6Config)
BuildRequires:  cmake(KF6CoreAddons)
BuildRequires:  cmake(KF6GlobalAccel)
BuildRequires:  cmake(KF6I18n)
BuildRequires:  cmake(KF6ItemModels)
BuildRequires:  cmake(KF6KIO)
BuildRequires:  cmake(KF6Notifications)
BuildRequires:  cmake(KF6Service)
BuildRequires:  cmake(KF6WindowSystem)
BuildRequires:  cmake(LibNotificationManager)
BuildRequires:  cmake(Plasma)
BuildRequires:  cmake(PlasmaQuick)
BuildRequires:  cmake(PlasmaWaylandProtocols)
BuildRequires:  cmake(Qt6Gui)
BuildRequires:  cmake(Qt6GuiPrivate)
BuildRequires:  cmake(Qt6Quick)
BuildRequires:  cmake(Qt6WaylandClient)
BuildRequires:  cmake(Qt6WaylandClientPrivate)
BuildRequires:  extra-cmake-modules
BuildRequires:  gcc-c++
BuildRequires:  pkgconfig(wayland-client)

%description
The notifications applet of plasma-workspace, built on its own under the plugin
id org.ichor.notifications. Its panel representation is the Ichor bell glyph
with an alarm dot while notifications are unread, and the toasts and the
history popup are Plasma's own.

%prep
%autosetup -n plasma-workspace-%{version} -p1
install -Dm644 %{SOURCE1} applets/notifications/ui/IchorGlyph.qml
install -Dm644 %{SOURCE2} applets/notifications/code/ichor.js
install -Dm644 %{SOURCE3} applets/notifications/main.xml

%build
%cmake \
    -DCMAKE_BUILD_TYPE=Release \
    -DKDE_INSTALL_USE_QT_SYS_PATHS=ON
%cmake_build

%install
%cmake_install

%files
%license LICENSES/GPL-2.0-only.txt LICENSES/GPL-3.0-only.txt
%{_libdir}/qt6/plugins/plasma/applets/org.ichor.notifications.so
