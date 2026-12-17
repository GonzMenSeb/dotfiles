Name:           htop
Version:        3.5.3
Release:        1.ichor1%{?ichor_key:.%{ichor_key}}%{?dist}
Summary:        Interactive process viewer, with the average CPU meter captioned CPU

License:        GPL-2.0-or-later
URL:            https://htop.dev/
Source0:        https://github.com/htop-dev/htop/releases/download/%{version}/%{name}-%{version}.tar.xz
Patch0:         ichor-cpu-caption.patch

BuildRequires:  autoconf
BuildRequires:  automake
BuildRequires:  desktop-file-utils
BuildRequires:  gcc
BuildRequires:  hwloc-devel
BuildRequires:  libcap-devel
BuildRequires:  libnl3-devel
BuildRequires:  libtool
BuildRequires:  lm_sensors-devel
BuildRequires:  make
BuildRequires:  ncurses-devel

%description
htop is an interactive text-mode process viewer for Linux, similar to
top(1). This build keeps the class caption on the average CPU meter instead of
htop's hardcoded "Avg".

%prep
%autosetup -p1

%build
autoreconf -vfi

%configure \
    --enable-capabilities \
    --enable-delayacct \
    --enable-hwloc \
    --enable-sensors \
    --enable-unicode

%make_build

%install
%make_install

desktop-file-validate %{buildroot}/%{_datadir}/applications/%{name}.desktop

%files
%doc AUTHORS ChangeLog README.md
%license COPYING
%{_bindir}/htop
%{_datadir}/pixmaps/htop.png
%{_datadir}/icons/hicolor/scalable/apps/%{name}.svg
%{_datadir}/applications/%{name}.desktop
%{_mandir}/man1/htop.1*
