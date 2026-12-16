cmake_minimum_required(VERSION 3.16)

project(ichor-krunner VERSION 6.8.4)

set(CMAKE_CXX_STANDARD 23)
set(CMAKE_CXX_STANDARD_REQUIRED ON)

find_package(ECM 6.30.0 REQUIRED NO_MODULE)
set(CMAKE_MODULE_PATH ${ECM_MODULE_PATH})

include(KDEInstallDirs)
include(KDECMakeSettings)
include(KDECompilerSettings NO_POLICY_SCOPE)
include(ECMQmlModule)

find_package(Qt6 6.11.0 CONFIG REQUIRED COMPONENTS DBus Quick Widgets)
find_package(KF6 6.30.0 REQUIRED COMPONENTS Config Crash DBusAddons I18n KIO Runner Service WindowSystem)
find_package(Plasma 6.8.0 REQUIRED)
find_package(PlasmaQuick 6.8.0 REQUIRED)
find_package(PlasmaActivities 6.8.0 REQUIRED)
find_package(LibKWorkspace REQUIRED)
find_package(LayerShellQt 6.8.0 CONFIG REQUIRED)

set(krunner_SRCS
    main.cpp
    view.cpp
)

qt_add_dbus_adaptor(krunner_SRCS dbus/org.kde.krunner.App.xml view.h View)

add_executable(ichor-krunner ${krunner_SRCS})

set_source_files_properties(qml/Chart.qml PROPERTIES QT_QML_SINGLETON_TYPE TRUE)
file(GLOB ichor_images RELATIVE ${CMAKE_CURRENT_SOURCE_DIR} CONFIGURE_DEPENDS qml/images/*.svg)

ecm_add_qml_module(ichor-krunner URI "org.kde.krunner.private.view"
    QML_FILES
        qml/Chart.qml
        qml/GroupHeader.qml
        qml/HintFooter.qml
        qml/ResultRow.qml
        qml/ResultsList.qml
        qml/RunCommand.qml
        qml/rows.js
    RESOURCES ${ichor_images}
    DEPENDENCIES org.kde.plasma.core
)

target_link_libraries(ichor-krunner PRIVATE
    Qt::Quick
    Qt::Widgets
    KF6::KIOGui
    KF6::I18n
    Plasma::PlasmaQuick
    Plasma::Activities
    KF6::DBusAddons
    KF6::Crash
    KF6::Runner
    PW::KWorkspace
    LayerShellQt::Interface
)
target_compile_definitions(ichor-krunner PRIVATE -DPROJECT_VERSION="${PROJECT_VERSION}")

install(TARGETS ichor-krunner ${KDE_INSTALL_TARGETS_DEFAULT_ARGS})
