Name:           ichor-overview
Version:        6.8.4
Release:        1.ichor1%{?ichor_key:.%{ichor_key}}%{?dist}
Summary:        KWin's Overview as a separate effect plugin, drawn as the Ichor chart draws it

License:        GPL-2.0-or-later
URL:            https://invent.kde.org/plasma/kwin
Source0:        https://download.kde.org/stable/plasma/%{version}/kwin-%{version}.tar.xz
Patch0:         ichor-effect.patch
Patch1:         ichor-qml.patch

%global kwin_evr %(rpm -q --qf '%%{EVR}' kwin)
%global _vpath_srcdir ichor-overview

BuildRequires:  gcc-c++
BuildRequires:  cmake
BuildRequires:  extra-cmake-modules
BuildRequires:  kf6-rpm-macros
BuildRequires:  kwin-devel
BuildRequires:  cmake(KWin)
BuildRequires:  cmake(KDecoration3)
BuildRequires:  cmake(KF6Config)
BuildRequires:  cmake(KF6CoreAddons)
BuildRequires:  cmake(KF6GlobalAccel)
BuildRequires:  cmake(KF6I18n)
BuildRequires:  cmake(Qt6Qml)
BuildRequires:  cmake(Qt6Quick)
BuildRequires:  pkgconfig(epoxy)
BuildRequires:  pkgconfig(libdrm)
BuildRequires:  pkgconfig(wayland-server)

Requires:       kwin = %{kwin_evr}

%description
KWin's Overview effect built out of tree as the effect ichor_overview, with its
own QML module, so the stock effect stays untouched and can be switched off.

%prep
%autosetup -n kwin-%{version} -p1
mkdir ichor-overview
cp src/plugins/overview/{main.cpp,overvieweffect.cpp,overvieweffect.h,overviewconfig.kcfg,overviewconfig.kcfgc} \
   src/plugins/overview/*.qml src/plugins/private/qml/WindowHeap*.qml ichor-overview/
cd ichor-overview
mv overviewconfig.kcfg ichor_overviewconfig.kcfg
mv overviewconfig.kcfgc ichor_overviewconfig.kcfgc
sed -i \
    -e 's/OverviewEffect/IchorOverviewEffect/g' \
    -e 's/OverviewConfig/IchorOverviewConfig/g' \
    -e 's/overviewconfig/ichor_overviewconfig/g' \
    -e 's/Effect-overview/Effect-ichor_overview/g' \
    -e 's/org\.kde\.kwin\.overview/org.kde.ichor.overview/g' \
    -e 's/metadata\.json\.stripped/metadata.json/g' \
    *.cpp *.h *.kcfg *.kcfgc *.qml
cp -a %{_sourcedir}/files/. .

%build
%cmake_kf6
%cmake_build

%install
%cmake_install

%files
%license LICENSES/GPL-2.0-or-later.txt
%{_kf6_qtplugindir}/kwin/effects/plugins/ichor_overview.so
