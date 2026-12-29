# The screen program on a simulated chip: no robot needed, nothing goes to the robot. Built by ../simulate.sh
cmake_minimum_required(VERSION 3.22)
set(STACKCHAN "$ENV{STACKCHAN}")                                # M5Stack's source: LVGL and its settings come from there, so they are the robot's own
set(EXTRA_COMPONENT_DIRS "${CMAKE_CURRENT_LIST_DIR}/../components" "${STACKCHAN}/managed_components/lvgl__lvgl" "${STACKCHAN}/managed_components/espressif__cjson")
set(COMPONENTS main)
include($ENV{IDF_PATH}/tools/cmake/project.cmake)
project(boop-simulator)
