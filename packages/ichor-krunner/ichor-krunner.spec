Name:           ichor-krunner
Version:        6.8.4
Release:        1.ichor2%{?ichor_key:.%{ichor_key}}%{?dist}
Summary:        Plasma's KRunner built on its own and installed under another name

License:        GPL-2.0-only OR GPL-3.0-only OR LicenseRef-KDE-Accepted-GPL
URL:            https://invent.kde.org/plasma/plasma-workspace
Source0:        https://download.kde.org/stable/plasma/%{version}/plasma-workspace-%{version}.tar.xz
Patch0:         ichor-runcommand.patch

Requires:       plasma-workspace = %{version}

%global _vpath_srcdir krunner

BuildRequires:  cmake
BuildRequires:  cmake(KF6Config)
BuildRequires:  cmake(KF6Crash)
BuildRequires:  cmake(KF6DBusAddons)
BuildRequires:  cmake(KF6I18n)
BuildRequires:  cmake(KF6KIO)
BuildRequires:  cmake(KF6Runner)
BuildRequires:  cmake(KF6Service)
BuildRequires:  cmake(KF6WindowSystem)
BuildRequires:  cmake(LayerShellQt)
BuildRequires:  cmake(LibKWorkspace)
BuildRequires:  cmake(Plasma)
BuildRequires:  cmake(PlasmaActivities)
BuildRequires:  cmake(PlasmaQuick)
BuildRequires:  cmake(Qt6DBus)
BuildRequires:  cmake(Qt6Quick)
BuildRequires:  cmake(Qt6Widgets)
BuildRequires:  extra-cmake-modules
BuildRequires:  gcc-c++
BuildRequires:  kf6-rpm-macros

%description
The KRunner of plasma-workspace, built on its own from the same source and
installed as ichor-krunner. It keeps KRunner's identity, so it answers on the
bus name org.kde.krunner and reads krunnerrc.

%prep
%autosetup -n plasma-workspace-%{version} -p1
cp -r %{_sourcedir}/overlay/. krunner/

%build
%cmake \
    -DCMAKE_BUILD_TYPE=Release \
    -DKDE_INSTALL_USE_QT_SYS_PATHS=ON
%cmake_build

%install
%cmake_install

%files
%license LICENSES/GPL-2.0-only.txt LICENSES/GPL-3.0-only.txt
%{_kf6_bindir}/ichor-krunner
