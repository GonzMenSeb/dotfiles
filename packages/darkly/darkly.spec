Name:           darkly
Version:        0.5.49
Release:        1.ichor2%{?ichor_key:.%{ichor_key}}%{?dist}
Summary:        Darkly Qt widget style, with Ichor's configurable controls and menus

License:        GPL-2.0-or-later
URL:            https://github.com/Bali10050/Darkly
Source:         %{url}/archive/v%{version}/Darkly-%{version}.tar.gz
Patch0:         ichor-radii.patch
Patch1:         ichor-menus.patch
Patch2:         ichor-controls.patch

BuildRequires:  gcc-c++
BuildRequires:  cmake >= 3.16
BuildRequires:  extra-cmake-modules
BuildRequires:  gettext
BuildRequires:  cmake(Qt6Core)
BuildRequires:  cmake(Qt6DBus)
BuildRequires:  cmake(Qt6Gui)
BuildRequires:  cmake(Qt6Quick)
BuildRequires:  cmake(Qt6UiTools)
BuildRequires:  cmake(Qt6Widgets)
BuildRequires:  cmake(KF6CoreAddons)
BuildRequires:  cmake(KF6Config)
BuildRequires:  cmake(KF6ConfigWidgets)
BuildRequires:  cmake(KF6Crash)
BuildRequires:  cmake(KF6FrameworkIntegration)
BuildRequires:  cmake(KF6GuiAddons)
BuildRequires:  cmake(KF6GlobalAccel)
BuildRequires:  cmake(KF6I18n)
BuildRequires:  cmake(KF6IconThemes)
BuildRequires:  cmake(KF6KCMUtils)
BuildRequires:  cmake(KF6KIO)
BuildRequires:  cmake(KF6Kirigami2)
BuildRequires:  cmake(KF6Notifications)
BuildRequires:  cmake(KF6Package)
BuildRequires:  cmake(KF6WindowSystem)
BuildRequires:  cmake(KDecoration3)
BuildRequires:  cmake(KWayland)
BuildRequires:  cmake(Plasma)
BuildRequires:  cmake(Plasma5Support)
BuildRequires:  kf6-rpm-macros
BuildRequires:  kf6-filesystem
BuildRequires:  kf6-kpackage-devel
BuildRequires:  kwin-devel
BuildRequires:  libepoxy-devel
BuildRequires:  pkgconfig(x11-xcb)
BuildRequires:  pkgconfig(xcb)

Requires:       (%{name}-qt6 if qt6-qtbase)

%description
Darkly is a modern style for Qt applications, forked from Lightly and Breeze.
This build adds per-control radii, configurable menu colours and metrics, and
CSS-like popup shadows.

%package        qt6
Summary:        Darkly widget style for Qt 6

%description    qt6
%{summary}.

%prep
%autosetup -n Darkly-%{version} -p1

%build
%cmake_kf6 -DBUILD_QT6=ON -DBUILD_QT5=OFF
%cmake_build

%install
%cmake_install

%files
%license COPYING
%doc AUTHORS README.md
%{_kf6_bindir}/%{name}-settings6
%{_kf6_libdir}/cmake/Darkly/
%{_kf6_qtplugindir}/kstyle_config/%{name}styleconfig.so
%{_kf6_qtplugindir}/org.kde.kdecoration3/org.kde.%{name}.so
%{_kf6_qtplugindir}/org.kde.kdecoration3.kcm/kcm_%{name}decoration.so
%{_kf6_datadir}/applications/kcm_%{name}decoration.desktop
%{_kf6_datadir}/applications/%{name}styleconfig.desktop
%{_kf6_datadir}/color-schemes/Darkly.colors
%{_kf6_datadir}/icons/hicolor/scalable/apps/%{name}-settings.svgz
%{_kf6_datadir}/kservices6/%{name}decorationconfig.desktop
%{_kf6_datadir}/kstyle/themes/%{name}.themerc
%{_kf6_datadir}/plasma/desktoptheme/%{name}
%{_kf6_datadir}/locale/*/LC_MESSAGES/darkly_*.mo

%files qt6
%{_kf6_qtplugindir}/styles/%{name}6.so
