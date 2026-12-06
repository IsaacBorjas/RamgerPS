[app]
title = Ramger
package.name = ramger
package.domain = org.ramger
source.dir = .
source.include_exts = py,png,jpg,json
source.exclude_dirs = .venv,__pycache__,.buildozer,bin
version = 0.1
requirements = python3,kivy==2.3.0,plyer,pillow,pyjnius,android,reverse-geocoder
p4a.branch = v2024.01.21
orientation = portrait
fullscreen = 0
android.permissions = ACCESS_FINE_LOCATION,ACCESS_COARSE_LOCATION,INTERNET,ACCESS_WIFI_STATE,CHANGE_WIFI_MULTICAST_STATE
android.api = 33
android.minapi = 24
android.skip_update = True
android.archs = arm64-v8a, armeabi-v7a
android.accept_sdk_license = True

[buildozer]
log_level = 2
warn_on_root = 1
