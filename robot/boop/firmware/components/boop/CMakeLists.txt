# Boop's screen program as a building block for the chip: the same files as in the preview, nothing copied, nothing changed.
# On top of them: device.cpp (many tasks, one screen), line.cpp (the line to the Mac), tune.cpp (numbers that the Mac may change), memory.cpp (LVGL uses
# the big memory) and memory.lf (what may not stay in the small one). After a new file: touch this one, or the build does not see it.
get_filename_component(boop "${CMAKE_CURRENT_LIST_DIR}/../../.." ABSOLUTE)
file(GLOB sources "${boop}/src/*.cpp" "${boop}/fonts/*.c" "${CMAKE_CURRENT_LIST_DIR}/*.cpp")
idf_component_register(SRCS ${sources} INCLUDE_DIRS "." "${boop}/src" "${boop}/fonts" REQUIRES lvgl__lvgl freertos PRIV_REQUIRES espressif__cjson esp_timer esp_netif lwip heap LDFRAGMENTS memory.lf)
target_compile_options(${COMPONENT_LIB} PRIVATE -O2)            # M5Stack builds everything to be small. This part has to be quick. (LVGL is not worth it: 2 to 5 % quicker, 85 KB bigger)
target_link_libraries(${COMPONENT_LIB} INTERFACE "-u lv_malloc_core")       # LVGL looks for its memory functions here
