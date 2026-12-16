cmake_minimum_required(VERSION 3.16)
project(ichor_overview VERSION 6.8.4 LANGUAGES CXX)

set(CMAKE_CXX_STANDARD 23)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
set(CMAKE_CXX_EXTENSIONS OFF)

set(QT_MAJOR_VERSION 6)

find_package(ECM REQUIRED NO_MODULE)
set(CMAKE_MODULE_PATH ${CMAKE_MODULE_PATH} ${ECM_MODULE_PATH} ${ECM_KDE_MODULE_DIR})

include(KDEInstallDirs)
include(KDECMakeSettings)
include(KDECompilerSettings NO_POLICY_SCOPE)

find_package(Qt6 REQUIRED COMPONENTS Core Gui Qml Quick)
find_package(KF6 REQUIRED COMPONENTS Config CoreAddons GlobalAccel I18n)
find_package(KWin REQUIRED COMPONENTS kwineffects)

qt_policy(SET QTP0001 NEW)

set(ichor_overview_SOURCES
    main.cpp
    overvieweffect.cpp
)

kconfig_add_kcfg_files(ichor_overview_SOURCES
    ichor_overviewconfig.kcfgc
)

add_library(ichor_overview MODULE ${ichor_overview_SOURCES})

set_source_files_properties(qml/IchorMetrics.qml PROPERTIES
    QT_QML_SINGLETON_TYPE TRUE
    QT_RESOURCE_ALIAS IchorMetrics.qml
)

qt6_add_qml_module(ichor_overview
    NO_PLUGIN
    URI org.kde.ichor.overview
    QML_FILES
        DesktopBar.qml
        DesktopView.qml
        Main.qml
        WindowHeap.qml
        WindowHeapDelegate.qml
        qml/IchorMetrics.qml
)

target_link_libraries(ichor_overview PRIVATE
    KWin::kwin
    KF6::ConfigGui
    KF6::GlobalAccel
    KF6::I18n
    Qt::Quick
)

install(TARGETS ichor_overview DESTINATION ${KDE_INSTALL_PLUGINDIR}/kwin/effects/plugins)
